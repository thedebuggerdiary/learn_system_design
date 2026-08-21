# Episode 2 — Back-of-the-Envelope Estimation

**Series:** System Design for Interviews
**Channel:** The Debugger Diary
**Prerequisites:** Episode 1 (the framework and the requirements step). Arithmetic. No calculator.
**Duration:** 18–20 minutes

---

## Episode Overview

By the end of this episode you will be able to take a daily-active-user number and produce, out loud and without a calculator, the write QPS, the read QPS, the peak, the storage growth per year, the bandwidth, the cache size, and the server count — and, more importantly, say which of those numbers actually shapes the design and which are noise.

The episode covers powers of two, the latency numbers worth memorizing, the rounding conventions that make mental arithmetic possible, the peak multiplier, the read/write ratio, storage with replication, ingress and egress bandwidth, the 80/20 cache heuristic and where it misleads you, and server counts. The demo is `estimate.py`, which runs the whole pipeline for three scenarios with very different shapes: a URL shortener, a photo-sharing service, and a chat system.

Demo files are in `demos/ep02_estimation/`.

---

## Section 1: Why Estimation Is in the Interview at All

Nobody is checking your arithmetic. If you say 100 million divided by 86,400 is about 1,200 and it is actually 1,157, the interviewer does not care and neither should you.

What the estimation step tests is whether you can tell the difference between a system that needs one machine and a system that needs a thousand. That difference is the whole of architecture. A candidate who has not estimated cannot justify sharding, cannot justify a cache, and cannot justify a queue — so every subsequent decision is decoration.

The step also does something subtler: **it finds the constraint.** Every design has one number that dominates it. Estimation is the process that surfaces which one. Three systems that look similar on a whiteboard are constrained by completely different things:

| System | The number that shapes it | The number that doesn't matter |
|---|---|---|
| URL shortener | Read QPS (~350K/s at peak) | Bandwidth (half a gigabit) |
| Photo sharing | Egress bandwidth (tens of Gbps) | Request QPS (a few thousand) |
| Chat | Concurrent connections (millions) | Storage per message (200 bytes) |

If you finish estimation and have not said "and the number that shapes this design is X," you did arithmetic instead of estimation.

### The rules of the road

1. **Round aggressively and say which direction you rounded.** "86,400 seconds a day, I'll call it 100,000 — that makes me about 15% conservative."
2. **One significant figure is usually enough.** 1.2K/s and 1K/s lead to the same architecture.
3. **Use decimal units.** 1 KB = 1,000 bytes, 1 GB = 10⁹. Say which you are using once and move on.
4. **Write every derived number on the board.** You will use them three times each, and re-deriving one at minute 30 wastes 90 seconds.
5. **Stop when the number stops changing the design.** Precision past that point is theatre.

---

## Section 2: Powers of Two and the Units You Need

You need this table cold. It is the only memorization in the series.

| Power | Approx value | Name | Bytes |
|---|---|---|---|
| 2¹⁰ | 1 thousand | Kilo | 1 KB |
| 2²⁰ | 1 million | Mega | 1 MB |
| 2³⁰ | 1 billion | Giga | 1 GB |
| 2⁴⁰ | 1 trillion | Tera | 1 TB |
| 2⁵⁰ | 1 quadrillion | Peta | 1 PB |

The practical consequence is the conversion chain, which you should be able to walk in both directions instantly:

```
bytes ──×1000──► KB ──×1000──► MB ──×1000──► GB ──×1000──► TB ──×1000──► PB
```

### Object sizes worth knowing

Real estimation depends more on knowing what things weigh than on arithmetic:

| Thing | Working size |
|---|---|
| ASCII character | 1 byte |
| UUID (as bytes / as string) | 16 B / 36 B |
| Timestamp (epoch millis) | 8 B |
| Short URL row (code + URL + timestamp + overhead) | ~500 B |
| Chat message row | ~200 B |
| Short text post with metadata | ~1 KB |
| Thumbnail image | ~50–300 KB |
| Full-size phone photo | ~2–5 MB |
| Minute of 1080p video | ~50 MB |

Padding matters and you should do it out loud. A URL shortener row is really about 216 bytes of fields; call it 500 to cover row overhead, secondary indexes, and the URL that is longer than you assumed. Padding by 2x and saying so is better estimation than computing 216 exactly.

