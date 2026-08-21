---
marp: true
theme: default
paginate: true
backgroundColor: #ffffff
---

# What the Interview Actually Tests

### Episode 1 — System Design for Interviews
**The Debugger Diary**

---

## The Prompt Is Not the Question

> "Design a URL shortener."

You are not being asked to design a URL shortener.

You are being asked to show **how you make technical decisions under uncertainty, with a colleague in the room.**

The design is the medium. It is not the message.

There is no right answer. There is a **defended** answer and an **undefended** one.

---

## What the Rubric Actually Scores

| Signal | Present | Absent |
|---|---|---|
| Requirements gathering | Asks before designing | Draws in minute one |
| Structured thinking | You can tell where they are | Jumps around |
| Justified trade-offs | "Postgres, because..." | "We'll use Cassandra" |
| Depth on demand | Three levels down on one box | Everything stays boxes |
| Handling the unknown | "My assumption is X" | Bluffs, or freezes |
| Communication | Narrates, checks in, adjusts | Silent, then presents |

Not on the list: memorized architectures, database internals, the "right" answer.

---

## The 45 Minutes

```
 0:00  ┌────────────────────────────────────────────┐
       │  Requirements + scoping       8 min        │ ← rounds are LOST here
 0:08  ├────────────────────────────────────────────┤
       │  Estimation                   4 min        │
 0:12  ├────────────────────────────────────────────┤
       │  API surface                  3 min        │
 0:15  ├────────────────────────────────────────────┤
       │  Data model                   5 min        │
 0:20  ├────────────────────────────────────────────┤
       │  High-level design            8 min        │
 0:28  ├────────────────────────────────────────────┤
       │  Deep dive (they pick)       12 min        │ ← rounds are WON here
 0:40  ├────────────────────────────────────────────┤
       │  Bottlenecks + wrap-up        5 min        │
 0:45  └────────────────────────────────────────────┘
```

---

## The Framework — Seven Steps

```
1. Requirements   →  functional / non-functional / out of scope
       │
2. Estimation     →  DAU → QPS → storage → bandwidth
       │
3. API            →  the 3–5 endpoints that matter
       │
4. Data model     →  entities, keys, access patterns
       │
5. High-level     →  client → edge → service → store
       │
6. Deep dive      →  one or two components, three levels down
       │
7. Bottlenecks    →  what breaks at 10x
```

Steps **1 and 2 are non-negotiable**. Step **6 decides the round**.

---

## Announce It Out Loud

First 30 seconds, once:

> "Let me start with requirements and scope, do some quick estimation, sketch the API and data model, then the high-level design — and we can go deep wherever you want. Does that work?"

Costs 15 seconds. Buys three things:

- The interviewer knows where you are going
- They can redirect you **early** instead of at minute 30
- You demonstrated structure before saying anything technical

---

## Functional vs Non-Functional

**Functional** — what the system does.
Features. Shapes your **API and schema**.

**Non-functional** — how well it must do it.
Properties. Shapes your **architecture**.

```
"Store and retrieve images"
        │
        ├── 1,000 users        → a folder on a disk
        │
        └── 100M users, global → object store + CDN + metadata DB
                                  + async thumbnail pipeline
```

Same feature. Different system. Only the non-functional column moved.

---

## URL Shortener — Both Columns

| Functional | Non-functional |
|---|---|
| Create short link from long URL | 100M creates/day |
| Redirect short → long | 100:1 read:write |
| Custom alias | Redirect p99 < 100 ms |
| Expiry | 99.99% redirect availability |
| Click analytics | Links immutable once created |

Left column: two endpoints, one table. Every shortener has it.

Right column: read-heavy, cache in front of a KV store, ~120K reads/sec, **no invalidation on the hot path**.

---

## The Five Questions — Ask Every Time

