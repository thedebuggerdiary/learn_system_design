# Episode 3 — Storage: SQL, NoSQL, Sharding & Replication

**Series:** System Design for Interviews
**Channel:** The Debugger Diary
**Prerequisites:** Episodes 1–2. You have written SQL and used at least one database. No distributed-storage background assumed.
**Duration:** 20–24 minutes

---

## Episode Overview

By the end of this episode you will be able to choose a data store from access patterns rather than from slogans, explain what an index costs as well as what it buys, describe the three replication topologies and what each one gives up, and partition a dataset without creating a hot shard. You will also understand consistent hashing well enough to draw it — and, more importantly, to say exactly which keys move when a node joins or leaves.

The episode covers the real SQL vs NoSQL decision criteria, indexing and its write-path cost, normalization versus denormalization, leader-follower / multi-leader / quorum replication, range and hash partitioning, and the three things that actually hurt in production: hot keys, resharding, and cross-shard joins.

The demo is `demos/ep03_consistent_hashing/hash_ring.py`, which runs 100,000 keys through modulo hashing and through a consistent-hash ring with and without virtual nodes, and counts exactly how many keys move when a node is added or removed.

---

## Section 1: The Question Behind the Question

"SQL or NoSQL?" is not the question. The question is: **what are the access patterns, and what is the smallest thing that serves them?**

Write the access patterns down before naming a technology. For the photo service from Episode 2:

```
1. Given photo_id      → fetch one photo's metadata     (point lookup, very hot)
2. Given user_id       → list that user's photos, newest first  (range scan)
3. Given user_id       → list followees                 (range scan)
4. Given user_id       → assemble a feed                (fan-out)
5. Given object_key    → fetch bytes                    (object storage, not the DB)
```

Now look at that list. Every pattern is keyed by `user_id` or `photo_id`. There is not one query that joins across users. That fact — not any claim about scale — is what makes a partitioned key-value or wide-column store a reasonable answer here, and it is a fact you derived rather than asserted.

Contrast with a payments ledger:

```
1. Debit account A and credit account B, atomically
2. Given account_id, list transactions in a date range
3. Reconcile: sum all transactions in a period, by category, across accounts
4. Given a dispute, reconstruct the exact state at a past timestamp
```

Pattern 1 needs multi-row atomicity. Pattern 3 is an aggregation across the whole dataset. Pattern 4 needs an immutable history. This is a relational database with strict transactions, and no amount of scale changes that — you would shard it before you would give up the transactions.

**The move in the interview:** state the access patterns, then say which property they demand, then name the store. Three sentences, in that order. A candidate who names the store first is guessing, and the interviewer can tell.

---

## Section 2: SQL vs NoSQL — The Real Criteria

"NoSQL scales" is false as stated. A single Postgres node handles tens of thousands of writes per second and terabytes of data; most systems that "needed NoSQL" needed an index. And every distributed SQL and NoSQL system alike scales by partitioning — the difference is who does the partitioning and what you give up for it.

Here are the criteria that actually decide it:

| Criterion | Points to relational | Points to non-relational |
|---|---|---|
| **Multi-record atomicity** | Required (money, inventory, bookings) | Not required, or needed only within one key |
| **Query shape** | Ad-hoc, unknown at design time, joins, aggregations | Fixed, known, always by the same key |
| **Schema** | Stable, and you want the DB to enforce it | Heterogeneous or fast-evolving per record |
| **Access pattern** | Relational: entities referenced from many angles | One dominant key, hierarchical access |
| **Scale of writes** | Fits on one leader (tens of K/s) | Sustained writes beyond one node, or write-heavy time series |
| **Data volume** | Low tens of TB | Hundreds of TB and up |
| **Operational surface** | You want mature tooling, one node, easy backups | You accept operational complexity for elasticity |

Notice that **scale is two rows out of seven.** The other five are about the shape of your data and your queries, and they decide most real cases.

