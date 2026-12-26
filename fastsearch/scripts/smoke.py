#!/usr/bin/env python3
"""Standalone smoke test for fastsearch.

Boots the FastAPI app in-process over ASGI with STUBBED sources (no network, no
API keys) and runs a few example queries, printing a compact human-readable
summary. Exits non-zero on any failure.

    python scripts/smoke.py

Dependency-light: only httpx (already a project dep) + the backend package.
"""
import asyncio
import sys
from pathlib import Path

# allow `python scripts/smoke.py` from anywhere
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
from httpx import ASGITransport  # noqa: E402

from backend import search as search_mod  # noqa: E402
from backend.app import app  # noqa: E402
from backend.clients.base import SourceError  # noqa: E402
from backend.models import Listing  # noqa: E402


def _listing(source, _id, title):
    return Listing(
        source=source, id=_id, title=title,
        url=f"https://example.test/{source}/{_id}",
        price=19.99, currency="USD",
        image=f"https://img.test/{source}/{_id}.jpg",
        condition="Pre-owned", seller=f"{source}_shop", location="US",
    )


def _stub(rows, *, raises=None):
    async def _fn(client, q, limit=50, newest=True):
        if raises is not None:
            raise raises
        return [_listing(r[0], r[1], r[2]) for r in rows]
    return _fn


def _install_stubs():
    """Replace real sources with offline stubs; wipe the cache."""
    search_mod._cache = {}
    search_mod.SOURCES = {
        "ebay": _stub([
            ("ebay", "e1", "Nirvana 1992 Tour Tee"),
            ("ebay", "e2", "Vintage Pearl Jam Ten Shirt"),
            ("ebay", "e3", "Soundgarden Badmotorfinger Longsleeve"),
        ]),
        "etsy": _stub([
            ("etsy", "t1", "Handmade Grunge Flannel"),
            ("etsy", "t2", "Reworked 90s Band Tee"),
        ]),
    }


async def _run():
    _install_stubs()
    # one deliberately broken source to prove graceful degradation
    broken_sources = {
        "ebay": search_mod.SOURCES["ebay"],
        "etsy": _stub([], raises=SourceError("etsy", "no credentials (stubbed outage)")),
    }

    failures = []
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://smoke") as c:
        # health
        h = await c.get("/api/health")
        print(f"[health] {h.status_code} {h.json()}")
        if h.status_code != 200 or h.json().get("ok") is not True:
            failures.append("health not ok")

        checks = [
            ("all sources", {"q": "nirvana"}, None),
            ("ebay only", {"q": "nirvana", "sources": "ebay"}, None),
            ("empty query", {"q": ""}, None),
            ("one source down", {"q": "nirvana"}, broken_sources),
        ]

        for label, params, srcmap in checks:
            saved = search_mod.SOURCES
            search_mod._cache = {}
            if srcmap is not None:
                search_mod.SOURCES = srcmap
            try:
                r = await c.get("/api/search", params=params)
            finally:
                search_mod.SOURCES = saved

            if r.status_code != 200:
                failures.append(f"{label}: HTTP {r.status_code}")
                print(f"[{label}] FAIL HTTP {r.status_code}")
                continue

            body = r.json()
            counts = {s: m["count"] for s, m in body["sources"].items()}
            errs = {s: m["error"] for s, m in body["sources"].items() if m["error"]}
            titles = [row["title"] for row in body["listings"][:3]]
            print(
                f"[{label}] q={body['query']!r} took_ms={body['took_ms']} "
                f"cached={body.get('cached')} counts={counts}"
                + (f" errors={errs}" if errs else "")
            )
            for t in titles:
                print(f"    - {t}")

            # per-check invariants
            if label == "empty query" and body["listings"]:
                failures.append("empty query returned listings")
            if label == "ebay only" and set(body["sources"]) != {"ebay"}:
                failures.append("ebay-only leaked other sources")
            if label == "one source down":
                if body["sources"].get("etsy", {}).get("count") != 0:
                    failures.append("broken source did not report count 0")
                if not body["sources"].get("etsy", {}).get("error"):
                    failures.append("broken source missing error string")
                if body["sources"].get("ebay", {}).get("count", 0) < 1:
                    failures.append("healthy source lost during outage")

    print()
    if failures:
        print(f"SMOKE FAILED ({len(failures)}):")
        for f in failures:
            print(f"  ! {f}")
        return 1
    print("SMOKE PASSED")
    return 0


def main():
    return asyncio.run(_run())


if __name__ == "__main__":
    sys.exit(main())