| Property | The question | What it changes |
|---|---|---|
| **Scale** | Users, requests, data volume? | Whether you shard at all |
| **Read/write** | Which way is it loaded? | Cache placement, replicas |
| **Latency** | Acceptable p99? | Sync vs async boundaries |
| **Consistency** | Is a stale read OK? For how long? | Replication mode, quorums |
| **Availability** | Cost of downtime? | Failover, degradation |

---

## Availability Is Per-Operation

Not per-system.

```
URL shortener down for 10 minutes:

  CREATE path down   →  users annoyed, retry later
  REDIRECT path down →  every link ever shared is broken
```

**Design redirects for four nines. Accept less on writes.**

One sentence. More judgment than three paragraphs of architecture.

---

## Scoping Out Loud

"Design Twitter" is a 500-engineer problem, handed to you for 45 minutes. **On purpose.**

Propose the cut yourself:

> "Twitter has posting, timeline, follows, search, trends, DMs, notifications, ads. In 45 minutes I'd like to focus on posting and the home timeline — that's where the interesting scale problem is — and scope out search and ads. Does that match what you want to see?"

You showed you know the surface. You picked the **hard** part. You gave them a cheap way to steer you.

---

## Write "OUT OF SCOPE" on the Board

It is a deliverable, not a formality.

- Stops **you** wandering into ads at minute 30
- Stops **them** wondering whether you forgot search
- Gives you a legitimate answer when time runs short

```
OUT OF SCOPE
  - analytics
  - expiry
  - user accounts
```

Three lines. Prevents an entire failure mode.

---

## Ask vs Assume

| Worth asking | Waste of time |
|---|---|
| "Read/write ratio?" | "What language should I use?" |
| "Do links expire?" | "Microservices or monolith?" |
| "Global or single-region?" | "Which cloud provider?" |
| "Roughly how many DAU?" | Anything you can assume and state |

**Ask when the answer changes your design. Assume and state when it doesn't.**

"I'll assume web and mobile clients over HTTPS, and we own the client." Five seconds, no reply needed.

---

## Failure Mode 1 — Jumping to a Solution

Prompt lands. You draw a load balancer, three app servers, a database, a Redis box.

Two minutes in: a diagram that is technically fine and **entirely unjustified**.

The read: *this person pattern-matches instead of reasoning. They'd bring the same diagram to any problem.*

**The fix is mechanical: your hand does not touch the board for five minutes.**

---

## Failure Mode 2 — Designing Silently

Ninety seconds of thought, then a finished answer.

From outside, that is indistinguishable from not knowing what to do — and they cannot rescue you.

> "I could shard by user ID or timestamp. Timestamp gives sequential writes but every write hits the same shard — hot partition. User ID spreads writes but makes the global timeline a scatter-gather. Writes are the constraint, so: user ID, and I pay for read fan-out."

25 seconds. Rejected alternative, reason, acknowledged cost.

---

## Failure Modes 3 and 4

**3 — Unbounded scope**
Minute 40: eleven boxes, none deep, no time for the deep dive. Breadth without depth reads as shallowness.
*Two components designed properly beats eleven named.*

**4 — Unjustified magic**
"We'll put Kafka here." Why? "For scalability."
That is a stack trace with no line numbers.

Every box survives one question:
**which requirement does this satisfy, and what does it cost me?**

---

## Justify Every Box

| Box | Bad | Good |
|---|---|---|
| Cache | "For performance" | "100:1 reads, hot 20% serves 80% — 30 GB absorbs most of it" |
| Queue | "For scalability" | "Thumbnails take 2 s, upload must return in 200 ms" |
| NoSQL | "SQL doesn't scale" | "Single-key access, no joins, 40 TB across 20 shards" |
| CDN | "For static assets" | "Images immutable, read globally, origin is 300 ms away" |

If the justification isn't immediate — **don't draw the box.**

---

## The One-Page Worksheet