### Seconds in a day

```
86,400 seconds/day  →  round to 100,000 (100K)
```

Every QPS calculation in this series divides by 100,000. It is ~15% low, which is the right direction: it makes your QPS estimate ~15% high, so you over-provision rather than under-provision. Say that sentence in the interview.

Also worth having: **2.5 million seconds in a month**, **31.5 million in a year** (round to 30 million).

---

## Section 3: Latency Numbers Every Engineer Should Know

These are order-of-magnitude figures on modern hardware. Nobody expects exact values; they expect you to know that a disk seek is roughly a thousand times a memory reference and that a cross-continent round trip is roughly a thousand times a datacenter round trip.

| Operation | Latency | Relative to L1 |
|---|---|---|
| L1 cache reference | 1 ns | 1x |
| Branch mispredict | 3 ns | 3x |
| L2 cache reference | 4 ns | 4x |
| Mutex lock/unlock | 20 ns | 20x |
| Main memory reference | 100 ns | 100x |
| Compress 1 KB (Snappy-class) | 2 µs | 2,000x |
| Send 1 KB over 1 Gbps network | 10 µs | 10,000x |
| SSD random read | 100 µs | 100,000x |
| Round trip within a datacenter | 500 µs | 500,000x |
| Read 1 MB sequentially from SSD | 1 ms | |
| Disk seek (spinning) | 10 ms | |
| Read 1 MB sequentially from disk | 20 ms | |
| Round trip California → Netherlands → California | 150 ms | |

### What to actually do with these

Three conclusions do all the work in an interview.

**Memory is ~100x faster than SSD, and SSD is ~100x faster than a disk seek.** This is the entire justification for a cache. When you say "put Redis in front of Postgres," this table is your evidence.

**A cross-region round trip is 150 ms, and your p99 budget is often 100 ms.** One synchronous cross-region call blows the whole budget. This is the entire justification for read replicas near users, and for CDNs.

**Sequential beats random by orders of magnitude on every storage medium.** This is why log-structured stores exist, why Kafka is fast even on spinning disks, and why "append-only" appears in so many designs.

A fourth, softer conclusion: **the network is the slow part of almost every distributed system.** If your design has five sequential service hops in the request path, you have spent 2.5 ms in datacenter round trips before doing any work — usually fine — but if any one of them crosses a region, you are done. Count the hops in your critical path and say the number out loud.

---

## Section 4: From DAU to QPS

The core conversion, in one block:

```
                 DAU × actions per user per day
average QPS  =  ────────────────────────────────
                        86,400  (call it 100,000)

peak QPS     =  average QPS × peak multiplier   (use 2–3x)
```

Worked, for the URL shortener from Episode 1:

```
100,000,000 creates/day ÷ 100,000 s  =  1,000 writes/sec   (real answer: 1,157)
1,000 × 100 (read:write ratio)       =  100,000 reads/sec
100,000 × 3 (peak multiplier)        =  300,000 reads/sec at peak
```

Three lines. That is the entire estimation of the request path, and it is the number the design is built around.

### The peak multiplier

Traffic is never flat. A consumer product in one country peaks in the evening at 2–3x its daily average. A global product is flatter, maybe 1.5–2x. A product with an event spike — ticket sales, live sports, a launch — can hit 10x or more for minutes at a time, and that case deserves its own conversation because it is a capacity-planning problem, not an architecture problem.

Use **3x** as your default and state the assumption. If the interviewer says "assume the traffic is bursty," they are inviting a conversation about queues, load shedding, and rate limiting — which is Episodes 5 and 6.

### What counts as an "action"

Be careful here, because it is where estimates go wrong by 10x. "Daily active users" is not "requests." A user who opens a feed once generates one feed request but possibly fifty image requests, five analytics beacons, and a WebSocket connection that lives for twenty minutes. State the model:

> "50 million DAU, each opening the app 5 times a day, each open loading a feed of 20 items. So 250 million feed requests and 5 billion item reads per day — but the item reads hit the same cache entries, so the number that matters for the database is 250 million."

That paragraph is worth more than any single number in it.

---

## Section 5: Read/Write Ratio

The ratio is the second most important number after scale, because it tells you where to spend money.

