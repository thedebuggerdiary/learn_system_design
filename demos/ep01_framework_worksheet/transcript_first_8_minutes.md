# Annotated Transcript — The First 8 Minutes

**Prompt:** "Design a URL shortener."
**Format:** 45-minute remote interview, shared whiteboard.

This is the opening of a strong answer, turn by turn. The candidate's words are the demonstration; the *commentary* lines are the lesson. Read it once straight through, then read only the commentary.

Timestamps are elapsed minutes from the moment the prompt landed.

---

### 0:00 — The prompt

**Interviewer:** "Let's design a URL shortener. Something like bit.ly."

**Candidate:** "Great. Before I design anything, I want to pin down requirements and scope, then do some quick estimation, then sketch the API and data model, then the high-level design — and we can go deep wherever you'd like. Sound good?"

**Interviewer:** "Sounds good."

> **Commentary.** Fifteen seconds. Three things purchased: the interviewer knows the route, they can redirect early if this round has a different focus, and structured thinking has been demonstrated before a single technical claim. Say this once, at minute zero. Saying it again later reads as stalling.

---

### 0:20 — Functional requirements

**Candidate:** "Functionally, I'm assuming the core is: create a short link from a long URL, and redirect a short link to the original. Are custom aliases in scope — where the user picks the short code? And do links expire?"

**Interviewer:** "Custom aliases yes. Expiry, no — assume links live forever."

> **Commentary.** Two questions, bundled. He stated the obvious core as an assumption rather than asking about it, which saves 30 seconds and shows he can tell the trivial parts from the interesting ones. "Links live forever" is a much bigger answer than it sounds — it means storage grows monotonically, and it means the deletion path, TTL sweeps, and expiry indexes all disappear from the design.

---

### 0:45 — Proposing a cut

**Candidate:** "What about analytics — click counts, referrers, geography? I'd like to scope that out unless you specifically want it, since it's really a separate ingestion pipeline and it would eat most of our time."

**Interviewer:** "Scope it out."

> **Commentary.** He proposed the cut rather than waiting to be cut. Note that he justified it on *time and separability*, not on difficulty. Never scope something out because it is hard — scope it out because it is a different problem.

---

### 1:00 — Closing the functional list

**Candidate:** "Last functional question: do we need user accounts — links belonging to a user, a dashboard, deletion? Or is this anonymous?"

**Interviewer:** "Anonymous is fine for today."

**Candidate:** "Good, that removes auth from the critical path entirely."

> **Commentary.** The follow-on clause is doing real work. He did not just accept the answer, he named its architectural consequence out loud. That habit — answer, then consequence — is most of what separates a narrated design from a silent one.

---

### 1:10 — Scale

**Candidate:** "Moving to non-functional. Roughly how many links get created per day?"

**Interviewer:** "Say 100 million."

> **Commentary.** He asked the scale question first, before latency or consistency, because scale is the number every other number derives from. Order matters here.

---

### 1:20 — Proposing a ratio

**Candidate:** "And on the read side — redirects heavily outnumber creates in any shortener. Is 100:1 a reasonable working assumption, or do you have a number in mind?"

**Interviewer:** "100:1 is fine."

> **Commentary.** Study the *form* of this question. He proposed a number and asked for confirmation rather than asking "what's the read/write ratio?" It is faster, it demonstrates a prior, and if the interviewer disagrees you learn something more specific than you would have from an open question. Do this wherever you have a defensible guess.

---

### 1:50 — Latency, stated per operation

**Candidate:** "Latency. A redirect sits in the critical path of a human loading a page, so I'll target p99 under 100 milliseconds end to end. Creates can be much slower — say 500 milliseconds — because a human is watching a form submit and nothing downstream depends on it. Reasonable?"

**Interviewer:** "Yes."

> **Commentary.** One latency number for the whole system is a weak answer. Per-operation numbers, each justified by who is waiting and what they are waiting for, is a strong one. The justification is what is being scored, not the number.

---

### 2:15 — Availability, and the moment the round turns

**Candidate:** "One thing I want to call out explicitly. Availability requirements differ per operation here, and the difference is large. If the create path is down for ten minutes, users are annoyed and retry later. If the redirect path is down for ten minutes, every link anyone has ever shared is broken — that's an incident on other people's websites. So I'll design redirects for four nines and deliberately accept less on the write path."

**Interviewer:** "That's a good observation."

> **Commentary.** Nothing has been drawn yet. This is the highest-value sentence in the first eight minutes, and it is pure requirements reasoning — no technology named. It also pre-justifies half the design that follows: the reason redirects will be served from cache and read replicas, and the reason the write path can tolerate a synchronous database, is right here.

---

### 2:50 — Consistency, and a returned question

**Candidate:** "Last one on the non-functional side: after I create a link, does it need to be readable immediately, or is a second or two of propagation acceptable?"

**Interviewer:** "What would you do with each?"

> **Commentary.** The interviewer declined to answer and returned the question. This is a deliberate probe, and it is very common. The wrong response is to pick one and move on. The right response is to price both.

---

### 3:00 — Pricing both branches

**Candidate:** "If it has to be immediate, reads either go to the leader, or I need read-your-writes routing — sticky sessions or a short-lived token that pins that user's reads to the leader for a few seconds. That costs me leader capacity on a path that's 100x my write volume, which is exactly where I don't want to spend it.

If a couple of seconds is acceptable, redirects can be served entirely from read replicas and caches, which is dramatically cheaper at 100:1.

I'd argue for eventual here, because the person creating a link usually isn't the person clicking it — there's a human sharing step in between that takes seconds at minimum. I'll design for eventual consistency and write it down as an assumption so we can revisit it."

**Interviewer:** "Agreed, go with eventual."