### The families, and what each is actually for

| Family | Examples | Good at | The trade |
|---|---|---|---|
| Relational | Postgres, MySQL | Joins, transactions, ad-hoc queries, constraints | Writes bounded by a single leader |
| Key-value | Redis, DynamoDB | Single-key reads/writes at any scale, sub-ms | No queries you didn't design a key for |
| Document | MongoDB, DocumentDB | Nested records, evolving schema, per-document atomicity | Cross-document joins are your job |
| Wide-column | Cassandra, Bigtable, HBase | Massive write throughput, time-series and per-partition range scans | Query patterns must be fixed at table-design time |
| Search | Elasticsearch, OpenSearch | Full-text, faceting, relevance ranking | Not a system of record; eventually consistent |
| Graph | Neo4j | Multi-hop traversals | Small scale relative to the others |

### Saying it well

Bad: *"I'll use Cassandra because it scales."*

Good: *"Access is always by user ID, writes are 40,000 per second sustained, and the query shape is fixed at design time — a wide-column store fits that. The cost is that if the product later needs 'show me all posts mentioning X,' I can't serve it from this table and I'll need a search index alongside. I'd rather take that cost than shard a relational leader at this write rate."*

The second answer names a criterion, names the cost, and names the alternative it rejected. That structure works for every technology choice in every design interview.

### The polyglot answer

Real systems use several stores, and saying so is a strength, not a hedge — as long as each one is justified separately:

```
Photo service:
  Object storage     photo bytes (130 PB — nothing else is possible)
  Wide-column / SQL  photo + user metadata, partitioned by user_id
  Redis              feed cache, hot rows, rate limit counters
  Search index       hashtag and caption search (out of scope today)
```

The failure mode is adding stores without justification. Four stores each defended in one sentence is strong; four stores because "that's the standard stack" is the unjustified-magic failure from Episode 1.

---

## Section 3: Indexes — What They Buy and What They Cost

An index is a second copy of part of your data, sorted differently, kept in sync on every write.

```
Table: photos (10M rows)

  SELECT * FROM photos WHERE user_id = 42;

  Without index on user_id:  full scan, 10M rows examined
  With index on user_id:     B-tree descent, ~24 comparisons, then N row fetches
```

That is a ~10⁵x reduction in work for that query. It is why "add an index" resolves so many production incidents.

### The costs, which candidates rarely mention

| Cost | Detail |
|---|---|
| Write amplification | Every insert/update/delete must update every affected index. Five indexes means roughly 6x the write work. |
| Storage | 20–40% of the table size per index is a reasonable working figure |
| Memory pressure | Index pages compete with data pages for buffer cache; a rarely-used index evicts hot data |
| Planner confusion | More indexes means more plans to choose between, and more chances to choose badly |

**This is why a write-heavy table with many indexes is a classic bottleneck**, and why "just add an index" is sometimes the wrong answer. If a table takes 40,000 writes per second, each additional index is 40,000 more B-tree updates per second.

### When a wrong index beats no index — and when it doesn't

A partially-matching index is often better than nothing, because the database can scan the index (smaller than the table) instead of the table. But it can also be worse:

```sql
-- Index: (user_id)
SELECT * FROM photos WHERE user_id = 42 ORDER BY created_at DESC LIMIT 20;
```

The index finds the user's rows, but the database must then fetch and sort every one of them to get the newest 20. For a user with 100,000 photos that is 100,000 row fetches to return 20 rows.

```sql
-- Index: (user_id, created_at DESC)
```

Now the index is already in the required order. The database walks 20 entries and stops. Same query, three orders of magnitude less work.

**The rule worth stating in an interview:** a composite index serves any query that uses a *prefix* of its columns, in order. `(a, b, c)` serves queries on `a`, on `a, b`, and on `a, b, c` — but not on `b` alone. This is the single most useful indexing fact, and stating it correctly is a strong signal.

