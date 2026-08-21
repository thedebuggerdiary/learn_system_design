# System Design Worksheet

**Prompt:**
**Date:**
**Time budget:** 45 min

---

## 1. Requirements — 8 min

### Functional (what it does → API and schema)

1.
2.
3.

### Out of scope (state it, write it, confirm it)

-
-
-

### Non-functional (how well → architecture)

| Property | Answer | Source |
|---|---|---|
| Scale (DAU / total users) | | asked / assumed |
| Requests (write QPS, read QPS) | | asked / assumed |
| Read:write ratio | | asked / assumed |
| Latency target (p99, per operation) | | asked / assumed |
| Consistency (stale reads OK? how stale?) | | asked / assumed |
| Availability (per operation, not per system) | | asked / assumed |
| Data retention / growth horizon | | asked / assumed |

---

## 2. Estimation — 4 min

```
DAU:                       requests per user per day:
Write QPS (avg):           = DAU x writes/user / 86,400
Read QPS (avg):            = write QPS x read:write ratio
Peak multiplier:           x        →  peak read QPS:

Bytes per record:
Storage per day:           = write QPS x 86,400 x bytes
Storage per year:          x 365            →
With replication (x3):     →

Bandwidth in (write):      = write QPS x bytes
Bandwidth out (read):      = read QPS x bytes

Cache: 20% of daily reads x bytes  →         GB
Servers: peak QPS / QPS-per-server →
```

**The ONE number that shapes this design:**

---

## 3. API — 3 min

Three to five endpoints. Request and response shape only — not full OpenAPI.

```
POST   /
       req:
       res:

GET    /
       req:
       res:
```

Cross-cutting: auth, pagination style, idempotency key, rate limit headers.

---

## 4. Data Model — 5 min

### Entities and keys

| Entity | Primary key | Notable fields | Est. rows |
|---|---|---|---|
| | | | |
| | | | |

### Access patterns (write these before choosing a store)

1. Given ___, fetch ___
2. Given ___, list ___ ordered by ___
3.

### Store choice

**Choice:**
**Because:**
**Cost of this choice:**
**Partition key:**  → does it produce hot keys?

---

## 5. High-Level Design — 8 min

```
  Client
    │
    ▼
  [ CDN / edge ]
    │
    ▼
  [ Load balancer ]
    │
    ▼
  [ API / service ]────►[ Cache ]
    │                       │
    ▼                       ▼
  [ Queue ]              [ Store ]
    │
    ▼
  [ Worker ]
```

Every box, one line:

| Box | Requirement it satisfies | Cost it adds |
|---|---|---|
| | | |
| | | |

---

## 6. Deep Dive — 12 min

Candidate topics I am ready to go three levels down on:

- [ ]
- [ ]
- [ ]

Chosen by interviewer:

---

## 7. Bottlenecks — 5 min

| At 10x | What breaks first | What I'd do |
|---|---|---|
| 10x reads | | |
| 10x writes | | |
| 10x data | | |
| 10x users in one region | | |

**Single points of failure:**
**What degrades gracefully, and to what:**
**What I would monitor first in production:**

---

## Post-mortem (fill this in after every practice run)

- Minutes spent before drawing anything:
- Did I state out-of-scope? y / n
- Did I name the one number? y / n
- Where did I go silent for more than 15 seconds?
- What did I add without justifying?
