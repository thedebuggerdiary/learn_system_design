#!/usr/bin/env python3
"""Consistent hashing: how many keys actually move when a node joins or leaves.

Everyone can draw the ring. The number that matters is the one nobody quotes:
the fraction of keys that get remapped on a topology change, and how evenly
the keys sit across nodes when nothing is changing at all.

This script measures both, three ways:

    1. hash(key) % N          -- even distribution, catastrophic remapping
    2. ring, 1 vnode/node     -- good remapping, poor distribution
    3. ring, 150 vnodes/node  -- good remapping, good distribution

Run:
    python3 hash_ring.py

Standard library only. MD5 is used purely as a fast, well-distributed,
deterministic hash -- nothing here is security-sensitive, and determinism is
the point: the same run prints the same numbers every time.
"""

import bisect
import hashlib

KEY_COUNT = 100_000
VNODES = 150
HASH_SPACE = 2 ** 32


def h(value: str) -> int:
    """Hash a string into [0, 2^32)."""
    digest = hashlib.md5(value.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def make_keys(n: int) -> list:
    """Stand-ins for cache keys, user ids, shard keys -- whatever you partition."""
    return [f"key:{i}" for i in range(n)]


# ----------------------------------------------------------------------------
# Strategy 1: plain modulo hashing
# ----------------------------------------------------------------------------

class ModuloHashing:
    """The naive approach. hash(key) % number_of_nodes."""

    name = "hash(key) % N"

    def __init__(self, nodes: list):
        self.nodes = list(nodes)

    def get_node(self, key: str) -> str:
        return self.nodes[h(key) % len(self.nodes)]

    def add_node(self, node: str) -> None:
        self.nodes.append(node)

    def remove_node(self, node: str) -> None:
        self.nodes.remove(node)


# ----------------------------------------------------------------------------
# Strategy 2/3: consistent hash ring
# ----------------------------------------------------------------------------

class HashRing:
    """Nodes and keys share one circular hash space.

    A key belongs to the first node found walking clockwise from the key's
    position. Adding a node steals keys from exactly one arc; every other key
    stays where it was.

    vnodes controls how many points each physical node occupies on the ring.
    vnodes=1 is the textbook picture and is badly unbalanced in practice.
    """

    def __init__(self, nodes: list, vnodes: int = VNODES):
        self.vnodes = vnodes
        self.name = f"ring, {vnodes} vnode{'s' if vnodes != 1 else ''}/node"
        self._points = []      # sorted list of ring positions
        self._owner = {}       # ring position -> physical node name
        for node in nodes:
            self.add_node(node)

    def _positions_for(self, node: str) -> list:
        return [h(f"{node}#{i}") for i in range(self.vnodes)]

    def add_node(self, node: str) -> None:
        for position in self._positions_for(node):
            # Collisions are possible but vanishingly rare; skip if seen.
            if position in self._owner:
                continue
            self._owner[position] = node
            bisect.insort(self._points, position)

    def remove_node(self, node: str) -> None:
        for position in self._positions_for(node):
            if self._owner.get(position) == node:
                del self._owner[position]
                index = bisect.bisect_left(self._points, position)
                if index < len(self._points) and self._points[index] == position:
                    self._points.pop(index)

    def get_node(self, key: str) -> str:
        if not self._points:
            raise RuntimeError("ring is empty")
        index = bisect.bisect(self._points, h(key))
        if index == len(self._points):   # wrapped past 2^32 -> first point
            index = 0
        return self._owner[self._points[index]]


# ----------------------------------------------------------------------------
# Measurement
# ----------------------------------------------------------------------------

def assign_all(strategy, keys: list) -> dict:
    return {key: strategy.get_node(key) for key in keys}


def moved_fraction(before: dict, after: dict) -> float:
    moved = sum(1 for key, node in before.items() if after[key] != node)
    return moved / len(before)


def distribution(assignment: dict) -> dict:
    counts = {}
    for node in assignment.values():
        counts[node] = counts.get(node, 0) + 1
    return counts


def print_distribution(assignment: dict, total: int) -> None:
    counts = distribution(assignment)
    shares = []
    for node in sorted(counts):
        share = counts[node] / total
        shares.append(share)
        bar = "#" * int(share * 100)
        print(f"    {node:<10} {counts[node]:>8,}  {share:>6.1%}  {bar}")
    ideal = 1.0 / len(counts)
    smallest = min(shares)
    spread = f"{max(shares) / smallest:.2f}x" if smallest > 0 else "infinite"
    print(f"    {'ideal':<10} {'':>8}  {ideal:>6.1%}   "
          f"spread (max/min) = {spread}")


def rule(title: str) -> None:
    print()
    print("=" * 74)
    print(title)
    print("=" * 74)


def run_join_experiment(strategy, keys: list, new_node: str) -> None:
    print(f"\n  Strategy: {strategy.name}")

    before = assign_all(strategy, keys)
    print(f"\n  Distribution across {len(distribution(before))} nodes, before:")
    print_distribution(before, len(keys))

    strategy.add_node(new_node)
    after = assign_all(strategy, keys)

    print(f"\n  Distribution across {len(distribution(after))} nodes, "
          f"after adding {new_node}:")
    print_distribution(after, len(keys))

    fraction = moved_fraction(before, after)
    ideal = 1.0 / len(distribution(after))
    print(f"\n  KEYS MOVED: {fraction:.1%}   "
          f"(theoretical minimum for a fair ring: {ideal:.1%})")


def run_leave_experiment(strategy, keys: list, doomed: str) -> None:
    print(f"\n  Strategy: {strategy.name}")

    before = assign_all(strategy, keys)
    doomed_share = distribution(before).get(doomed, 0) / len(keys)

    strategy.remove_node(doomed)
    after = assign_all(strategy, keys)

    print(f"\n  Distribution after removing {doomed}:")
    print_distribution(after, len(keys))

    fraction = moved_fraction(before, after)
    print(f"\n  {doomed} held {doomed_share:.1%} of keys before it left.")
    print(f"  KEYS MOVED: {fraction:.1%}")

    # Where did the departed node's keys land?
    inherited = {}
    for key, node in before.items():
        if node == doomed:
            new_home = after[key]
            inherited[new_home] = inherited.get(new_home, 0) + 1
    print("\n  Its keys were absorbed by:")
    for node in sorted(inherited):
        print(f"    {node:<10} {inherited[node]:>8,}")


def main() -> None:
    keys = make_keys(KEY_COUNT)
    nodes = ["node-A", "node-B", "node-C", "node-D"]

    print(f"{KEY_COUNT:,} keys, starting with {len(nodes)} nodes.")
    print("Deterministic: MD5-based, so these numbers are identical on every run.")

    rule("1. MODULO HASHING -- adding a 5th node")
    run_join_experiment(ModuloHashing(nodes), keys, "node-E")
    print("""
  Distribution is perfectly even, and that is the only good news. Almost every
  key changed owners, because hash % 4 and hash % 5 agree for only about a
  fifth of keys. In a cache, that is a near-total cold start. In a database,
  that is moving your entire dataset while serving traffic.""")

    rule("2. CONSISTENT HASHING, 1 VNODE PER NODE -- adding a 5th node")
    run_join_experiment(HashRing(nodes, vnodes=1), keys, "node-E")
    print("""
  Movement collapsed to roughly 1/5 -- only the keys in the new node's arc
  moved. But look at the distribution: four random points on a circle do not
  produce four equal arcs, and the spread shows it. One node is carrying
  several times what another is.""")

    rule("3. CONSISTENT HASHING, 150 VNODES PER NODE -- adding a 5th node")
    run_join_experiment(HashRing(nodes, vnodes=VNODES), keys, "node-E")
    print("""
  Movement is still around 1/5, and now the distribution is tight -- every node
  sits near its fair share. Each physical node owns 150 small arcs scattered
  around the ring instead of one large random one, and the law of large numbers
  does the rest.""")

    rule("4. NODE REMOVAL, 150 VNODES -- node-B fails")
    run_leave_experiment(HashRing(nodes, vnodes=VNODES), keys, "node-B")
    print("""
  Only node-B's keys moved -- everything else stayed put. And they were spread
  across ALL surviving nodes rather than dumped on a single unlucky successor.
  That second property is the one that matters at 3am: with 1 vnode, node-B's
  entire load lands on exactly one neighbour, which is how a single failure
  becomes two.""")

    rule("SUMMARY")
    print("""
  Strategy               Keys moved (node joins)   Distribution
  ---------------------  -----------------------   -----------------------
  hash(key) % N          ~80%                      even
  ring, 1 vnode          ~20%                      poor, several x spread
  ring, 150 vnodes       ~20%                      tight, all near fair share

  Virtual nodes are not an optimization on consistent hashing. They are what
  makes consistent hashing usable.

  Try it: change VNODES at the top of this file from 150 to 10, then to 1,
  and rerun. Movement barely changes. Distribution falls apart.

  Where you meet this in the wild: Cassandra and DynamoDB partitioning, Redis
  Cluster hash slots (a fixed-16384-slot variant of the same idea), memcached
  client libraries, and load balancers doing sticky session routing.
""")


if __name__ == "__main__":
    main()
