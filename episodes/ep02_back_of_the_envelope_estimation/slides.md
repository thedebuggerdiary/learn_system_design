---
marp: true
theme: default
paginate: true
backgroundColor: #ffffff
---

# Back-of-the-Envelope Estimation

### Episode 2 — System Design for Interviews
**The Debugger Diary**

---

## Nobody Is Checking Your Arithmetic

100,000,000 ÷ 86,400 = 1,157. You said 1,200. Nobody cares.

What estimation actually tests: **can you tell a one-machine system from a thousand-machine system?**

That difference *is* architecture. Without it you cannot justify sharding, a cache, or a queue — so every later decision is decoration.

And it does one more thing: **it finds the constraint.**

---

## Three Systems, Three Constraints

| System | What shapes it | What doesn't matter |
|---|---|---|
| URL shortener | Read QPS (~350K/s peak) | Bandwidth (half a gigabit) |
| Photo sharing | Egress (tens of Gbps) | QPS (a few thousand) |
| Chat | Concurrent connections (millions) | 200 bytes per message |

Same boxes on a whiteboard. Completely different problems.

If you finish estimation without saying **"the number that shapes this design is X"** — you did arithmetic, not estimation.

---

## Powers of Two

| Power | Approx | Name | Bytes |
|---|---|---|---|
| 2¹⁰ | 1 thousand | Kilo | 1 KB |
| 2²⁰ | 1 million | Mega | 1 MB |
| 2³⁰ | 1 billion | Giga | 1 GB |
| 2⁴⁰ | 1 trillion | Tera | 1 TB |
| 2⁵⁰ | 1 quadrillion | Peta | 1 PB |

```
bytes ─×1000─► KB ─×1000─► MB ─×1000─► GB ─×1000─► TB ─×1000─► PB
```

Decimal units. Say it once, move on.

---

## What Things Weigh

| Thing | Working size |
|---|---|
| ASCII character | 1 B |
| UUID (bytes / string) | 16 B / 36 B |
| Timestamp | 8 B |
| Short URL row | ~500 B |
| Chat message row | ~200 B |
| Short text post + metadata | ~1 KB |
| Thumbnail | 50–300 KB |
| Phone photo | 2–5 MB |
| Minute of 1080p video | ~50 MB |

Estimation is mostly knowing weights, not doing arithmetic.

---

## 86,400 → 100,000

```
86,400 seconds/day   →   call it 100,000
```

~15% low, which makes your QPS ~15% **high** — over-provision, not under.
**Say that out loud.** Rounding you can defend is a signal.

The rules:

- Round hard, and name the direction
- One significant figure is usually enough
- Write every derived number on the board — you will use it three times
- Stop when the number stops changing the design

Also: 2.5M seconds/month, ~30M seconds/year.

---

## Latency Numbers Worth Memorizing

| Operation | Latency |
|---|---|
| L1 cache reference | 1 ns |
| Main memory reference | 100 ns |
| Compress 1 KB | 2 µs |
| Send 1 KB over 1 Gbps | 10 µs |
| SSD random read | 100 µs |
| Round trip in datacenter | 500 µs |
| Read 1 MB from SSD | 1 ms |
| Disk seek (spinning) | 10 ms |
| Read 1 MB from disk | 20 ms |
| Round trip CA ⇄ Netherlands | 150 ms |

---

## Three Conclusions From That Table

**Memory ~100x faster than SSD. SSD ~100x faster than a disk seek.**
→ The entire justification for a cache. This table is your evidence.

**Cross-region round trip: 150 ms. Typical p99 budget: 100 ms.**
→ One synchronous cross-region call spends the whole budget. Read replicas near users. CDNs. Async cross-region writes.

**Sequential beats random by orders of magnitude, on every medium.**
→ Why log-structured stores exist. Why "append-only" shows up everywhere.

Count the hops in your critical path. Say the number.

---

## DAU → QPS

```
                DAU × actions per user per day
average QPS  =  ─────────────────────────────
                    86,400  (call it 100,000)

peak QPS     =  average QPS × 2–3x
```

URL shortener:

```
100,000,000 creates/day ÷ 100,000   =   1,000 writes/s
1,000 × 100 (read:write)            = 100,000 reads/s
100,000 × 3 (peak)                  = 300,000 reads/s
```

Three lines. That is the whole request-path estimate.

---

## Peak, and What Counts as an "Action"

**Peak multiplier** — single-country consumer app: 2–3x. Global: 1.5–2x. Event spike (ticket sale, live sports): 10x+, and that is a capacity conversation, not an architecture one. **Default to 3x and say so.**

**DAU is not requests.** This is where estimates go wrong by 10x:

> "50M DAU × 5 app opens × 20 feed items = 250M feed requests and 5B item reads per day — but the item reads hit the same cache entries, so the number that matters for the database is 250M."

That sentence is worth more than any number in it.

---

## Read:Write Ratio — Where You Spend Money

| Ratio | Shape | What follows |
|---|---|---|
| 1000:1+ | Extremely read-heavy | Cache everything, CDN, many replicas |
| 100:1 | Most consumer products | Cache + replicas; optimize the read path |
| 10:1 | Moderate | Cache helps but doesn't dominate |
| 1:1 | Balanced | Messaging/transactional; expect partitioning |
| 1:10 | Write-heavy: metrics, logs, IoT | Partition writes, batch, log-structured store |

Assuming read-heavy is usually right. **Saying it out loud is always right** — when it's wrong, it's wrong by three orders of magnitude.