| Ratio | Shape | What follows |
|---|---|---|
| 1000:1 or higher | Extremely read-heavy | Cache everything, many read replicas, CDN. Write path can be simple and even slow. |
| 100:1 | Read-heavy (most consumer products) | Cache + read replicas. Optimize reads; writes rarely need sharding for throughput. |
| 10:1 | Moderately read-heavy | Cache helps but does not dominate. Both paths need attention. |
| 1:1 | Balanced | Usually messaging or transactional. Partitioning is likely. |
| 1:10 (write-heavy) | Ingestion, metrics, logging | Partition the write path, batch, consider log-structured or time-series storage. Reads are analytical, not interactive. |

Two things candidates get wrong.

**Assuming read-heavy without saying so.** Most consumer products are read-heavy, so the assumption is usually right — but state it, because when it is wrong (a metrics pipeline, an IoT fleet, an audit log) it is wrong by three orders of magnitude and every downstream decision breaks.

**Forgetting that the ratio changes what you cache, not just whether you cache.** At 1000:1 you can cache aggressively with long TTLs and accept staleness, because a stale read is one of a thousand and the invalidating write is rare. At 10:1, invalidation traffic becomes a meaningful fraction of your workload and a write-through cache may beat cache-aside. Episode 4 goes into this.

---

## Section 6: Storage

The chain is four multiplications and one addition:

```
bytes per record        (pad it, say the padding out loud)
  × records per day     (= writes per day)
  = storage per day
  × 365
  = storage per year
  × replication factor  (usually 3)
  = raw capacity per year
  × retention years
  = total capacity to plan for
```

For the URL shortener:

```
500 B × 100,000,000/day  =  50 GB/day
50 GB × 365              =  18.3 TB/year
18.3 TB × 3 replicas     =  54.8 TB/year of raw capacity
5-year retention         =  91 TB logical, 274 TB raw
```

That last line is what justifies partitioning. A single relational instance on modern hardware handles a few terabytes comfortably and low tens of terabytes uncomfortably. Ninety-one terabytes on one node is not a design, so this number is the argument for sharding — and you can point at it when the interviewer asks "why did you shard?"

### The three storage mistakes

**Forgetting indexes.** A secondary index on a 500-byte row can add 20–40% to the footprint. Padding the row size covers this, which is another reason to pad.

**Forgetting replication.** Everything is stored three times. Candidates compute 18 TB and then design for 18 TB.

**Forgetting that some data never expires.** "Links live forever" from the Episode 1 transcript turns a per-year number into a cumulative one. Always ask about retention; if the answer is "forever," multiply by the horizon you plan for and say what happens after that.

### Media changes the arithmetic completely

A photo service with 10 million uploads a day at 2 MB each stores 20 TB per day — 7.3 petabytes a year before replication. That number does not go in a database. It goes in object storage, with a metadata row of a few hundred bytes in a database that is now three orders of magnitude smaller than the data it describes. Recognizing that split, out loud, straight from the storage number, is the whole lesson of the photo scenario.

---

## Section 7: Bandwidth

Two directions, and they are rarely the same size.

```
ingress (write)  =  write QPS × bytes per write
egress  (read)   =  read QPS  × bytes per response
```

Convert to bits for network capacity: **1 byte/s = 8 bits/s**, and a 10 Gbps NIC is 1.25 GB/s.

For the URL shortener: 100,000 reads/sec × 500 bytes = 50 MB/s ≈ 0.4 Gbps. Unremarkable. The correct move is to compute it in one line, declare it non-binding, and move on.

For the photo service: 5,800 reads/sec × 300 KB = 1.7 GB/s ≈ **14 Gbps average, over 40 Gbps at peak.** That is the number that shapes the design. It is why the answer includes a CDN before it includes anything else — serving 40 Gbps from origin is a different business from serving it from an edge network, and the CDN also collapses the cross-region latency problem from Section 3.

**The general rule:** if your objects are kilobytes, bandwidth is never the constraint. If they are megabytes, bandwidth is usually the constraint, and your design is mostly about moving bytes closer to users.

---

## Section 8: Cache Sizing and the 80/20 Heuristic

Access to almost any real dataset follows a power law: a small fraction of keys serves most of the reads. The interview convention is the 80/20 rule — **20% of the keys serve 80% of the requests** — and it is good enough to size a cache with.

There are two ways to apply it, they give different answers, and knowing why is worth saying.