Also worth knowing: a **covering index** — one that contains every column the query needs — lets the database answer entirely from the index without touching the table at all. This is where the biggest wins usually are.

---

## Section 4: Normalization vs Denormalization

Normalization stores each fact once. Denormalization stores it wherever it is read.

```
NORMALIZED                              DENORMALIZED
  photos(photo_id, user_id, caption)      photos(photo_id, user_id, caption,
  users(user_id, handle, avatar_url)             user_handle, user_avatar_url)

  Read a photo → 2 lookups (or a join)    Read a photo → 1 lookup
  Rename a user → 1 update                Rename a user → update every photo
```

| | Normalized | Denormalized |
|---|---|---|
| Read cost | Higher — joins or multiple round trips | Lower — one lookup |
| Write cost | Lower — one row per fact | Higher — fan-out to every copy |
| Consistency | Trivially correct | Copies can drift; needs a repair path |
| Fits | Write-heavy, ad-hoc queries, one node | Read-heavy, fixed queries, partitioned |
| Storage | Minimal | Multiplied |

The decision follows directly from the read/write ratio you computed in Episode 2. At 100:1 read-heavy, paying a little more on writes to remove a join from the read path is obviously correct. At 1:10 write-heavy, it is obviously wrong.

**The partitioning connection is the deeper point.** Once your data is partitioned across shards, a join between two tables on different shards is a cross-network operation you have to implement yourself. Denormalization is not just a performance choice at that point — it is how you avoid distributed joins entirely. This is why wide-column schemas look denormalized: they are designed so every query hits exactly one partition.

The cost you must name: **denormalized copies drift.** You need either an asynchronous repair job, or acceptance that some copies are stale, or both. Say which one you are choosing.

---

## Section 5: Replication — Three Topologies

Replication exists for three different reasons and candidates often conflate them: **durability** (survive losing a machine), **availability** (keep serving during failure), and **read throughput** (spread reads across copies). A design should say which one it is buying.

### Leader-follower (primary-replica)

```
        writes
          │
          ▼
      ┌────────┐
      │ LEADER │──── replication log ────┬──────────┐
      └────────┘                         ▼          ▼
          │                        ┌──────────┐ ┌──────────┐
          │                        │ FOLLOWER │ │ FOLLOWER │
          └── reads ───────────────┴──────────┴─┴──────────┘
```

All writes go to one node; reads can go anywhere. This is the default and it is right most of the time.

**Synchronous replication:** the leader waits for a follower to acknowledge before confirming a write. No data loss on leader failure; higher write latency; if the follower is slow, writes stall. **Semi-synchronous** — wait for one of N followers — is the common compromise.

**Asynchronous replication:** the leader confirms immediately. Fast; if the leader dies before shipping recent writes, those writes are lost.

**Replication lag** is the practical problem, and it produces the read-your-writes bug from the Episode 1 transcript: user posts a comment, the write goes to the leader, the subsequent read goes to a follower that has not caught up, the comment appears to vanish. Fixes: route a user's reads to the leader for a few seconds after they write, or pin them to a replica known to be current, or track a version token per client.

### Multi-leader

```
   Region A                          Region B
   ┌────────┐   bidirectional        ┌────────┐
   │ LEADER │◄──── replication ─────►│ LEADER │
   └────────┘                        └────────┘
   local writes                      local writes
```

Writes accepted in multiple places. This buys local write latency for a geographically distributed user base and survives a region loss — and it buys you **write conflicts**, which somebody has to resolve. Last-write-wins (simple, silently loses data), application-level merge, or CRDTs (correct, restricted to certain data types).

Use it when users are geographically partitioned and mostly edit their own data. Avoid it when a single record is written from multiple regions.

### Quorum (leaderless)

```
   Write to W of N replicas, read from R of N.
   If W + R > N, at least one node in the read set has the latest write.

   N=3, W=2, R=2  →  2+2 > 3 ✓   balanced (the common default)
   N=3, W=3, R=1  →  fast reads, writes fail if any node is down
   N=3, W=1, R=1  →  fastest, no overlap guarantee, eventual only
```

