"""Fan out one query to every ready source at once, merge, dedupe, cache.

Speed design:
- Both API calls fire concurrently (asyncio.gather); total latency ~= the slower single call.
- A shared httpx.AsyncClient keeps connections warm (keep-alive), so repeat searches skip TCP/TLS setup.
- A tiny in-process TTL cache returns an identical recent query instantly (0 network).
- One slow/broken source never blocks the other: each is wrapped, errors are reported per-source.
"""
import asyncio
import time

import httpx

from . import config
from .clients import ebay, etsy
from .clients.base import SourceError

_client: httpx.AsyncClient | None = None
_cache: dict[tuple, tuple[float, dict]] = {}

SOURCES = {"ebay": ebay.search, "etsy": etsy.search}


def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        limits = httpx.Limits(max_keepalive_connections=20, max_connections=40)
        _client = httpx.AsyncClient(timeout=config.TIMEOUT, limits=limits,
                                    headers={"User-Agent": "fastsearch/0.1"})
    return _client


async def aclose() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def _one(name: str, fn, q: str, limit: int, newest: bool) -> tuple[str, list, str | None]:
    try:
        rows = await fn(get_client(), q, limit=limit, newest=newest)
        return name, [r.dict() for r in rows], None
    except SourceError as e:
        return name, [], e.message
    except httpx.TimeoutException:
        return name, [], "timed out"
    except Exception as e:                       # never let one source crash the search
        return name, [], f"{type(e).__name__}: {e}"


async def search(q: str, limit: int = 50, newest: bool = True, sources: list[str] | None = None) -> dict:
    q = (q or "").strip()
    if not q:
        return {"query": q, "took_ms": 0.0, "sources": {}, "listings": [], "cached": False}
    use = [s for s in (sources or SOURCES) if s in SOURCES]
    key = (q.lower(), limit, newest, tuple(sorted(use)))
    now = time.time()
    hit = _cache.get(key)
    if hit and now - hit[0] < config.CACHE_TTL:
        return {**hit[1], "cached": True}

    t0 = time.perf_counter()
    results = await asyncio.gather(*[_one(s, SOURCES[s], q, limit, newest) for s in use])
    merged, seen, meta = [], set(), {}
    for name, rows, err in results:
        kept = 0
        for r in rows:
            dk = (r["source"], r["id"])
            if dk in seen:
                continue
            seen.add(dk)
            merged.append(r)
            kept += 1
        meta[name] = {"count": kept, "error": err}
    if newest:
        pass  # sources already return newest-first; interleave keeps each source's order
    out = {"query": q, "took_ms": round((time.perf_counter() - t0) * 1000, 1),
           "sources": meta, "listings": merged, "cached": False}
    _cache[key] = (now, out)
    return out
