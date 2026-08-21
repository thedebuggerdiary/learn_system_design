# Episode 2 Demo — Estimation Calculator

## Run

```bash
cd demos/ep02_estimation
python3 estimate.py
```

Windows: use `python estimate.py`.

Standard library only. Nothing to install, no arguments, no flags.

## What it prints

1. **The two reference tables** — powers of two, and the latency numbers. These are the only things in this series worth memorizing.
2. **Three scenario reports** — URL shortener, photo sharing, chat. Each one walks the full pipeline: assumptions → request rate → storage → bandwidth → cache → servers.
3. **A "what to notice" summary** — the point of the whole script.

## What to look for

Read *across* the three scenarios rather than down one of them. The systems look similar as boxes on a whiteboard and are constrained by completely different things:

| Scenario | The number that shapes it | The number that doesn't matter |
|---|---|---|
| URL shortener | Peak read QPS (hundreds of thousands/s) | Bandwidth (well under a gigabit) |
| Photo sharing | Egress bandwidth (tens of Gbps) | Request QPS (single-digit app servers) |
| Chat | Concurrent connections (millions) | Bytes per message (200 B) |

Two lines in each report deserve attention:

- **`method B: working set` vs `method A: 20% daily reads`** — two ways to apply the 80/20 rule to cache sizing. Method A over-counts, because a hot key is read thousands of times but stored once. Method B is the number to design with; A is a sanity upper bound.
- **`Origin QPS at 80% hit rate`** — the number that actually sizes your read replicas. A cache size on its own justifies nothing.

## Change the assumptions

The three scenarios are `Scenario` dataclass instances near the bottom of the file. Edit and rerun — that is the entire interface.

```python
# 1. Photo service with 4 MB originals instead of 2 MB
bytes_per_write=4_000_000        # storage doubles; egress does not (reads are renders)

# 2. URL shortener at 1000:1 instead of 100:1
read_write_ratio=1000            # server count 10x, storage unchanged

# 3. Chat users sending 10 messages/day instead of 40
writes_per_user_per_day=10       # storage drops 4x, connections unchanged
```

The third experiment is the one to actually run. Storage falls by 4x and the server count does not move a single machine, because the constraint was never messages — it was connections. That is what "find the constraint" means in practice.

## Note on the numbers

Everything here is order-of-magnitude. Decimal units throughout (1 GB = 10⁹ bytes). The per-server capacity figures (`qps_per_server`, `conns_per_server`) are assumptions, not measurements — they move by 5x depending on whether a request touches a database. Treat the server counts as "tens" or "hundreds," never as a procurement plan.

## Files

| File | What it is |
|---|---|
| `estimate.py` | The calculator. Run it. |
| `photo_service_worksheet.md` | The Episode 1 worksheet filled in end to end for a photo-sharing service, worked by hand rather than by script |

## Related

- Episode notes: `episodes/ep02_back_of_the_envelope_estimation/notes.md`
- Blank worksheet: `demos/ep01_framework_worksheet/worksheet.md`