This is the Dynamo/Cassandra model. There is no leader, so there is no failover event and no single write bottleneck. Conflicts are detected with version vectors and resolved on read (read repair) or in the background (anti-entropy).

The quorum inequality `W + R > N` is worth memorizing and worth saying — it is a compact way to demonstrate you understand the mechanism rather than the brand name.

### Choosing

| | Leader-follower | Multi-leader | Quorum |
|---|---|---|---|
| Write conflicts | Impossible | Your problem | Version vectors |
| Write availability | Lost during failover | High | High |
| Read scaling | Excellent | Excellent | Excellent |
| Complexity | Low | High | Medium |
| Use when | Default | Multi-region local writes | Always-on writes, tunable consistency |

---

## Section 6: Partitioning Strategies

Replication makes copies of the same data. **Partitioning (sharding) splits different data across nodes.** Real systems do both: each partition is replicated three ways.

### Range partitioning

Split by key ranges: users A–F on shard 1, G–M on shard 2, and so on.

**Good:** range scans are efficient — "all events between Tuesday and Thursday" hits one or two shards.
**Bad:** hot spots are almost guaranteed. Partition by timestamp and every new write goes to the newest shard while the others idle. Partition by username and the S shard is three times the size of the Q shard.

### Hash partitioning

Hash the key, take it modulo the number of shards.

**Good:** even distribution, no hot ranges.
**Bad:** range scans are gone — "all events on Tuesday" now touches every shard. And, critically, **changing the number of shards remaps almost everything**, which the demo makes vivid.

### Directory-based

Keep an explicit lookup table from key to shard.

**Good:** total flexibility; move any key anywhere; rebalance one tenant at a time.
**Bad:** the directory is a new single point of failure and a new hot service. Used more than people think — it is how many multi-tenant systems handle very uneven tenant sizes.

### Choosing the partition key

This is the decision with the longest half-life in the whole design. Ask three questions:

1. **Is it in every query?** If a query does not include the partition key, it becomes a scatter-gather across all shards.
2. **Is it evenly distributed?** `user_id` usually is. `country` is not. `created_at` definitely is not.
3. **Does any single value get disproportionate traffic?** That is a hot key, and it does not care how good your hash function is.

---

## Section 7: Consistent Hashing and Virtual Nodes

The problem with `hash(key) % N`: when N changes, nearly every key maps somewhere new. That means moving nearly your whole dataset, while serving traffic, and every cache entry is invalidated at once.

Consistent hashing fixes this. Hash the *node* identifiers onto the same circular space as the keys. A key belongs to the first node found walking clockwise from the key's position.

```
                 0 / 2^32
                     │
        keyD ────┐   │   ┌──── nodeA
                  \  │  /
      nodeD ───┐    \│/     ┌── keyA
                \    ●     /
                 \   │    /
   keyC ──────────●  │  ●────────── keyB
                    \│/
      nodeC ─────────●───────── nodeB

   keyA → walks clockwise → nodeB
   keyB → walks clockwise → nodeC
   Adding nodeE between nodeA and nodeB only moves the keys
   that sit in that arc. Everything else is untouched.
```

Adding a node steals keys from exactly one neighbour. Removing a node gives its keys to exactly one neighbour. On average, adding the (N+1)th node moves **1/(N+1)** of the keys instead of nearly all of them.

### Why virtual nodes are not optional

With one point on the ring per node, the arcs are random and therefore uneven. Four random points on a circle do not produce four equal arcs — one node routinely ends up with two or three times its fair share.

The fix: give each physical node many points on the ring (100–200 is typical). Each physical node then owns many small arcs scattered around the circle, and the law of large numbers flattens the distribution.

Virtual nodes also buy two things that matter more in production than balance:

