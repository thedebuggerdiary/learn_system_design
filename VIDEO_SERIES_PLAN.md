# System Design for Interviews
**Channel:** The Debugger Diary

## Series Goal

This series teaches system design as an engineering skill that happens to be tested in interviews. You already ship code in at least one language; what you probably have not done is defend a storage choice out loud, size a cache from a DAU number, or explain what your service does when a downstream dependency stops answering. That is what the loop tests, and that is what this series builds.

You will start with the shape of the 45-minute conversation and the framework that keeps it on rails, then learn to estimate scale in your head, choose storage on real criteria instead of slogans, cache without inviting a stampede, move work off the request path with queues, and design systems that survive partial failure. The last episode spends 30 minutes walking three complete designs — URL shortener, news feed, chat — end to end in the same framework, deep-dive questions included.

Every episode ships a concrete artifact: a runnable Python demo, a filled-in estimation worksheet, or a worked whiteboard transcript. No episode ends at "and then we cache it."

Each episode is standalone — watch in order for the full picture, or jump to the topic you need.

---

## Episode Plan

| # | Title | Key Topics | Demo | Duration Est. |
|---|-------|-----------|------|--------------|
| 1 | What the Interview Actually Tests | The 45-minute structure, the seven-step framework, functional vs non-functional requirements, scoping out loud, failure modes (jumping to a solution, silent designing, unbounded scope) | Reusable one-page worksheet + annotated transcript of the first 8 minutes of a real answer | 15–18 min |
| 2 | Back-of-the-Envelope Estimation | Powers of two, latency numbers, QPS from DAU, peak multipliers, read/write ratio, storage per year, bandwidth, server count, cache sizing | `estimate.py` run against three scenarios, plus a filled worksheet for a photo-sharing service | 18–20 min |
| 3 | Storage: SQL, NoSQL, Sharding & Replication | Real SQL vs NoSQL criteria, indexes and their cost, normalization vs denormalization, leader-follower / multi-leader / quorum replication, partitioning strategies, hot keys, resharding, cross-shard joins | `hash_ring.py` — key movement when a node joins or leaves, with and without virtual nodes | 20–24 min |
| 4 | Caching & CDNs | Cache-aside vs read-through vs write-through vs write-back, eviction policies, TTL design, invalidation, thundering herd and three mitigations, hot keys, CDNs and edge caching, what not to cache | `lru_ttl.py` + `stampede.py` — the origin-load spike, then the same run with request coalescing | 18–22 min |
| 5 | Async, Queues & Event-Driven Design | Sync vs async boundaries, queue vs log, at-most/at-least/exactly-once, idempotency, consumer groups and partitions, ordering, DLQs, backpressure, the outbox pattern | `job_queue.py` — at-least-once delivery, exponential-backoff retries, idempotency keys, and a DLQ | 20–24 min |
| 6 | Consistency, Availability & Designing for Failure | CAP stated correctly, PACELC, strong vs eventual vs causal, leader election and Raft's intuition, heartbeats, timeouts and retries, circuit breakers, bulkheads, rate limiting, graceful degradation, p99 | `rate_limiters.py` (token bucket vs sliding window) + `circuit_breaker.py` (closed→open→half-open under induced failure) | 20–24 min |
| 7 | Three Full Walkthroughs: URL Shortener, News Feed, Chat | Three complete designs in the episode 1 framework — requirements, estimation, API, schema, diagram, deep dives. ID generation, read-heavy caching, fan-out on write vs read, the celebrity problem, WebSockets, presence, delivery receipts, ordering | `url_shortener.py` (ID schemes compared) + `feed_fanout.py` (fan-out cost model with a celebrity in the graph) | 28–32 min |

**Total series:** ~139–164 minutes across 7 episodes

---

## Prerequisites

### Knowledge
- You ship code in at least one language — Python, Java, Go, Kotlin, JavaScript, C++, anything
- You have called an HTTP API and read from a database at least once
- No distributed-systems background assumed. Consensus, quorums, and partitioning are taught from zero
- For Episodes 2–7: comfort reading short Python scripts. You do not need to write Python

### Tools to Install

**Python 3.10+**
- Linux: `sudo apt install python3` / `sudo dnf install python3`
- macOS: `brew install python@3.12` (or use the system Python 3)
- Windows: install from python.org, or `winget install Python.Python.3.12`
- Verify: `python3 --version` (`python --version` on Windows)

Every demo in this series is **standard library only**. No `pip install`, no virtualenv, no services to run. If `python3 demo.py` works, the demo works.

**A text editor with Markdown preview**
- VS Code, or anything that renders tables — the worksheets in `demos/ep01_framework_worksheet/` and `demos/ep02_estimation/` are Markdown you fill in

**Marp** (for slides)
- VS Code extension: "Marp for VS Code" (`marp-team.marp-vscode`)
- Or CLI: `npm install -g @marp-team/marp-cli`

---

## Repository Structure

```
learn_system_design/
├── VIDEO_SERIES_PLAN.md                      ← You are here
├── README.md
├── episodes/
│   ├── ep01_what_the_interview_actually_tests/
│   │   ├── slides.md                         ← Marp presentation
│   │   └── notes.md                          ← Full reference + interview questions
│   ├── ep02_back_of_the_envelope_estimation/
│   ├── ep03_storage_sql_nosql_sharding_replication/
│   ├── ep04_caching_and_cdns/
│   ├── ep05_async_queues_and_event_driven_design/
│   ├── ep06_consistency_availability_and_failure/
│   └── ep07_three_full_walkthroughs/
└── demos/
    ├── ep01_framework_worksheet/
    │   ├── README.md                         ← How to use the artifact
    │   ├── worksheet.md                      ← Blank one-page framework
    │   └── transcript_first_8_minutes.md     ← Annotated real answer
    ├── ep02_estimation/
    │   ├── README.md
    │   ├── estimate.py                       ← Scale calculator, three scenarios
    │   └── photo_service_worksheet.md        ← Filled-in worked example
    ├── ep03_consistent_hashing/
    │   ├── README.md
    │   └── hash_ring.py                      ← Ring with and without virtual nodes
    ├── ep04_cache_stampede/
    │   ├── README.md
    │   ├── lru_ttl.py                        ← LRU + TTL cache
    │   └── stampede.py                       ← Herd, then request coalescing
    ├── ep05_job_queue/
    │   ├── README.md
    │   └── job_queue.py                      ← At-least-once, backoff, DLQ
    ├── ep06_resilience/
    │   ├── README.md
    │   ├── rate_limiters.py                  ← Token bucket vs sliding window
    │   └── circuit_breaker.py                ← closed → open → half-open
    └── ep07_walkthroughs/
        ├── README.md
        ├── url_shortener.py                  ← ID generation schemes compared
        └── feed_fanout.py                    ← Fan-out on write vs read cost model
```

---

## How to Use This Repo

- **Slides** (`slides.md`): Open in VS Code with the Marp extension for a live preview. Export to PDF or HTML for recording. All architecture diagrams are monospace ASCII so they survive the export intact.
- **Notes** (`notes.md`): Full script and reference. Contains every diagram, every table, all demo source, and the episode's **Interview Questions** section with model answers. Read this before recording.
- **Demos** (`demos/`): Standard-library Python 3 and Markdown worksheets. Every demo folder has a `README.md` with the exact run command — usually `python3 <script>.py`. Nothing to install.