**Method A — fraction of daily read volume.** Take one day of reads in bytes and cache 20% of it.

```
100,000 reads/s × 86,400 s     =  8.6 billion reads/day
8.6e9 × 500 B                  =  4.3 TB of read volume per day
× 20%                          =  ~900 GB
```

**Method B — the hot working set in distinct keys.** Take the number of *distinct* objects likely to be hot and size for those.

```
2 days of newly created links  =  200 million objects
200e6 × 500 B                  =  100 GB
```

Method A over-counts, because the same hot key is read thousands of times per day and you only store it once. Method B is closer to reality but requires a judgment call about what "hot" means. Use **Method B when you can characterize the hot set** (recent items, active users, trending content) and Method A as a sanity upper bound.

`estimate.py` prints both, deliberately, so you can see the gap.

### What the cache buys you

The point of sizing the cache is not the size, it is the origin load after it:

```
origin QPS = read QPS × (1 − hit rate)

100,000 reads/s at 80% hit rate  →  20,000 reads/s hitting the database
```

That is the number that decides how many read replicas you need. Always follow the cache size with the post-cache origin load; a cache size on its own justifies nothing.

And when the interviewer asks what your hit-rate assumption is based on — and they will — the correct answer is the one from the Episode 1 transcript: it is an assumption, here is how I would measure it, and here is what changes if it is wrong.

---

## Section 9: Server Count, and the Limits of the Number

```
servers = peak QPS ÷ QPS per server
```

Reasonable per-server figures, all order-of-magnitude:

| Workload | Capacity per server |
|---|---|
| Stateless API, in-memory or cache-backed | 5,000–20,000 QPS |
| API with a database round trip per request | 1,000–5,000 QPS |
| CPU-heavy work (image resize, compression) | 10–100 QPS |
| Long-lived connections (WebSocket/SSE) | 50,000–100,000 **connections**, not QPS |

That last row is why the chat scenario is different. A chat system's server count is not driven by requests per second at all — it is driven by how many concurrent connections a machine can hold, which is a memory and file-descriptor question. Ten million concurrent connections at 50,000 per machine is 200 machines, regardless of how few messages each user sends.

Whatever number you produce, add three sentences:

- **"Plus redundancy."** Round up and add capacity for the loss of a whole availability zone. Three zones with one-zone tolerance means 1.5x the computed capacity.
- **"These are stateless, so they autoscale."** If they are. If they are not, say why not — that is a design property worth flagging.
- **"The database is the interesting number, not the app servers."** Almost always true. App servers are the easy part.

---

## Section 10: The Demo — `estimate.py` Across Three Scenarios

The script is in `demos/ep02_estimation/estimate.py`. Standard library only.

```bash
cd demos/ep02_estimation
python3 estimate.py
```

It prints the reference tables from Sections 2 and 3, then runs the full pipeline for three scenarios. The values below are the script's arithmetic rendered as a comparison table; the script itself prints the same numbers as aligned text, one block per scenario.

| | URL shortener | Photo sharing | Chat |
|---|---|---|---|
| DAU | 100M | 50M | 100M |
| Writes/user/day | 1 | 0.2 | 40 |
| Writes/day | 100M | 10M | 4B |
| Read:write | 100:1 | 50:1 | 2:1 |
| Bytes per write | 500 B | 2 MB | 200 B |
| **Avg write QPS** | ~1.2K/s | ~116/s | ~46K/s |
| **Avg read QPS** | ~116K/s | ~5.8K/s | ~93K/s |
| **Peak read QPS** | ~347K/s (3x) | ~17K/s (3x) | ~185K/s (2x) |
| **Storage/day** | 50 GB | 20 TB | 800 GB |
| **Storage/year, ×3 replicas** | ~55 TB | ~22 PB | ~876 TB |
| **Egress (avg)** | ~0.5 Gbps | ~14 Gbps | ~0.15 Gbps |
| **Cache, hot working set** | ~100 GB | ~6 TB | n/a |
| **Servers at peak** | ~70 | ~4 | ~200 (connection-bound) |

Read across the rows and the lesson is immediate. Three systems, three completely different constraints.

**URL shortener** — the request rate is enormous and the data is tiny. Everything hangs off 347K reads per second against an immutable dataset. Cache hard, replicate reads, do not worry about bytes.

