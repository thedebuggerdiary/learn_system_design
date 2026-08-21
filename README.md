# System Design for Interviews

A YouTube video series by **The Debugger Diary** that teaches system design from the ground up, targeting working engineers who ship code but have never had to defend an architecture out loud.

You will learn the structure of a system design interview and the framework that keeps you on rails, back-of-the-envelope estimation, storage selection and sharding, caching and CDNs, queues and event-driven design, consistency and failure handling — landing on three complete designs walked end to end: a URL shortener, a news feed, and a chat system.

---

## Who This Is For

- Engineers with 2+ years of experience who write features confidently but freeze at "design Twitter"
- Backend developers who use Postgres, Redis, and Kafka daily and want to explain *why* rather than *that*
- Mobile and frontend engineers whose loops now include a system design round
- Anyone who has read a CAP theorem blog post and still could not say what it forbids

No distributed-systems background needed. If you have called an API and queried a database, Episode 1 is the right starting point.

---

## Episodes

| # | Folder | Title |
|---|--------|-------|
| 1 | [ep01_what_the_interview_actually_tests](episodes/ep01_what_the_interview_actually_tests/) | What the Interview Actually Tests |
| 2 | [ep02_back_of_the_envelope_estimation](episodes/ep02_back_of_the_envelope_estimation/) | Back-of-the-Envelope Estimation |
| 3 | [ep03_storage_sql_nosql_sharding_replication](episodes/ep03_storage_sql_nosql_sharding_replication/) | Storage: SQL, NoSQL, Sharding & Replication |
| 4 | [ep04_caching_and_cdns](episodes/ep04_caching_and_cdns/) | Caching & CDNs |
| 5 | [ep05_async_queues_and_event_driven_design](episodes/ep05_async_queues_and_event_driven_design/) | Async, Queues & Event-Driven Design |
| 6 | [ep06_consistency_availability_and_failure](episodes/ep06_consistency_availability_and_failure/) | Consistency, Availability & Designing for Failure |
| 7 | [ep07_three_full_walkthroughs](episodes/ep07_three_full_walkthroughs/) | Three Full Walkthroughs: URL Shortener, News Feed, Chat |

---

## How to Use This Repo

Each episode folder contains two files:

- **`slides.md`** — Marp Markdown presentation. Open in VS Code with the [Marp for VS Code](https://marketplace.visualstudio.com/items?itemName=marp-team.marp-vscode) extension for a live slide preview. Export to PDF/HTML for screen recording.
- **`notes.md`** — Complete reference: every diagram, every comparison table, all demo source, the episode's Key Takeaways, an **Interview Questions** section with model answers, and further reading.

Runnable artifacts live in `demos/`, one folder per episode.

---

## Setup

### Install Python 3.10+

Every demo is **standard library only**. There is nothing to `pip install`, no virtual environment, and no server to run.

**Linux (Debian/Ubuntu)**
```bash
sudo apt update && sudo apt install python3
python3 --version
```

**macOS**
```bash
brew install python@3.12
python3 --version
```

**Windows**
```powershell
winget install Python.Python.3.12
python --version
```

On Windows use `python` wherever the demo READMEs say `python3`.

### Run your first demo

```bash
cd demos/ep02_estimation
python3 estimate.py
```

That prints the full estimation table for three scenarios — QPS, storage, bandwidth, cache size, server count. If that works, every other demo in the series works.

### Marp (for slides)

Install the **Marp for VS Code** extension, or use the CLI:

```bash
npm install -g @marp-team/marp-cli
marp episodes/ep01_what_the_interview_actually_tests/slides.md --pdf
```

---

## Demos

```
demos/
├── ep01_framework_worksheet/  worksheet.md, transcript_first_8_minutes.md
├── ep02_estimation/           estimate.py, photo_service_worksheet.md
├── ep03_consistent_hashing/   hash_ring.py
├── ep04_cache_stampede/       lru_ttl.py, stampede.py
├── ep05_job_queue/            job_queue.py
├── ep06_resilience/           rate_limiters.py, circuit_breaker.py
└── ep07_walkthroughs/         url_shortener.py, feed_fanout.py
```

Each folder has a `README.md` with the exact run command and what to look for in the output. The concurrency and timing demos print one representative run — the numbers move between runs, and the demo README says which ones.

---

## See Also

- `VIDEO_SERIES_PLAN.md` — full episode breakdown with topics, demos, and duration estimates
