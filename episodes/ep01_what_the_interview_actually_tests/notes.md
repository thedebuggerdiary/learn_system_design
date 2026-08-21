# Episode 1 — What the Interview Actually Tests

**Series:** System Design for Interviews
**Channel:** The Debugger Diary
**Prerequisites:** You ship code in at least one language. No distributed-systems background needed.
**Duration:** 15–18 minutes

---

## Episode Overview

By the end of this episode you will know what a system design interview is actually scoring, you will have a seven-step framework that fits any prompt, and you will have a one-page worksheet you can redraw from memory in thirty seconds at the start of every practice session. You will also have read an annotated transcript of the first eight minutes of a real answer — the part where most candidates lose the round before they have drawn a single box.

The episode covers the shape of the 45 minutes, the difference between functional and non-functional requirements and why only one of those two changes your architecture, how to scope out loud instead of silently, and the four failure modes that sink otherwise strong engineers.

Artifacts for this episode are in `demos/ep01_framework_worksheet/`.

---

## Section 1: What the Interview Is Actually Measuring

The prompt is "design a URL shortener." The thing being measured is not whether you know how to design a URL shortener.

Interviewers are calibrated against a rubric, and the rubric is roughly the same everywhere:

| Signal | What it looks like when present | What it looks like when absent |
|---|---|---|
| **Requirements gathering** | Asks who uses it, at what scale, with what guarantees, before designing | Starts drawing boxes in the first minute |
| **Structured thinking** | Moves through a visible order; you can tell where they are | Jumps between the schema, the CDN, and the auth flow |
| **Justified trade-offs** | "Postgres, because we need transactional writes and 500 GB fits on one machine" | "We'll use Cassandra" with no criterion offered |
| **Depth on demand** | Can go three levels down on at least one component | Everything stays at box-and-arrow level |
| **Handling the unknown** | "I don't know Kafka's exact retention semantics; my assumption is X" | Bluffs, or freezes |
| **Communication** | Narrates; checks in; adjusts when the interviewer pushes | Silent for four minutes, then presents a finished answer |

Notice what is not on that list: knowing the internals of a specific database, memorizing the architecture of a real company's product, or arriving at "the right answer." There is no right answer. There is a defensible answer and an undefended one.

The most useful reframe: **you are not being asked to design a system, you are being asked to demonstrate how you make technical decisions under uncertainty with a colleague in the room.** The design is the medium, not the message.

### The interviewer's actual job

The interviewer has to write, within an hour, a paragraph that says either "I would give this person a design problem on my team" or "I would not, and here is why." Everything you do should make that first paragraph easier to write. Ambiguity is your enemy — an interviewer who cannot tell whether you understood partitioning will not give you the benefit of the doubt.

---

## Section 2: The 45 Minutes, Minute by Minute

Loops vary between 45 and 60 minutes. Assume 45 and you will never run out of time. Here is the budget that works:

```
 0:00  ┌───────────────────────────────────────────────┐
       │  Requirements + scoping          8 minutes    │  ← where rounds are lost
 0:08  ├───────────────────────────────────────────────┤
       │  Estimation                      4 minutes    │
 0:12  ├───────────────────────────────────────────────┤
       │  API surface                     3 minutes    │
 0:15  ├───────────────────────────────────────────────┤
       │  Data model                      5 minutes    │
 0:20  ├───────────────────────────────────────────────┤
       │  High-level design               8 minutes    │  ← the boxes and arrows
 0:28  ├───────────────────────────────────────────────┤
       │  Deep dive (interviewer picks)  12 minutes    │  ← where rounds are won
 0:40  ├───────────────────────────────────────────────┤
       │  Bottlenecks + wrap-up           5 minutes    │
 0:45  └───────────────────────────────────────────────┘
```

Two observations about this budget.

**The first eight minutes are disproportionately expensive.** Every later decision inherits the requirements you wrote down. If you never asked whether links expire, the deep dive on storage growth has no anchor, and you will be inventing constraints at minute 30 to justify a decision you made at minute 20.

**The deep dive is the largest single block, and it is not yours to choose.** The interviewer picks it, usually from the weakest-looking part of your high-level design. This is deliberate. Design your high-level so that you would be happy to be asked about any box on it.

### Time discipline in practice

You will not have a clock in your eyeline. Use structural markers instead:

- If you are still asking questions when you have no numbers on the board, you are behind.
- If you have not drawn the first box by the halfway point, you are badly behind — compress and move.
- If you finish the high-level design with 20 minutes left, you went too fast and skipped something. Go back and add the parts you skipped rather than waiting for the interviewer to find them.

---

## Section 3: The Framework — Seven Steps

