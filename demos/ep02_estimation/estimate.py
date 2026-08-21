#!/usr/bin/env python3
"""Back-of-the-envelope estimation for system design interviews.

Takes a handful of assumptions about a system -- daily active users, actions
per user, object size, read/write ratio -- and derives everything the design
depends on: QPS, peak QPS, storage growth, bandwidth, cache size, server count.

The point is not the numbers. The point is that three systems which look alike
on a whiteboard are constrained by completely different things. Read across the
three scenarios at the bottom of this file and you can see it.

Run:
    python3 estimate.py

Standard library only. Nothing to install.
"""

from dataclasses import dataclass

SECONDS_PER_DAY = 86_400
DAYS_PER_YEAR = 365
BITS_PER_BYTE = 8


# ----------------------------------------------------------------------------
# Formatting helpers
# ----------------------------------------------------------------------------

def human_bytes(n: float) -> str:
    """Decimal units: 1 KB = 1,000 bytes. Storage vendors use these, so do we."""
    for suffix, size in (("PB", 1e15), ("TB", 1e12), ("GB", 1e9),
                         ("MB", 1e6), ("KB", 1e3)):
        if n >= size:
            return f"{n / size:,.1f} {suffix}"
    return f"{n:,.0f} B"


def human_count(n: float) -> str:
    for suffix, size in (("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if n >= size:
            return f"{n / size:,.1f}{suffix}"
    return f"{n:,.0f}"


def human_bits_per_sec(bytes_per_sec: float) -> str:
    bits = bytes_per_sec * BITS_PER_BYTE
    for suffix, size in (("Tbps", 1e12), ("Gbps", 1e9), ("Mbps", 1e6), ("Kbps", 1e3)):
        if bits >= size:
            return f"{bits / size:,.2f} {suffix}"
    return f"{bits:,.0f} bps"


def row(label: str, value: str, note: str = "") -> None:
    print(f"  {label:<32}{value:>16}   {note}")


def rule(title: str = "") -> None:
    if title:
        print()
        print(title)
        print("=" * 72)
    else:
        print("-" * 72)


# ----------------------------------------------------------------------------
# Reference tables -- the two things worth memorizing
# ----------------------------------------------------------------------------

POWERS_OF_TWO = [
    ("2^10", "1 thousand", "1 KB"),
    ("2^20", "1 million", "1 MB"),
    ("2^30", "1 billion", "1 GB"),
    ("2^40", "1 trillion", "1 TB"),
    ("2^50", "1 quadrillion", "1 PB"),
]

LATENCY_NUMBERS = [
    ("L1 cache reference", "1 ns"),
    ("Branch mispredict", "3 ns"),
    ("L2 cache reference", "4 ns"),
    ("Mutex lock/unlock", "20 ns"),
    ("Main memory reference", "100 ns"),
    ("Compress 1 KB (Snappy-class)", "2 us"),
    ("Send 1 KB over 1 Gbps network", "10 us"),
    ("SSD random read", "100 us"),
    ("Round trip in same datacenter", "500 us"),
    ("Read 1 MB sequentially from SSD", "1 ms"),
    ("Disk seek (spinning)", "10 ms"),
    ("Read 1 MB sequentially from disk", "20 ms"),
    ("Round trip CA -> Netherlands -> CA", "150 ms"),
]


def print_reference() -> None:
    rule("REFERENCE: powers of two")
    for power, approx, size in POWERS_OF_TWO:
        row(power, approx, size)

    rule("REFERENCE: latency numbers every engineer should know")
    for op, latency in LATENCY_NUMBERS:
        row(op, latency)
    print()
    print("  Memory is ~100x faster than SSD. SSD is ~100x faster than a disk seek.")
    print("  A cross-region round trip is 150 ms against a p99 budget of ~100 ms.")


# ----------------------------------------------------------------------------
# The model
# ----------------------------------------------------------------------------

@dataclass
class Scenario:
    """One system's assumptions. Edit these and rerun -- that is the interface."""

    name: str
    dau: float                      # daily active users
    writes_per_user_per_day: float  # the "action" being counted
    read_write_ratio: float         # reads per write
    bytes_per_write: float          # padded size of one stored record
    bytes_per_read: float           # size of one response on the wire
    peak_multiplier: float = 3.0    # 2-3x for consumer products
    replication_factor: int = 3
    retention_years: float = 5.0
    qps_per_server: float = 5_000.0

    # Cache sizing, method B: the hot working set in DISTINCT keys.
    cache_window_days: float = 2.0  # "hot" == created in the last N days
    cache_hit_rate: float = 0.80

    # Only meaningful for long-lived-connection systems (chat, presence, games).
    concurrent_fraction: float = 0.0   # fraction of DAU connected at once
    conns_per_server: float = 50_000.0

    # -- derived ------------------------------------------------------------

    @property
    def writes_per_day(self) -> float:
        return self.dau * self.writes_per_user_per_day

    @property
    def write_qps(self) -> float:
        return self.writes_per_day / SECONDS_PER_DAY

    @property
    def read_qps(self) -> float:
        return self.write_qps * self.read_write_ratio

    @property
    def peak_write_qps(self) -> float:
        return self.write_qps * self.peak_multiplier

    @property
    def peak_read_qps(self) -> float:
        return self.read_qps * self.peak_multiplier

    @property
    def storage_per_day(self) -> float:
        return self.writes_per_day * self.bytes_per_write

    @property
    def storage_per_year(self) -> float:
        return self.storage_per_day * DAYS_PER_YEAR

    @property
    def storage_per_year_replicated(self) -> float:
        return self.storage_per_year * self.replication_factor

    @property
    def storage_at_horizon(self) -> float:
        return self.storage_per_year_replicated * self.retention_years

    @property
    def ingress_bytes_per_sec(self) -> float:
        return self.write_qps * self.bytes_per_write

    @property
    def egress_bytes_per_sec(self) -> float:
        return self.read_qps * self.bytes_per_read

    @property
    def cache_working_set_objects(self) -> float:
        """Method B: distinct objects created inside the hot window."""
        return self.writes_per_day * self.cache_window_days

    @property
    def cache_working_set_bytes(self) -> float:
        # A cache holds the *served* representation, not the stored original --
        # which matters enormously for media: you cache the 300 KB render, not
        # the 2 MB upload.
        return self.cache_working_set_objects * self.bytes_per_read

    @property
    def cache_upper_bound_bytes(self) -> float:
        """Method A: 20% of one day's read volume. Over-counts hot keys."""
        return self.read_qps * SECONDS_PER_DAY * self.bytes_per_read * 0.20

    @property
    def origin_qps_after_cache(self) -> float:
        return self.read_qps * (1.0 - self.cache_hit_rate)

    @property
    def servers_by_qps(self) -> float:
        return self.peak_read_qps / self.qps_per_server

    @property
    def concurrent_connections(self) -> float:
        return self.dau * self.concurrent_fraction

    @property
    def servers_by_connections(self) -> float:
        return self.concurrent_connections / self.conns_per_server

    # -- output -------------------------------------------------------------

    def report(self) -> None:
        rule(f"SCENARIO: {self.name}")

        print("\n  Assumptions")
        row("DAU", human_count(self.dau))
        row("Writes per user per day", f"{self.writes_per_user_per_day:g}")
        row("Read:write ratio", f"{self.read_write_ratio:g}:1")
        row("Bytes per write (padded)", human_bytes(self.bytes_per_write))
        row("Bytes per read response", human_bytes(self.bytes_per_read))
        row("Peak multiplier", f"{self.peak_multiplier:g}x")
        row("Replication factor", f"{self.replication_factor}x")
        row("Retention", f"{self.retention_years:g} years")

        print("\n  Request rate")
        row("Writes per day", human_count(self.writes_per_day))
        row("Write QPS (avg)", human_count(self.write_qps) + "/s")
        row("Read QPS (avg)", human_count(self.read_qps) + "/s")
        row("Write QPS (peak)", human_count(self.peak_write_qps) + "/s")
        row("Read QPS (peak)", human_count(self.peak_read_qps) + "/s")

        print("\n  Storage")
        row("Per day", human_bytes(self.storage_per_day))
        row("Per year (logical)", human_bytes(self.storage_per_year))
        row("Per year (x replication)", human_bytes(self.storage_per_year_replicated))
        row(f"At {self.retention_years:g}-year horizon",
            human_bytes(self.storage_at_horizon))

        print("\n  Bandwidth")
        row("Ingress (writes)", human_bits_per_sec(self.ingress_bytes_per_sec))
        row("Egress (reads, avg)", human_bits_per_sec(self.egress_bytes_per_sec))
        row("Egress (reads, peak)",
            human_bits_per_sec(self.egress_bytes_per_sec * self.peak_multiplier))

        print("\n  Cache")
        row(f"Hot set ({self.cache_window_days:g} days of objects)",
            human_count(self.cache_working_set_objects) + " objs")
        row("  method B: working set", human_bytes(self.cache_working_set_bytes),
            "<- size for this")
        row("  method A: 20% daily reads", human_bytes(self.cache_upper_bound_bytes),
            "upper bound only")
        row(f"Origin QPS at {self.cache_hit_rate:.0%} hit rate",
            human_count(self.origin_qps_after_cache) + "/s",
            "<- sizes your replicas")

        print("\n  Servers")
        row("By peak read QPS",
            f"{self.servers_by_qps:,.0f}",
            f"at {human_count(self.qps_per_server)} QPS each")
        if self.concurrent_fraction > 0:
            row("Concurrent connections", human_count(self.concurrent_connections))
            row("By connections",
                f"{self.servers_by_connections:,.0f}",
                f"at {human_count(self.conns_per_server)} conns each")
        row("Plus zone redundancy (x1.5)",
            f"{max(self.servers_by_qps, self.servers_by_connections) * 1.5:,.0f}")
        print()


# ----------------------------------------------------------------------------
# Three scenarios with three different constraints
# ----------------------------------------------------------------------------

URL_SHORTENER = Scenario(
    name="URL shortener  (constraint: read QPS)",
    dau=100_000_000,
    writes_per_user_per_day=1,          # 100M new links/day
    read_write_ratio=100,               # redirects dominate
    bytes_per_write=500,                # code + long URL + timestamp, padded
    bytes_per_read=500,                 # a 301 response is tiny
    peak_multiplier=3,
    qps_per_server=5_000,
    cache_window_days=2,
)

PHOTO_SERVICE = Scenario(
    name="Photo sharing  (constraint: egress bandwidth)",
    dau=50_000_000,
    writes_per_user_per_day=0.2,        # 10M uploads/day
    read_write_ratio=50,
    bytes_per_write=2_000_000,          # 2 MB original
    bytes_per_read=300_000,             # 300 KB display-size render
    peak_multiplier=3,
    qps_per_server=5_000,
    cache_window_days=2,
)

CHAT = Scenario(
    name="Chat  (constraint: concurrent connections)",
    dau=100_000_000,
    writes_per_user_per_day=40,         # 4B messages/day
    read_write_ratio=2,                 # roughly one delivery per message
    bytes_per_write=200,
    bytes_per_read=200,
    peak_multiplier=2,                  # global product, flatter curve
    qps_per_server=10_000,
    cache_window_days=1,
    concurrent_fraction=0.10,           # 10% of DAU connected at any moment
    conns_per_server=50_000,
)


def main() -> None:
    print_reference()
    for scenario in (URL_SHORTENER, PHOTO_SERVICE, CHAT):
        scenario.report()

    rule("WHAT TO NOTICE")
    print("""
  URL shortener   Enormous request rate, trivial data. Everything hangs off
                  peak read QPS against an IMMUTABLE dataset -- so you can
                  cache with long TTLs and never invalidate on the hot path.

  Photo sharing   Trivial request rate (single-digit app servers), enormous
                  bytes. Petabytes per year and tens of Gbps of egress. The
                  design is object storage plus a CDN; the multi-terabyte
                  "cache" number is the script telling you RAM is the wrong
                  tool and that working set belongs at the edge.

  Chat            Moderate QPS, significant storage growth, and a constraint
                  that never appears in a QPS column: millions of concurrent
                  connections. Cut messages per user by 4x and the server
                  count does not move at all.

  Try it: set CHAT.writes_per_user_per_day to 10 and rerun. Storage drops 4x.
  Connections -- and therefore servers -- stay exactly where they were.
""")


if __name__ == "__main__":
    main()