**Photo sharing** — the request rate is trivial (four app servers) and the bytes are enormous. Twenty-two petabytes a year of raw capacity and 14 Gbps of egress. The design is object storage plus a CDN, and almost nothing else matters. The six-terabyte "cache" number is the script telling you that RAM is the wrong tool here — that working set belongs at the CDN edge, not in Redis.

**Chat** — storage growth is significant, QPS is moderate, and the real constraint is not in the QPS column at all: ten million concurrent WebSocket connections. The script prints that separately for the chat scenario, because it is the number that sets the server count.

### Changing the assumptions

The scenarios are dataclass instances at the bottom of the file. Edit the numbers and rerun — that is the whole interface. Try these three:

```python
# 1. What if the photo service doubles image size?
bytes_per_write=4_000_000        # storage and egress both double

# 2. What if the URL shortener is 1000:1 instead of 100:1?
read_write_ratio=1000            # servers 10x, storage unchanged

# 3. What if chat users send 10 messages/day instead of 40?
writes_per_user_per_day=10       # storage drops 4x, connections unchanged
```

The third is the most instructive: the number of connections — the thing that actually sets the server count — does not move at all. That is what "find the constraint" means.

---

## Section 11: The Filled Worksheet

`demos/ep02_estimation/photo_service_worksheet.md` is the Episode 1 worksheet filled in end to end for a photo-sharing service, with the estimation section worked by hand rather than by script. Read it as the target output of four minutes of whiteboard work.

The parts worth studying:

- Every derived number has its inputs written next to it, so the interviewer can follow the arithmetic without asking
- The "one number that shapes the design" line names egress bandwidth, not QPS or storage
- The bottleneck table at the bottom answers "what breaks at 10x" for each axis separately, because 10x reads and 10x uploads have completely different answers

---

## Key Takeaways

- Estimation exists to **find the constraint**, not to produce numbers. End it by naming the one number that shapes the design.
- **86,400 → 100,000.** Round aggressively, always say which direction you rounded.
- Memorize the **latency table**: memory ~100x faster than SSD, SSD ~100x faster than a disk seek, cross-region round trip 150 ms against a 100 ms budget.
- **QPS = DAU × actions per user ÷ 100,000**, then a **2–3x peak multiplier**.
- **Storage = padded bytes × writes/day × 365 × replication factor** — and multiply again if data never expires.
- **Bandwidth is only the constraint when objects are megabytes.** For kilobyte objects, compute it in one line and move on.
- Size the cache by the **hot working set in distinct keys**, then immediately state the **post-cache origin load** — that is the number that sizes your replicas.
- **Servers = peak QPS ÷ QPS per server**, except for long-lived connections, where it is connections per machine and QPS is irrelevant.

---

## Interview Questions

**1. "How many QPS does a service with 100 million daily active users handle?"**

*Model answer:* That depends on actions per user, which I'd need to establish first. If each user performs 10 actions a day, that's 1 billion requests a day; divided by 86,400 seconds — I'll round to 100,000 — that's about 10,000 QPS average. Traffic isn't flat, so at a 3x peak multiplier that's 30,000 QPS at peak. If it's a global product the peak is flatter, maybe 2x.

*What they're probing:* Whether you convert blindly or ask for the missing input. DAU alone does not determine QPS, and a candidate who produces a number without asking about actions per user has skipped the thinking. The peak multiplier is the second checkpoint.

**2. "Estimate the storage for five years of a service that ingests 1 million events per second."**

*Model answer:* I need an event size — say 1 KB, padded, since events tend to grow. 1 million/s × 1 KB is 1 GB/s, times 86,400 is roughly 86 TB per day, times 365 is about 31 PB per year, and five years is 155 PB — before replication, which at 3x is nearly half an exabyte. That number tells me two things immediately: this is not going in a database, and retention is a business decision worth pushing back on. I'd ask whether we need raw events for five years or whether we can roll up to aggregates after 30 days, which typically cuts it by 50–100x.

*What they're probing:* Whether you accept a requirement that produces an absurd number. The technically correct answer is 155 PB; the senior answer questions the retention requirement. Interviewers set this trap deliberately.

**3. "Why round 86,400 to 100,000? Doesn't that make you wrong?"**

*Model answer:* Rounding to 100,000 makes my QPS estimate about 15% high, which is the safe direction — I over-provision rather than under-provision. More importantly, the difference between 1,157 and 1,000 QPS does not change a single architectural decision. If a design choice flipped on a 15% difference, the design has no margin, and that itself is the finding.