The framework is not a script to recite. It is a stack you push and pop so you never lose your place when the interviewer interrupts.

```
1. Requirements    →  functional (what it does)
                      non-functional (how well it must do it)
                      out of scope (stated explicitly)
        │
2. Estimation      →  DAU → QPS → storage → bandwidth
        │             one number that shapes the design
3. API             →  the 3–5 endpoints that matter
        │             request/response shape, not full OpenAPI
4. Data model      →  entities, keys, access patterns
        │             the access pattern picks the store
5. High-level      →  client → edge → service → store
        │             every box justified by a requirement
6. Deep dive       →  one or two components, three levels down
        │
7. Bottlenecks     →  what breaks at 10x, and what you would do
```

**Steps 1 and 2 are non-negotiable.** Skipping them is the single most common cause of a "no hire" on an otherwise competent answer.

**Steps 3 and 4 can be compressed** when the prompt is not data-heavy — a rate limiter design does not need a five-minute schema discussion.

**Step 6 is where the decision is made.** Steps 1–5 get you to a passing baseline. The deep dive is where a strong candidate separates.

### Announcing the framework

Say it out loud in the first 30 seconds, once:

> "Let me start with requirements and scope, do some quick estimation, sketch the API and data model, then the high-level design, and we can go deep wherever you want. Does that work?"

This costs you 15 seconds and buys three things: the interviewer knows where you are going, they can redirect you early if the round has a different focus, and you have just demonstrated structured thinking before saying anything technical.

---

## Section 4: Functional vs Non-Functional Requirements

This distinction is the most load-bearing idea in the episode.

**Functional requirements** are what the system does. They are features. They determine your API and your data model.

**Non-functional requirements** are how well it must do it. They are properties. They determine your architecture.

Take "design a URL shortener":

| Functional | Non-functional |
|---|---|
| Create a short link from a long URL | 100M links created per day |
| Redirect a short link to the original | 100:1 read-to-write ratio |
| Optional custom alias | Redirect latency p99 under 100 ms |
| Optional expiry | 99.99% availability for redirects |
| Click analytics | Links are immutable once created |

Now notice which column changes the design.

The functional list gives you two endpoints and a table with two columns. Every URL shortener on earth has that. It is the non-functional column that tells you this is a read-heavy system that wants a cache in front of a key-value store, that 100M writes a day means roughly 1.2K writes per second and 120K reads per second, and that "immutable once created" means you never need cache invalidation on the hot path.

**Candidates over-collect functional requirements and under-collect non-functional ones.** They will spend three minutes on whether users can edit a link and zero minutes on how many links exist. Invert that ratio.

### The non-functional checklist

Ask about these five, every time. Each one has changed a real design:

| Property | The question | What it changes |
|---|---|---|
| **Scale** | How many users, how many requests, how much data? | Whether you shard at all |
| **Read/write ratio** | Which direction is this system loaded in? | Where the cache goes; replica strategy |
| **Latency** | What is acceptable at p99? | Sync vs async boundaries; edge caching |
| **Consistency** | Is a stale read acceptable? For how long? | Replication mode; quorum settings |
| **Availability** | What is the cost of downtime? Does it differ per operation? | Failover, degradation modes, multi-region |

That last one is subtle and worth a sentence in the interview: availability requirements are usually **per-operation**, not per-system. A URL shortener that cannot create new links for ten minutes is a nuisance. One that cannot redirect for ten minutes is an outage on every page that ever embedded a link. Say that out loud and you have demonstrated more judgment than three paragraphs of architecture.

---

## Section 5: Scoping Out Loud

"Design Twitter" is not a 45-minute problem. It is a 500-engineer problem. The interviewer knows this. The prompt is deliberately oversized, and part of what is being tested is whether you can cut it down without being told to.

The move is to propose the cut yourself, then confirm:

> "Twitter has posting, the timeline, follows, search, trends, DMs, notifications, and ads. In 45 minutes I'd like to focus on posting and the home timeline, since that's where the interesting scale problem is, and treat search and ads as out of scope. Does that match what you want to see?"

Three things happened in that sentence. You demonstrated you know the full surface. You picked the hard part rather than the easy part. And you handed the interviewer a cheap way to steer you.

### Out of scope is a deliverable, not an omission

Write "OUT OF SCOPE" on the board with three or four items under it. This is not a formality:

- It stops you from wandering into ads at minute 30
- It stops the interviewer from wondering whether you forgot about search
- It gives you a legitimate answer when time runs short: "we scoped that out at the start"

An unbounded scope is one of the four failure modes below, and this one line prevents it.

### Questions worth asking, and questions that waste time