```
┌─ REQUIREMENTS ───────────────────────────────────────┐
│ Functional:              Non-functional:             │
│  1.                       Scale (DAU/QPS):           │
│  2.                       Read:write ratio:          │
│ Out of scope:             Latency p99:               │
│                           Consistency:               │
│                           Availability:              │
├─ ESTIMATION ─────────────────────────────────────────┤
│ Write QPS:      Read QPS:      Peak x:               │
│ Storage/yr:     Bandwidth:                           │
│ The ONE number that shapes the design:               │
├─ API / DATA MODEL / HIGH-LEVEL / DEEP DIVE ──────────┤
└──────────────────────────────────────────────────────┘
```

`demos/ep01_framework_worksheet/worksheet.md` — redraw it from memory in 30 s.

---

## The One Number

Every good design has exactly one number that shapes it.

```
URL shortener   →  read QPS            (120K/s)
Video platform  →  storage growth/day  (TB/day)
Chat            →  concurrent conns    (millions)
Rate limiter    →  decision latency    (sub-ms)
```

Naming it forces you to decide **what the problem actually is**.

If you can't name it, you haven't understood the prompt yet.

---

## Transcript — Minutes 0 to 2

**0:00** — "Requirements and scope first, then estimation, API, data model, high-level design, and we can go deep wherever you'd like. Sound good?"

**0:20** — "Create and redirect. Are custom aliases and expiry in scope?"
→ *"Aliases yes, expiry no."*

**0:45** — "Analytics — I'd like to scope that out, it's a separate pipeline."
→ *"Scope it out."*

**1:10** — "How many links created per day?" → *"100 million."*

**1:20** — "Redirects heavily outnumber creates — is 100:1 reasonable?"
→ *"Fine."*

**Proposed a number, asked for confirmation. Faster, and it shows a prior.**

---

## Transcript — Minutes 2 to 3

**2:15** — "Availability differs per operation here. Creates down for ten minutes: users annoyed. Redirects down: every link ever shared is broken. I'll design redirects for four nines."

**2:50** — "After I create a link, must it be readable immediately?"
→ *"What would you do with each?"*

**3:00** — "Immediate means leader reads or read-your-writes routing. A couple of seconds means I serve entirely from replicas and cache — much cheaper at 100:1. I'd argue eventual: the creator isn't usually the clicker."

They asked a trade-off instead of answering. He answered **both branches**, picked one, justified it from a number established 90 seconds earlier.

---

## The Board at 3:40 — Nothing Drawn Yet

```
FUNCTIONAL              NON-FUNCTIONAL
- shorten(longUrl)      - 100M creates/day
- redirect(short)       - 100:1 read:write
- custom alias          - redirect p99 < 100ms
                        - redirect availability 99.99%
OUT OF SCOPE            - eventual consistency OK (assumed)
- analytics             - links immutable, no expiry
- expiry
- user accounts
```

Four minutes in. Scope bounded, five NFRs captured, one design-shaping number found, zero boxes.

**On schedule.**

---

## Key Takeaways

- The round scores **how you decide**, not what you decide
- Budget it: **8 minutes on requirements, 12 on the deep dive**
- **NFRs change the architecture; FRs change the API** — collect more NFRs
- Ask about **scale, read/write, latency, consistency, availability** every time
- **Propose the scope cut yourself** — "out of scope" on the board is a deliverable
- Four failure modes: solution-jumping, silence, unbounded scope, unjustified magic
- Every box answers: **which requirement, at what cost?**
- Name **the one number that shapes the design**

---

## What's Next — Episode 2

**Back-of-the-Envelope Estimation**

- Powers of two, and the latency numbers worth memorizing
- DAU → QPS, and the peak multiplier
- Storage per year, bandwidth, cache sizing, server count
- `estimate.py` run against three scenarios
- A filled worksheet for a photo-sharing service

**The Debugger Diary** — System Design for Interviews
_"Understand the tools, not just the syntax."_
