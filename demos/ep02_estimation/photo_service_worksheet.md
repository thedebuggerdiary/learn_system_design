# System Design Worksheet — FILLED

**Prompt:** Design a photo-sharing service (upload, view, follow).
**Time budget:** 45 min
**This is what the Episode 1 worksheet looks like after ~13 minutes of a real session.** Arithmetic worked by hand, not by script — `estimate.py` divides by 86,400 where this sheet rounds to 100,000, so its numbers run ~15% lower.

---

## 1. Requirements — 8 min

### Functional

1. Upload a photo (with a caption)
2. View a photo, and view a user's photos
3. Follow another user; see followed users' photos in a feed

### Out of scope

- Comments, likes, direct messages
- Stories / ephemeral content
- Search and discovery
- Video

Confirmed with interviewer at 2:10. Feed ranking explicitly out — chronological only.

### Non-functional

| Property | Answer | Source |
|---|---|---|
| Scale (DAU) | 50M | asked |
| Uploads | 0.2 per user per day → **10M uploads/day** | asked ("a fifth of users post daily") |
| Views | 50 per upload → **500M views/day** | assumed, confirmed |
| Read:write ratio | 50:1 | derived |
| Latency p99 | View: **< 200 ms** (image first byte). Upload: **< 2 s** to acknowledge, rendering async | assumed, confirmed |
| Consistency | Eventual is fine for the feed (seconds). Read-your-writes required for **your own** uploads | asked — interviewer specifically wanted this distinction |
| Availability | Viewing: 99.99%. Uploading: 99.9% is acceptable — a failed upload is retried by the client | assumed |
| Retention | Forever. Photos are never deleted unless the user deletes them | asked |
| Geography | Global, users in every region | asked |

**Note written on board:** photos are **immutable** once rendered. No cache invalidation on the hot path.

---

## 2. Estimation — 4 min

All divisions by 86,400 rounded to 100,000 → estimates run ~15% high, which is the safe direction.

```
REQUEST RATE
  Uploads/day        10M
  Upload QPS         10M / 100K              =     100 /s
  View QPS           500M / 100K             =   5,000 /s
  Peak (3x)          uploads 300/s, views   =  15,000 /s

  Feed opens         50M DAU x 5 opens/day   =    250M/day
  Feed QPS           250M / 100K             =   2,500 /s   (peak 7,500/s)

STORAGE  -- the object store
  Original           2 MB (padded from ~1.5 MB average phone photo)
  Renditions         3 sizes, +20% of original  = 0.4 MB
  Per photo          2.4 MB
  Per day            10M x 2.4 MB            =   24 TB/day
  Per year           24 TB x 365             =  8.8 PB/year
  x3 replication                             = 26 PB/year of raw capacity
  5-year horizon                             = 130 PB raw

STORAGE  -- the metadata database
  Row: photo_id, user_id, caption, timestamps, object keys, dims
                                             =   500 B padded
  Per day            10M x 500 B             =    5 GB/day
  Per year                                   =  1.8 TB/year
  x3, 5 years                                =   27 TB

  ^^ THREE ORDERS OF MAGNITUDE apart. That split is the design.

BANDWIDTH
  Ingress            100/s x 2 MB            =  200 MB/s  =  1.6 Gbps
  Egress (avg)       5,000/s x 300 KB        =  1.5 GB/s  =   12 Gbps
  Egress (peak 3x)                           =  4.5 GB/s  =   36 Gbps

CACHE / EDGE
  Hot set = 2 days of renditions, distinct:
                     20M objects x 300 KB    =    6 TB
  Too big for RAM. Belongs at the CDN edge, not in Redis.
  Metadata cache (feed rows, user rows):
                     hot 20% of 1.8 TB/yr    =  ~50 GB   -> fits in Redis easily
  Origin load at 90% CDN hit rate:
                     5,000/s x 0.10          =    500 /s  to object storage

SERVERS
  Feed/API           7,500 peak / 5,000 QPS each  =  2  -> 6 with 3-zone redundancy
  Render workers     10M x 3 renditions/day = 30M/day = 300/s
                     at ~50 renditions/s/worker    =  6  -> 18 at peak
  Image serving      handled by CDN, not by us
```

**The ONE number that shapes this design:** **36 Gbps of peak egress against immutable objects.**

Not QPS — the API tier is six machines. Not storage cost alone — that is a procurement problem, not an architecture one. Egress is what forces a CDN to the front of the diagram, and immutability is what makes the CDN cheap (infinite TTL, content-addressed URLs, zero invalidation).

---

## 3. API — 3 min

```
POST   /v1/photos:initiate
       req:  {content_type, size_bytes, caption}
       res:  {photo_id, upload_url, expires_at}
       -> presigned URL. Bytes go client -> object store DIRECTLY.
          They never pass through our API tier. That is what keeps
          ingress off our servers and the API at six machines.

POST   /v1/photos/{photo_id}:complete
       req:  {etag}
       res:  {photo_id, status: "processing"}
       -> enqueues rendering. Returns immediately (< 2 s requirement).

GET    /v1/photos/{photo_id}
       res:  {photo_id, user_id, caption, created_at,
              renditions: {thumb, medium, full}}   <- CDN URLs

GET    /v1/feed?cursor=<opaque>&limit=20
       res:  {items: [...], next_cursor}
       -> cursor pagination on (created_at, photo_id). Never offset —
          offset pagination on an append-heavy table degrades and skips.
```

Cross-cutting: bearer token auth; `Idempotency-Key` on both POSTs; rate limit headers on every response.

---

## 4. Data Model — 5 min

### Entities and keys