| Worth asking | Waste of time |
|---|---|
| "What's the read/write ratio?" | "What programming language should I use?" |
| "Do links ever expire?" | "Should I use microservices or a monolith?" (decide it yourself, justify it) |
| "Is this a global product or single-region?" | "What cloud provider?" (only matters if it does — say why) |
| "Roughly how many daily active users?" | "How much time do I have?" (asked once is fine; asked to fill silence is not) |
| "Do we need to support editing, or is this append-only?" | Anything you can reasonably assume and state |

The rule: **ask when the answer would change your design; assume and state when it would not.** "I'll assume mobile and web clients, both over HTTPS, and that we own the client" is a perfectly good use of five seconds and requires no reply.

---

## Section 6: The Four Failure Modes

These are the four ways strong engineers fail this round. All four are behavioral, not technical.

### Failure mode 1: Jumping to a solution

The prompt lands and you start drawing. Load balancer, three app servers, a database, a Redis box. Two minutes in you have a diagram that is technically fine and entirely unjustified, because you have not established a single requirement it satisfies.

The interviewer's read: this person pattern-matches instead of reasoning. In a real design review they will bring the same diagram regardless of the problem.

The fix is mechanical. Your hand does not touch the board for the first five minutes.

### Failure mode 2: Designing silently

You think for ninety seconds, then present a conclusion. From the outside this is indistinguishable from not knowing what to do. The interviewer cannot score thinking they cannot see, and — more painfully — cannot rescue you when you are heading somewhere bad.

Narrate the decision, not just the result:

> "I could shard by user ID or by timestamp. Timestamp gives me sequential writes but every new write goes to the same shard, so I'd get a hot partition. User ID spreads the writes but makes the global timeline query a scatter-gather. Given writes are the constraint here, I'll shard by user ID and pay for the read fan-out."

That is 25 seconds. It contains a rejected alternative, the reason for rejection, and an acknowledged cost. That single paragraph is worth more than the next ten minutes of boxes.

### Failure mode 3: Unbounded scope

You accept "design Twitter" at face value and try to cover everything. At minute 40 you have eleven boxes, none of them deep, and no time for a deep dive. The interviewer has no evidence you can go three levels down on anything.

Breadth without depth reads as shallowness. Two components designed properly beats eleven named.

### Failure mode 4: Unjustified magic

"We'll put Kafka here." Why? "For scalability." That answer is the interview equivalent of a stack trace with no line numbers.

Every component you add must survive one question: **what specific requirement does this satisfy, and what does it cost me?** If the answer is not immediate, do not draw the box.

| Component | Bad justification | Good justification |
|---|---|---|
| Cache | "For performance" | "100:1 read ratio and the hot 20% of links serve 80% of traffic — a 30 GB cache absorbs most reads" |
| Queue | "For scalability" | "Thumbnail generation takes 2 s; the upload response must return in 200 ms, so it goes off the request path" |
| NoSQL store | "SQL doesn't scale" | "Access is always by a single key, there are no joins, and 40 TB across 20 shards is easier to operate in a store built for it" |
| CDN | "For static assets" | "Images are immutable and read globally; serving them from origin means 300 ms cross-region latency for half our users" |

---

## Section 7: The One-Page Worksheet

The worksheet is in `demos/ep01_framework_worksheet/worksheet.md`. It is deliberately one page and deliberately mostly blank — it is a memory aid, not a form.

```
┌─ REQUIREMENTS ─────────────────────────────────────────────┐
│ Functional:                    Non-functional:             │
│  1.                             Scale (DAU/QPS):           │
│  2.                             Read:write ratio:          │
│  3.                             Latency p99:               │
│ Out of scope:                   Consistency:               │
│                                 Availability:              │
├─ ESTIMATION ───────────────────────────────────────────────┤
│ Write QPS:        Read QPS:        Peak x:                 │
│ Storage/day:      Storage/year:    Bandwidth:              │
│ The one number that shapes the design:                     │
├─ API ──────────────────────────────────────────────────────┤
│ POST                                                       │
│ GET                                                        │
├─ DATA MODEL ───────────────────────────────────────────────┤
│ Entities + keys:              Access patterns:             │
│ Store choice + why:                                        │
├─ HIGH-LEVEL ───────────────────────────────────────────────┤
│ (diagram)                                                  │
├─ DEEP DIVE ────────────────────────────────────────────────┤
│ Candidate topics I'm ready for:                            │
├─ BOTTLENECKS ──────────────────────────────────────────────┤
│ What breaks at 10x:                                        │
└────────────────────────────────────────────────────────────┘
```