- **Heterogeneous capacity.** A machine with twice the RAM gets twice the virtual nodes.
- **Spread-out rebalancing.** When a node leaves, its many small arcs are absorbed by many different neighbours, instead of dumping one node's entire load onto one unlucky successor.

### The demo

`demos/ep03_consistent_hashing/hash_ring.py` runs 100,000 keys through three strategies and reports both the distribution and the number of keys that move on a topology change.

```bash
cd demos/ep03_consistent_hashing
python3 hash_ring.py
```

It prints, in order:

1. **Modulo hashing, 4 nodes → 5 nodes.** Distribution is even, but the fraction of keys that move is around **80%** — near-total remapping. This is the number that makes the case.
2. **Consistent hashing, 1 virtual node per physical node.** Adding a fifth node moves close to 1/5 of the keys — but look at the per-node distribution, which is visibly lopsided. Expect a spread where the largest node holds several times what the smallest holds.
3. **Consistent hashing, 150 virtual nodes per physical node.** Movement is still around 1/5, and the distribution is now tight — each of the five nodes lands near 20%.
4. **Node removal** with 150 virtual nodes: only the departed node's keys move, and they spread across all remaining nodes rather than piling onto one.

The exact percentages are deterministic — the script uses MD5, so the same run produces the same numbers every time — but they depend on the key set, so read them as "roughly 80%" and "roughly 20%" rather than memorizing digits. The shape of the result is the lesson:

| Strategy | Keys moved adding node 5 | Distribution spread |
|---|---|---|
| `hash % N` | ~80% | Even |
| Ring, 1 vnode | ~20% | Poor — often 2–4x between largest and smallest |
| Ring, 150 vnodes | ~20% | Tight — all nodes near 20% |

Where you actually meet this: Cassandra and DynamoDB partitioning, Redis Cluster's hash slots (a fixed-16384-slot variant of the same idea), memcached client libraries, and load balancers doing sticky routing.

---

## Section 8: The Hard Parts

Partitioning is easy to describe and hard to operate. These three are what interviewers push on in the deep dive.

### Hot keys

A hot key is a single partition key receiving disproportionate traffic — a celebrity account, a viral post, a global config row, a lock row. Hashing does not help: the key is one key, so it hashes to one place.

| Mitigation | How | Cost |
|---|---|---|
| Cache in front | Serve the hot key from Redis or the app's local memory | Staleness; cache stampede risk (Episode 4) |
| Key splitting | Write to `postid_1 … postid_N`, read all N and merge | Read amplification; N must be tuned |
| Read replicas per partition | Add replicas only for the hot partition | Operational asymmetry |
| Separate the outlier | Give the celebrity account its own dedicated store or path | Special-cased code, but sometimes the honest answer |

Naming the hot-key risk before the interviewer does is one of the highest-value moves in this episode. It is the first thing they probe after you say "shard by user ID."

### Resharding

Going from 8 shards to 16 while serving live traffic. The steps:

```
1. Double-write to old and new topology
2. Backfill historical data into the new shards
3. Verify: compare row counts and checksums
4. Flip reads, one shard or one percentage at a time
5. Stop double-writing; decommission the old layout
```

Every step needs a rollback. This is weeks of work and the reason people pre-shard: create 1,024 logical shards on day one and map many logical shards to each physical node. Growing then means moving whole logical shards between machines — a data movement, not a remapping. **"Pre-shard into more logical shards than you need" is a strong thing to say in an interview** because it shows you have thought about the operation, not just the steady state.

### Cross-shard queries

Any query without the partition key becomes a scatter-gather: ask every shard, merge the results. The costs compound:

- **Latency is the slowest shard's latency**, not the average — so your p99 gets worse as you add shards
- **Sorting and pagination need over-fetching.** "Top 20 by score" means asking every shard for its top 20, then merging
- **Transactions across shards** need two-phase commit or a saga, and both are large complications