---

## Storage: The Chain

```
  bytes per record        (PAD IT, say the padding out loud)
× records per day
= storage per day
× 365
= storage per year
× replication factor      (usually 3)
= raw capacity per year
× retention years
= what you actually plan for
```

```
500 B × 100M/day     =  50 GB/day
      × 365          =  18.3 TB/year
      × 3 replicas   =  54.8 TB/year raw
      × 5 years      =  91 TB logical, 274 TB raw
```

That last line is why you shard. Point at it when asked.

---

## The Three Storage Mistakes

**Forgetting indexes** — a secondary index adds 20–40% to a row's footprint. Padding covers it. Another reason to pad.

**Forgetting replication** — everything is stored three times. Candidates compute 18 TB and then design for 18 TB.

**Forgetting that data never expires** — "links live forever" turns a per-year number into a cumulative one.

Always ask about retention. If the answer is "forever," multiply by your horizon and say what happens after it.

---

## Media Changes the Arithmetic Entirely

```
10M uploads/day × 2 MB  =  20 TB/day  =  7.3 PB/year  (before replication)
10M metadata rows × 500 B =  5 GB/day  =  1.8 TB/year
                             ^^^^^^^^
        three orders of magnitude apart
```

That split **is** the design: blobs to object storage, a few hundred bytes of metadata to a database that is now tiny by comparison.

Say it out loud, straight off the storage number. That is the whole photo-service lesson.

---

## Bandwidth

```
ingress = write QPS × bytes per write
egress  = read QPS  × bytes per response
```

1 byte/s = 8 bits/s. A 10 Gbps NIC is 1.25 GB/s.

```
URL shortener:  100K/s × 500 B    =  50 MB/s  ≈  0.4 Gbps   (ignore it)
Photo service:  5.8K/s × 300 KB   = 1.7 GB/s  ≈   14 Gbps   (design for it)
                                      at peak  ≈   40 Gbps
```

**Kilobyte objects: bandwidth is never the constraint. Megabyte objects: it usually is** — and the design becomes "move bytes closer to users."

---

## Cache Sizing — Two Ways to Use 80/20

**Method A — 20% of one day's read volume**
```
100K reads/s × 86,400 × 500 B  =  4.3 TB/day
× 20%                          =  ~900 GB
```

**Method B — the hot working set in distinct keys**
```
2 days of new links = 200M objects × 500 B  =  100 GB
```

A over-counts: a hot key is read thousands of times, stored **once**.
**Design with B. Use A as a sanity upper bound.** `estimate.py` prints both.

---

## What the Cache Actually Buys You

```
origin QPS = read QPS × (1 − hit rate)

100,000 reads/s at 80% hit rate  →  20,000 reads/s at the database
```

**That** is the number that sizes your read replicas.

A cache size on its own justifies nothing. Always follow it with the post-cache origin load.

When they ask what your hit rate is based on: *"It's an assumption. I'd instrument it. At 50% instead of 80%, origin load triples and I'd need a bigger cache or more replicas — I'd measure before buying either."*

---

## Server Count

```
servers = peak QPS ÷ QPS per server
```

| Workload | Capacity per server |
|---|---|
| Stateless API, cache-backed | 5,000–20,000 QPS |
| API with a DB round trip | 1,000–5,000 QPS |
| CPU-heavy (image resize) | 10–100 QPS |
| Long-lived connections | 50,000–100,000 **connections** |

That last row is why chat is different: **10M connections ÷ 50K per box = 200 machines**, no matter how few messages anyone sends.

Then: *plus zone redundancy (×1.5). And the database is the interesting number, not the app tier.*

---

## `estimate.py` — Read Across the Rows

```bash
cd demos/ep02_estimation && python3 estimate.py
```

| | Shortener | Photos | Chat |
|---|---|---|---|
| Writes/day | 100M | 10M | 4B |
| Read QPS (peak) | ~347K/s | ~17K/s | ~185K/s |
| Storage/yr (×3) | 55 TB | 22 PB | 876 TB |
| Egress (avg) | 0.5 Gbps | 14 Gbps | 0.15 Gbps |
| Servers | ~70 | ~4 | ~200 (conns) |

Set chat to 10 messages/day instead of 40: storage drops 4x, **server count does not move**. The constraint was never messages.

---

## Key Takeaways

- Estimation exists to **find the constraint** — end by naming the one number
- **86,400 → 100,000.** Round hard, name the direction
- Memory ~100x SSD, SSD ~100x disk seek, **cross-region 150 ms vs a 100 ms budget**
- **QPS = DAU × actions ÷ 100,000**, then ×2–3 for peak
- **Storage = padded bytes × writes/day × 365 × replication**, again if nothing expires
- Bandwidth binds only when objects are **megabytes**
- Size the cache by **hot working set**, then state **post-cache origin load**
- Servers = peak QPS ÷ per-server QPS — except for **connections**, where QPS is irrelevant

---

## What's Next — Episode 3

**Storage: SQL, NoSQL, Sharding & Replication**

- The real SQL vs NoSQL criteria — not "NoSQL scales"
- Indexes, and when a wrong index is worse than no index
- Normalization vs denormalization
- Leader-follower, multi-leader, and quorum replication
- Partitioning strategies, hot keys, resharding, cross-shard joins
- `hash_ring.py` — exactly which keys move when a node joins, with and without virtual nodes

**The Debugger Diary** — System Design for Interviews
_"Understand the tools, not just the syntax."_