> **Commentary.** Both branches priced, one chosen, and the choice justified by a *domain* argument — the human sharing step — rather than a technical preference. He also flagged it as a revisitable assumption, which is how you keep a decision from becoming load-bearing without the interviewer noticing.

---

### 3:40 — The board

The candidate writes:

```
FUNCTIONAL              NON-FUNCTIONAL
- shorten(longUrl)      - 100M creates/day
- redirect(short)       - 100:1 read:write
- custom alias          - redirect p99 < 100ms
                        - redirect availability 99.99%
OUT OF SCOPE            - creates: p99 < 500ms, lower availability OK
- analytics             - eventual consistency OK (assumed)
- expiry                - links immutable, no expiry
- user accounts         - anonymous, no auth on hot path
```

> **Commentary.** Written, not remembered. This block stays on the board for the whole session and every later decision points back at a line in it. Note that the two columns are unbalanced — eight non-functional lines to three functional ones. That ratio is correct and it is the opposite of what most candidates produce.

---

### 4:20 — Estimation begins

**Candidate:** "Let me turn those into numbers.

100 million creates per day. There are 86,400 seconds in a day — I'll round to 100,000 to keep the arithmetic clean, which makes me conservative by about 15%. So creates are 100 million over 100 thousand, which is **1,000 writes per second** average — call it 1.2K if I use the real 86,400.

At 100:1, reads are **120,000 per second** average.

Traffic isn't flat, so peak is 2–3x average. I'll use 3x for headroom: **peak reads around 360,000 per second**, peak writes around 3,600 per second."

**Interviewer:** "How would you handle 360K reads per second?"

**Candidate:** "That's the number that shapes this entire design, so let me finish sizing and then answer that directly — I want to know how much of it a cache can absorb before I decide how many replicas I need."

> **Commentary.** Two things. First, he narrated the rounding *and its direction* — "conservative by about 15%" — which is what separates estimation from arithmetic. Second, he deferred the interviewer's question by 60 seconds with a stated reason. That is allowed, and it is much better than abandoning the estimation half-finished. Do not defer twice.

---

### 5:10 — Storage

**Candidate:** "Storage. A row is: short code, 7 bytes; long URL, call it 200 bytes average with a 2 KB cap; created-at timestamp, 8 bytes; plus row overhead and index entries. I'll use **500 bytes per link** as a padded working number.

100 million links per day at 500 bytes is **50 GB per day**. That's roughly **18 TB per year**, and with 3x replication, **54 TB per year of raw capacity**.

Links never expire, so that number is cumulative — five years in, we're at 90 TB of logical data. That's the argument for a horizontally partitioned store rather than a single instance, and it's a decision I can defend from this line alone."

> **Commentary.** He padded 216 bytes of real fields up to 500 and said why. He converted per-day into per-year into with-replication. And he immediately connected the storage number to a *design consequence*. Numbers you do not use are numbers you did not need.

---

### 6:00 — Cache sizing

**Candidate:** "Cache. Link access follows a power law — a small set of recently created and heavily shared links takes most of the traffic. I'll use the 80/20 rule: 20% of the keys serve 80% of the reads.

Daily reads are 120,000 per second times 86,400, roughly **10 billion reads per day**. Those don't hit 10 billion distinct links; realistically we're caching the hot working set. If I cache the last day's created links plus the historically hot ones, call it 200 million entries at 500 bytes — that's **100 GB**, which fits in a small Redis cluster.

At an 80% hit rate that takes the origin from 120,000 reads per second down to 24,000, which read replicas can serve comfortably."

**Interviewer:** "What's your hit rate assumption based on?"

**Candidate:** "It's an assumption, not a measurement. In production I'd instrument it and resize. If the hit rate turned out to be 50%, origin load triples to 60K per second and I'd need either a bigger cache or more replicas — I'd measure before buying either."

> **Commentary.** He was challenged on an assumption and did not defend it. He labelled it, named what he would do to validate it, and stated the design consequence if it were wrong. That is the correct response to "what's that based on?" every single time.

---

### 7:00 — Bandwidth, briefly

**Candidate:** "Bandwidth is not a constraint here and I'll say so rather than compute it precisely. Redirects are 301 or 302 responses of a few hundred bytes — 120,000 per second times, say, 500 bytes is around 60 MB per second, roughly half a gigabit. That's unremarkable. If this were a video or image service, bandwidth would be the number that shapes the design instead of read QPS."

> **Commentary.** Knowing which numbers *not* to belabour is part of the skill. He computed it in one line, declared it non-binding, and named the class of system where the answer would be different. Total cost: 20 seconds.

---

### 7:40 — Naming the constraint

**Candidate:** "So the one number that shapes this design is **360,000 peak reads per second against an immutable dataset**. Immutable is the important half — because links never change, I can cache aggressively with long TTLs and I never need invalidation on the hot path. That makes this a much friendlier problem than it looks.

Let me move to the API."

> **Commentary.** Eight minutes. Scope bounded and written down, eight non-functional requirements captured, four derived numbers on the board, one constraint named, and a design property — immutability — identified that will justify decisions for the rest of the session.

Zero boxes drawn. Exactly on schedule.

---

## What to take from this

| Moment | Transferable move |
|---|---|
| 0:00 | Announce the framework once, ask permission |
| 0:20 | State the trivial requirements, ask about the interesting ones |
| 0:45 | Propose the scope cut yourself, justify it on separability |
| 1:00 | Answer, then say the architectural consequence out loud |
| 1:20 | Propose a number and ask for confirmation |
| 2:15 | Give availability and latency **per operation** |
| 3:00 | When asked "what would you do with each?", price both branches |
| 4:20 | Narrate the rounding and its direction |
| 6:00 | When challenged on an assumption, label it and name the validation |
| 7:00 | Say which numbers do not matter, and why |