The usual answer is not to make cross-shard queries fast. It is to avoid needing them: denormalize, maintain a secondary index shaped for the second access pattern, or push the query to a separate system (a search index, a warehouse) that is built for it.

---

## Section 9: Choosing Storage in the Interview

A four-sentence script that works for any prompt:

1. **"The access patterns are..."** — list them, keyed.
2. **"That means I need..."** — atomicity, or range scans by key, or full-text, or write throughput.
3. **"So I'll use X, partitioned by Y."** — name it and name the partition key together; they are one decision.
4. **"The cost is Z, and here's the hot-key risk."** — name what you gave up and where it hurts.

Applied to the photo service:

> "Access is always by photo ID or user ID, with a newest-first range scan per user and no cross-user joins. That means point lookups and per-partition range scans, not ad-hoc queries or multi-row transactions. So: metadata in a partitioned store keyed by `user_id` with `created_at` as the sort key, and blobs in object storage. The cost is that any global query — 'all photos with this hashtag' — needs a separate search index, and the hot-key risk is an account with tens of millions of followers, which I'd handle with a dedicated cache path rather than by resharding."

Forty seconds. Access patterns, requirement, choice, cost, risk. That is the whole section of the interview.

---

## Key Takeaways

- **Access patterns pick the store, not scale.** State them before naming a technology.
- "NoSQL scales" is not a criterion. **Multi-record atomicity, query shape, and schema stability** decide most real cases.
- An index is a second sorted copy maintained on every write — **a composite index serves any prefix of its columns, in order**.
- **Denormalization trades write cost for read cost**, and once partitioned it is how you avoid distributed joins entirely.
- Replication buys durability, availability, or read throughput — **say which one you are buying**.
- **`W + R > N`** is the quorum condition. Leader-follower is the right default; multi-leader buys local writes and costs you conflicts.
- `hash(key) % N` remaps ~everything when N changes. **Consistent hashing moves ~1/(N+1); virtual nodes are what make the distribution even.**
- The three hard parts are **hot keys, resharding, and cross-shard queries** — name the hot-key risk before the interviewer does.

---

## Interview Questions

**1. "SQL or NoSQL for this system, and why?"**

*Model answer:* I'd answer from the access patterns rather than the label. Here every read is by user ID or post ID, there are no cross-user joins, the schema is stable, and writes are 40,000 per second sustained — which is past what one relational leader handles comfortably. So a wide-column store partitioned by user ID fits. If instead I needed multi-row atomicity, or the query shape were unknown at design time, I'd take relational and shard it, because those properties are much harder to add later than throughput is.

*What they're probing:* Whether you have criteria or slogans. The specific tell is whether "scale" is your only reason — that answer is available to someone who has never used either kind of database.

**2. "You've added an index and the write throughput dropped. Explain."**

*Model answer:* Each index is a separate sorted structure that has to be updated on every insert, update, and delete of an indexed column. With five indexes, one logical write becomes roughly six physical write operations plus the page splits they cause. On a write-heavy table that is the dominant cost. The fix depends on the goal: drop unused indexes, replace several narrow indexes with one composite that covers multiple query shapes, or move the read pattern that needed the index to a replica or a separate search system so the write path stays lean.

*What they're probing:* Whether you know an index has a cost at all. Most candidates can explain what an index buys; far fewer volunteer write amplification, and it comes up in every real capacity conversation.

**3. "How would you shard this data, and what's the risk?"**

*Model answer:* By user ID, hashed, because user ID appears in every access pattern and is evenly distributed. The risks are three. Hot keys — a very popular account concentrates traffic on one partition, which I'd handle with a cache in front and possibly a dedicated path for outlier accounts. Resharding — I'd pre-shard into far more logical shards than physical nodes so growth is moving logical shards rather than remapping keys. And cross-shard queries — anything not keyed by user ID becomes a scatter-gather, so I'd either denormalize a second view or push those queries to a search index.