| Entity | Primary key | Notable fields | Est. rows |
|---|---|---|---|
| `photos` | `photo_id` (Snowflake-style, time-sortable) | `user_id`, `caption`, `object_key`, `status` | 3.6B/yr |
| `users` | `user_id` | `handle`, `display_name`, `photo_count` | 50M+ |
| `follows` | `(follower_id, followee_id)` | `created_at` | ~5B |
| `feed_cache` | `(user_id, photo_id)` | precomputed, in Redis | hot users only |
| blobs | `object_key` in object storage | originals + 3 renditions | 4 per photo |

### Access patterns (written before choosing a store)

1. Given `photo_id`, fetch one photo's metadata — point lookup, very hot
2. Given `user_id`, list that user's photos newest-first — range scan on a partition
3. Given `user_id`, list followees — range scan
4. Given `user_id`, fetch the feed — fan-out, see deep dive
5. Given `photo_id`, fetch bytes — object storage, served by CDN, never touches the DB

### Store choice

**Blobs:** object storage (S3-class). Not negotiable at 130 PB.
**Metadata:** partitioned relational or a wide-column store, partitioned by `user_id`.
**Because:** every access pattern is keyed by `user_id` or `photo_id`; there are no cross-user joins on the read path; 27 TB does not fit one node.
**Cost of this choice:** no global "recent photos" query without a scatter-gather, and follower counts must be maintained as counters rather than computed.
**Partition key:** `user_id`. Hot-key risk: an account with 100M followers is a hot *read* key on the follows table — handled in the deep dive.

---

## 5. High-Level Design — 8 min

```
   Mobile / web client
         │
         │  1. initiate            4. GET image bytes
         ▼                              │
   ┌──────────┐                         ▼
   │   CDN    │◄────────────────  [ edge PoPs, ~90% hit ]
   └────┬─────┘                         │
        │ miss                          │
        ▼                               ▼
   ┌─────────────┐              ┌──────────────────┐
   │ API tier    │              │  Object storage  │
   │ (6 nodes)   │              │  originals +     │
   └──┬───────┬──┘              │  3 renditions    │
      │       │                 └────────▲─────────┘
      │       │  2. presigned PUT         │
      │       └──── client ──────────────►│  (bytes never touch API tier)
      │                                   │
      ▼                                   │
   ┌──────────┐   ┌───────────┐   ┌───────┴────────┐
   │ Metadata │   │  Redis    │   │ Render workers │
   │ DB       │   │  feed +   │   │ (18 at peak)   │
   │ (sharded │   │  hot rows │   └───────▲────────┘
   │ by user) │   └───────────┘           │
   └──────────┘                    ┌──────┴──────┐
                                   │  Job queue  │  3. render async
                                   └─────────────┘
```

| Box | Requirement it satisfies | Cost it adds |
|---|---|---|
| CDN | 36 Gbps peak egress; global p99 < 200 ms | Cost per GB; a purge story we mostly avoid via immutability |
| Presigned upload | Keeps 1.6 Gbps ingress off the API tier | Two-step upload protocol; orphaned blobs need a sweeper |
| Job queue | Upload ack < 2 s while rendering takes seconds | Photos are briefly `processing`; the client must handle that state |
| Redis | Feed reads and hot metadata; 500/s origin load | Another thing to operate; stale-on-failure behaviour to define |
| Sharded metadata DB | 27 TB, and per-user access patterns | No cross-user joins; resharding is real work |

---

## 6. Deep Dive — 12 min

Ready to go three levels down on:

- [x] **Feed generation** — fan-out on write vs read, and the celebrity problem
- [x] **The upload pipeline** — presigned URLs, the orphan-blob sweeper, idempotency on retry
- [ ] Rendering pipeline internals (queue depth, retries, poison messages)
- [ ] Multi-region: where the metadata leader lives, and what "read-your-writes" means when the leader is 150 ms away

**Chosen by interviewer:** feed generation.

---

## 7. Bottlenecks — 5 min

| At 10x | What breaks first | What I'd do |
|---|---|---|
| 10x views (50K/s) | CDN cost, then origin misses at 5,000/s | Raise TTLs (safe — immutable), add a second cache tier at origin, tune rendition sizes down |
| 10x uploads (100M/day) | Render worker fleet and object-store write rate; 240 TB/day | Scale workers horizontally (embarrassingly parallel), batch renditions, defer non-primary sizes to first request |
| 10x data (1.3 EB) | Nothing architecturally — it is a cost problem | Lifecycle tiering: move photos older than 90 days to cold storage; keep renditions hot |
| 10x users in one region | Metadata leader is single-region; cross-region write latency | Region-local shards keyed by user home region; accept that cross-region follows are eventually consistent |

**Single points of failure:** the metadata shard for a given user (mitigated by leader-follower replication with automatic failover); the job queue (mitigated by partitions and a DLQ).

**What degrades gracefully, and to what:** if rendering is down, uploads still succeed and photos stay `processing`. If the feed service is down, direct photo and profile views still work. If Redis is down, feed reads fall back to the database at ~10x the latency and we shed load rather than fail.

**What I'd monitor first:** CDN hit rate (the single number that decides both cost and origin survival), then render queue depth, then p99 on feed reads.

---

## Post-mortem

- Minutes before drawing anything: **12**
- Stated out-of-scope: yes, at 2:10
- Named the one number: yes — peak egress, not QPS
- Went silent: once, ~20 s while working out the metadata-vs-blob size split. Should have narrated the division out loud.
- Added without justifying: Redis. Said "and a cache here" before establishing the 500/s origin figure that justifies it. Caught it and backfilled, but the justification should have come first.