*What they're probing:* Whether you understand precision versus accuracy, and whether you can defend a simplification instead of apologizing for it. Candidates who get uncomfortable here often over-engineer elsewhere.

**4. "How would you size a cache for this system?"**

*Model answer:* I'd characterize the hot set rather than take a blanket percentage. For a link shortener, the hot set is recently created links plus a long tail of historically popular ones — two days of new links is 200 million objects at 500 bytes, so around 100 GB. I'd sanity-check that against 20% of a day's read volume, which comes out much larger because the same hot key is read many times but stored once. Then the number I actually care about: at an 80% hit rate, origin load drops from 100,000 to 20,000 reads per second, which sets how many read replicas I need. The cache size on its own justifies nothing.

*What they're probing:* Whether you can go past the memorized 80/20 line. Every candidate says "80/20"; few can explain what the 20% is measured over, and fewer still connect cache size to origin load.

**5. "What's the latency of a cross-region call, and why does it matter?"**

*Model answer:* Roughly 150 ms round trip for something like California to Europe — it is bounded by the speed of light in fiber, so no amount of engineering removes it. It matters because typical p99 budgets are 100–200 ms end to end, so a single synchronous cross-region call consumes the entire budget. That's the argument for read replicas near users, for CDNs, and for making cross-region writes asynchronous. A cross-region hop in the critical path is a bug, not a trade-off.

*What they're probing:* Whether physics is part of your model. Candidates who cannot state this number tend to design multi-region systems with synchronous cross-region calls and not notice.

**6. "You've estimated 70 app servers. How confident are you in that number?"**

*Model answer:* Not very, and it's the least important number I produced. It rests on a QPS-per-server figure I assumed rather than measured, and it moves by 5x depending on whether each request does a database round trip. What I am confident about is the order of magnitude — this is tens of machines, not thousands, so app-tier capacity is not the interesting problem. The database and the cache are. I'd also add zone redundancy: across three zones with one-zone tolerance, I need 1.5x whatever I computed.

*What they're probing:* Calibration. A candidate who defends a server count to two significant figures does not understand which numbers carry weight. The bonus signal is remembering redundancy headroom unprompted.

**7. "When would you *not* do estimation in an interview?"**

*Model answer:* When scale isn't the interesting axis. For a rate limiter, a permissions model, or an internal CI system, the hard parts are correctness and semantics, not volume. I'd still do a 30-second sanity pass — enough to establish "this fits on one machine" or "it doesn't," because that single fact decides whether the design is distributed at all. But I would not spend four minutes computing petabytes for a system whose answer is "it's small."

*What they're probing:* Whether the framework is a tool or a ritual. Mechanically executing all seven steps regardless of the prompt is following a script; compressing a step and saying why is a seniority signal.

**8. "Your storage estimate came out to 91 TB. What do you do with that?"**

*Model answer:* I use it to justify partitioning. A single relational instance is comfortable in the low terabytes and painful in the tens; 91 TB on one node isn't a design. So that number is the direct argument for sharding, and it sizes the shard count too — at, say, 2 TB of working data per shard, that's on the order of 50 shards, which means I now need to think about the partition key, resharding, and cross-shard queries. The estimate didn't just size the disk, it generated the next three design questions.

*What they're probing:* Whether estimates feed the design or sit in a corner of the whiteboard. The strongest signal is deriving a shard count and immediately naming the problems that come with it — which is Episode 3.

---

## Further Reading

- Jeff Dean, "Latency Numbers Every Programmer Should Know" — the original list; Section 3 is a modernized version of it
- Colin Scott, "Latency Numbers Every Programmer Should Know" (interactive, by year) — shows how these figures drift over time
- Martin Kleppmann, *Designing Data-Intensive Applications*, Chapter 1 — percentiles, tail latency, and why p99 is the number that matters
- `demos/ep02_estimation/estimate.py` — edit the scenario dataclasses and rerun; the three suggested experiments are in Section 10
- Episode 3: Storage — SQL, NoSQL, Sharding & Replication — the real decision criteria for picking a store, indexing and its cost, replication topologies, partitioning strategies, and a consistent-hash ring demo showing exactly which keys move when a node joins or leaves