*What they're probing:* Whether you have operated a sharded system or only read about one. Volunteering pre-sharding and hot keys unprompted is the seniority signal here.

**4. "Explain consistent hashing, and why virtual nodes exist."**

*Model answer:* Hash keys and nodes onto the same circular space; a key belongs to the first node clockwise from it. Adding a node only steals keys from the arc between it and its predecessor, so roughly 1/(N+1) of keys move instead of nearly all of them under modulo hashing. Virtual nodes exist because a few random points on a circle produce very uneven arcs — one node routinely ends up with several times its fair share. Giving each physical node 100–200 points averages that out. Virtual nodes also let you weight nodes by capacity, and they spread a departing node's load across many successors instead of dumping it all on one.

*What they're probing:* Whether you understand the mechanism or memorized the name. The virtual-nodes half is the discriminator — nearly everyone can recite the ring, and the load-spreading-on-removal benefit is what separates a read explanation from a used one.

**5. "What's replication lag and how does it break things?"**

*Model answer:* The delay between a write being committed on the leader and being visible on a follower — normally milliseconds, but seconds or worse under load or long transactions. It breaks read-your-writes: a user posts a comment, that write hits the leader, their next read hits a lagging follower, and their own comment is missing. Fixes are routing that user's reads to the leader for a few seconds after a write, pinning them to a replica known to be caught up, or having the client carry a version token that the replica must satisfy. It also breaks monotonic reads — two successive reads hitting differently-lagged replicas can appear to move backwards in time.

*What they're probing:* Whether you have debugged a replicated system. Read-your-writes is the standard answer; volunteering monotonic reads is the bonus signal.

**6. "When would you denormalize?"**

*Model answer:* When reads dominate writes and the query shape is fixed. At a 100:1 read ratio, embedding a user's handle in every one of their posts removes a lookup from a path taken a hundred times more often than the path it makes expensive. It becomes close to mandatory once data is partitioned, because a join across shards is a distributed operation I'd otherwise have to implement myself. The cost I'd name explicitly: copies drift, so I need a background repair job or an accepted staleness window — and I'd say which one I'm choosing rather than leaving it implicit.

*What they're probing:* Whether you connect the choice to a number you already computed. The strongest answers reference the read/write ratio from the estimation step rather than treating this as a matter of taste.

**7. "Your design shards by user ID. A user with 50 million followers joins. What happens?"**

*Model answer:* Their partition becomes a hot key — every follower's read touches the same shard, and hashing does not help because it is one key. First mitigation is a cache in front of that key, which is cheap and handles most of it. If writes are the problem rather than reads, I'd split the key into N sub-keys and fan out on read. And I'd consider whether outlier accounts deserve a different code path entirely — for a feed system that is exactly the fan-out-on-read exception for celebrities, which we cover in the walkthrough. What I would not do is reshard, because resharding does not fix a single hot key.

*What they're probing:* Whether you understand that hot keys are a different problem from uneven shards. Candidates who answer "add more shards" have not understood the failure — and this exact scenario is the setup for the celebrity problem in Episode 7.

---

## Further Reading

- Martin Kleppmann, *Designing Data-Intensive Applications*, Chapters 5 and 6 — replication and partitioning, the definitive treatment
- DeCandia et al., "Dynamo: Amazon's Highly Available Key-value Store" (2007) — where consistent hashing, virtual nodes, and quorums come together
- Use The Index, Luke (use-the-index-luke.com) — practical B-tree indexing, especially composite index ordering
- `demos/ep03_consistent_hashing/hash_ring.py` — run it, then change the virtual node count from 150 to 1 and watch the distribution collapse
- Episode 4: Caching & CDNs — cache-aside vs read-through vs write-through vs write-back, eviction and TTL design, invalidation, the thundering herd and three real mitigations, hot-key handling, CDNs, and an LRU-with-TTL cache plus a stampede simulation with and without request coalescing
