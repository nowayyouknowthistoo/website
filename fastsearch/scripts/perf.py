#!/usr/bin/env python3
"""Standalone performance probe for the fastsearch aggregator.

Proves the two design claims from backend/search.py without any network:

1. Concurrency: two sources that each sleep SLEEP_MS run via asyncio.gather, so a
   two-source search finishes in ~= the SLOWER single source, NOT the sum.
   PASS iff total <= 1.5x single-source time.
2. Cache: an identical repeat query is served from the in-process TTL cache with
   sub-millisecond latency (no source calls at all).

    python scripts/perf.py

Dependency-light: standard library + the backend package.
"""
import asyncio
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import search as search_mod  # noqa: E402
from backend.models import Listing  # noqa: E402

SLEEP_MS = 80            # simulated per-source network latency
CONCURRENCY_FACTOR = 1.5  # fail if total > 1.5x a single source
REPEATS = 5


def _slow_source(name):
    async def _fn(client, q, limit=50, newest=True):
        await asyncio.sleep(SLEEP_MS / 1000.0)
        return [Listing(source=name, id=f"{name}-1", title=f"{name} item",
                        url="https://example.test/x", price=1.0, currency="USD",
                        image=None, condition=None, seller=None, location=None)]
    return _fn


async def _timed(coro_factory):
    t0 = time.perf_counter()
    await coro_factory()
    return (time.perf_counter() - t0) * 1000.0


async def _run():
    search_mod.SOURCES = {"ebay": _slow_source("ebay"), "etsy": _slow_source("etsy")}

    # ---- single source baseline (fresh cache each time) ----
    singles = []
    for i in range(REPEATS):
        search_mod._cache = {}
        singles.append(await _timed(
            lambda: search_mod.search(f"single-{i}", sources=["ebay"])
        ))
    single = statistics.median(singles)

    # ---- two sources concurrently (fresh cache each time) ----
    totals = []
    for i in range(REPEATS):
        search_mod._cache = {}
        totals.append(await _timed(
            lambda: search_mod.search(f"both-{i}", sources=["ebay", "etsy"])
        ))
    total = statistics.median(totals)

    # ---- cache hit latency (second identical call) ----
    search_mod._cache = {}
    await search_mod.search("cache-me", sources=["ebay", "etsy"])  # warm
    cache_hits = []
    for _ in range(REPEATS):
        cache_hits.append(await _timed(
            lambda: search_mod.search("cache-me", sources=["ebay", "etsy"])
        ))
    cache_hit = statistics.median(cache_hits)

    serial = single * 2  # what it would be WITHOUT concurrency

    print(f"simulated per-source latency : {SLEEP_MS:.1f} ms")
    print(f"single source (median)       : {single:.1f} ms")
    print(f"two sources concurrent       : {total:.1f} ms")
    print(f"hypothetical serial (2x)     : {serial:.1f} ms")
    print(f"cache hit latency (median)   : {cache_hit:.3f} ms")
    print()

    ok = True

    concurrency_ok = total <= single * CONCURRENCY_FACTOR
    print(
        f"[concurrency] two {SLEEP_MS}ms sources in {total:.1f}ms "
        f"(limit {single * CONCURRENCY_FACTOR:.1f}ms = {CONCURRENCY_FACTOR}x single) -> "
        f"{'PASS' if concurrency_ok else 'FAIL'}"
    )
    ok = ok and concurrency_ok

    cache_ok = cache_hit < 1.0
    print(
        f"[cache]       repeat query in {cache_hit:.3f}ms (sub-ms expected) -> "
        f"{'PASS' if cache_ok else 'FAIL'}"
    )
    ok = ok and cache_ok

    print()
    print("PERF PASSED" if ok else "PERF FAILED")
    return 0 if ok else 1


def main():
    return asyncio.run(_run())


if __name__ == "__main__":
    sys.exit(main())