Practice redrawing the section headers from memory until it takes under thirty seconds. In a real interview, drawing this skeleton on the whiteboard first — before answering anything — is a legitimate and effective opening. It signals structure, and it gives you somewhere to put every answer the interviewer gives you.

The line that does the most work is **"the one number that shapes the design."** Every good design has one. For a URL shortener it is the read QPS. For a video platform it is storage growth per day. For a chat system it is concurrent connections. Naming it forces you to decide what the problem actually is.

---

## Section 8: Annotated Transcript — The First 8 Minutes

The full transcript is in `demos/ep01_framework_worksheet/transcript_first_8_minutes.md`, with commentary on every turn. This is the condensed version. The prompt is "design a URL shortener."

**Candidate (0:00):**
> "Before I design anything, I want to pin down requirements and scope, then do some estimation, then API and data model, then the high-level design, and we can go deep wherever you'd like. Sound good?"

*Fifteen seconds. Structure established, permission requested.*

**Candidate (0:20):**
> "Functionally I'm assuming: create a short link from a long URL, and redirect from short to long. Are custom aliases and expiry in scope?"

**Interviewer:** "Custom aliases yes, expiry no."

**Candidate (0:45):**
> "Good. And analytics — click counts? I'd like to scope that out unless you want it, since it's a separate pipeline."

**Interviewer:** "Scope it out."

*Candidate proposed the cut rather than waiting to be cut. Two exchanges, scope is now bounded.*

**Candidate (1:10):**
> "On the non-functional side — roughly how many links get created per day?"

**Interviewer:** "Say 100 million."

**Candidate (1:20):**
> "And the read side? I'd guess redirects heavily outnumber creates — is 100:1 a reasonable assumption, or do you have a number?"

**Interviewer:** "100:1 is fine."

*Note the form of that question. The candidate proposed a number and asked for confirmation, rather than asking an open question. It is faster, and it demonstrates a prior.*

**Candidate (1:50):**
> "Latency: redirects sit in the critical path of someone loading a page, so I'll target p99 under 100 milliseconds. Creates can be slower, say 500 milliseconds, since a human is waiting on a form submit. Reasonable?"

**Interviewer:** "Yes."

**Candidate (2:15):**
> "One thing I want to call out: availability requirements differ per operation here. If creates are down for ten minutes, users are annoyed. If redirects are down for ten minutes, every link anyone has ever shared is broken — that's an incident. So I'll design redirects for four nines and accept less on the write path."

*This is the moment the round turned. Nothing has been drawn yet.*

**Candidate (2:50):**
> "Last one on consistency. After I create a link, does it need to be readable immediately, or is a second or two of propagation acceptable?"

**Interviewer:** "What would you do with each?"

**Candidate (3:00):**
> "If it must be immediate, reads go to the leader or I need read-your-writes routing. If a couple of seconds is fine, I can serve redirects entirely from read replicas and caches, which is much cheaper at 100:1. I'd argue for eventual — the person creating the link isn't usually the person clicking it. I'll design for eventual and note it as an assumption."

*The interviewer asked a trade-off question instead of answering. The candidate answered both branches, picked one, and justified the pick from the read/write ratio established two minutes earlier. This is what "structured" looks like in practice.*

**Candidate (3:40):** *writes on the board*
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

**Candidate (4:20):** moves to estimation. 100M creates/day is roughly 1,200 writes per second average; at 100:1 that is 120,000 reads per second average, and peak is 2–3x that. That read number is the one that shapes the design — it is the reason there is a cache and read replicas in everything that follows.

*Four minutes in: scope bounded, five non-functional requirements captured, one design-shaping number identified, and not a single box drawn. This is on schedule.*

The remaining four minutes go to finishing estimation — storage per year, cache sizing — which is exactly where Episode 2 picks up.

---

## Key Takeaways

- The interview scores **how you decide**, not what you decide. There is no right answer, only a defended one.
- Budget the 45 minutes: **8 minutes on requirements, 12 on the deep dive.** The first block is where rounds are lost and the second is where they are won.
- **Non-functional requirements change the architecture; functional requirements change the API.** Collect more of the former than you think you need.
- Ask about **scale, read/write ratio, latency, consistency, and availability** every single time.
- **Propose the scope cut yourself.** "Out of scope" written on the board is a deliverable.
- The four failure modes — jumping to a solution, designing silently, unbounded scope, unjustified magic — are all behavioral and all preventable.
- Every box on your diagram must answer: **which requirement does this satisfy, and what does it cost?**
- Name **the one number that shapes the design.** If you cannot, you have not understood the problem yet.

---

## Interview Questions

**1. "Walk me through how you'd approach a system design problem you've never seen before."**

*Model answer:* Requirements and scope first — functional, non-functional, and an explicit out-of-scope list. Then estimation, to find the one number that constrains the design. Then API, data model, high-level design, and a deep dive on whichever component the interviewer finds most interesting. I close with what breaks at 10x. The order matters because every later step depends on the constraints established in the first two.

*What they're probing:* Whether you have a repeatable process or improvise. Improvisation works on familiar prompts and collapses on unfamiliar ones — which is exactly why they picked an unfamiliar one.

**2. "What's the difference between functional and non-functional requirements? Give an example where the non-functional one dominated."**

*Model answer:* Functional requirements are features; non-functional are properties like scale, latency, consistency, and availability. Functional requirements shape the API and schema; non-functional requirements shape the architecture. Example: "store and retrieve images" is the same functional requirement at 1,000 users and at 100 million. At 1,000 users it is a folder on a disk. At 100 million with a global audience it is object storage plus a CDN plus a metadata store plus an async thumbnail pipeline. The feature never changed.

*What they're probing:* Whether you understand that scale is a design input rather than an afterthought. Candidates who cannot articulate this tend to design one architecture for every problem.

**3. "How do you decide what to leave out of a design?"**

*Model answer:* I scope to the part with the interesting constraint, state the rest as out of scope, and confirm with the interviewer. For "design Twitter" I'd take posting and the home timeline because the fan-out problem is the real difficulty, and scope out search, ads, and DMs. If time remains I'll come back. The important part is that the exclusion is stated and agreed, not silent.

*What they're probing:* Prioritization, and whether you can operate under a time budget. In real work this is the ability to ship a v1 instead of designing forever.

**4. "You've proposed a design. I tell you the traffic is 100x what you assumed. What changes?"**

*Model answer:* First I check which of my numbers moves: 100x on reads is a caching and replication problem; 100x on writes is a partitioning problem, and they have completely different answers. Then I look at what breaks first — usually a single-node database or a synchronous call in the request path. I would shard the write path, add a cache layer and read replicas, and move anything not needed for the response behind a queue. What I would not do is uniformly scale every component; only some of them are the constraint.

*What they're probing:* Whether your design has a load model behind it or is a memorized diagram. The tell is whether you ask "100x on which axis?"

**5. "How do you handle it when you don't know something in the middle of an interview?"**

*Model answer:* Say so, state the assumption I'm making, and continue. "I don't know Kafka's exact retention defaults; I'm assuming configurable retention on the order of days, and my design only requires that consumers can replay from a few hours back." That keeps the design moving and is honest. Bluffing costs far more, because the follow-up question always comes.

*What they're probing:* Calibration and honesty. Senior engineers routinely work at the edge of what they know; the interviewer wants evidence you do it safely. A confident wrong answer is worse than an acknowledged gap.

**6. "What questions would you ask before designing a payment system?"**

*Model answer:* Transaction volume and peak, because that sets the write path. Consistency requirements, which for money are strong and non-negotiable — double-charging is unacceptable, so idempotency is a hard requirement rather than an optimization. Whether we hold funds or delegate to a processor, since that changes almost everything. Regulatory and audit requirements, which force an immutable log. Latency expectations at checkout. And the failure semantics: what happens when the processor times out and we don't know whether the charge succeeded.

*What they're probing:* Whether your requirement-gathering adapts to the domain. Reciting the generic five-question checklist for a payment system, without mentioning idempotency or auditability, reads as a memorized script.

**7. "How much of the 45 minutes should you spend before drawing anything?"**

*Model answer:* Roughly the first eight — requirements and estimation. It feels slow and it is the highest-leverage part of the round, because everything drawn afterwards inherits it. The exception is drawing the framework skeleton itself at minute zero, which is structure rather than design.

*What they're probing:* Time discipline, and whether you have practiced under a clock. It also flushes out candidates who believe the diagram is the deliverable.

---

## Further Reading

- Alex Xu, *System Design Interview* Vol. 1 — the four-step framework this episode's seven steps expand on
- Martin Kleppmann, *Designing Data-Intensive Applications*, Chapter 1 — reliability, scalability, and maintainability as the non-functional vocabulary
- `demos/ep01_framework_worksheet/worksheet.md` — the blank worksheet; print it, fill it in for three prompts this week
- `demos/ep01_framework_worksheet/transcript_first_8_minutes.md` — the full annotated transcript, including the turns cut from Section 8
- Episode 2: Back-of-the-Envelope Estimation — powers of two, the latency numbers worth memorizing, converting DAU to QPS, storage and bandwidth per year, cache sizing, and `estimate.py` run against three scenarios
