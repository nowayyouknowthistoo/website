"""End-to-end integration tests for the FastAPI listings-search app.

These drive the *real* app in-process over ASGI (httpx + ASGITransport), so we
exercise the HTTP layer, the aggregation/dedupe logic in backend.search, and the
JSON serving contract — with ZERO network and NO API keys.

This module is deliberately SELF-CONTAINED: it does not rely on tests/conftest.py
(owned by another agent). We monkeypatch ``backend.search.SOURCES`` to async stubs
returning canned ``Listing`` objects, and reset the in-process cache for every test,
so behaviour is deterministic regardless of what any shared fixture does.
"""
import asyncio

import httpx
import pytest
from httpx import ASGITransport

from backend import search as search_mod
from backend.app import app
from backend.clients.base import SourceError
from backend.models import Listing

# Every listing in the API output must carry these keys (CONTRACT.md "Listing fields").
REQUIRED_LISTING_KEYS = {
    "source", "id", "title", "url", "price",
    "currency", "image", "condition", "seller", "location",
}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _listing(source, _id, title="Item", price=10.0):
    return Listing(
        source=source,
        id=_id,
        title=title,
        url=f"https://example.test/{source}/{_id}",
        price=price,
        currency="USD",
        image=f"https://img.test/{source}/{_id}.jpg",
        condition="Pre-owned",
        seller=f"{source}_seller",
        location="US",
    )


def _stub(rows=None, *, raises=None):
    """Build an async source stub matching the client signature
    ``search(client, q, limit=, newest=) -> [Listing]``."""
    rows = rows or []

    async def _fn(client, q, limit=50, newest=True):
        if raises is not None:
            raise raises
        return list(rows)

    return _fn


def _client():
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    """Reset the module cache and install a clean default source map per test.

    Self-contained: does not depend on the sibling conftest. Individual tests
    override ``backend.search.SOURCES`` as needed via monkeypatch.
    """
    monkeypatch.setattr(search_mod, "_cache", {})
    monkeypatch.setattr(
        search_mod,
        "SOURCES",
        {
            "ebay": _stub([_listing("ebay", "e1"), _listing("ebay", "e2")]),
            "etsy": _stub([_listing("etsy", "t1")]),
        },
    )
    yield


def _set_sources(monkeypatch, mapping):
    monkeypatch.setattr(search_mod, "SOURCES", mapping)


# --------------------------------------------------------------------------- #
# /api/health
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_health_ok_with_booleans():
    async with _client() as c:
        r = await c.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert set(body) >= {"ok", "ebay", "etsy"}
    assert isinstance(body["ebay"], bool)
    assert isinstance(body["etsy"], bool)


# --------------------------------------------------------------------------- #
# /api/search — frozen JSON shape
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_search_frozen_shape(monkeypatch):
    async with _client() as c:
        r = await c.get("/api/search", params={"q": "nirvana"})
    assert r.status_code == 200
    body = r.json()

    # top-level frozen shape
    assert set(body) >= {"query", "took_ms", "cached", "sources", "listings"}
    assert body["query"] == "nirvana"
    assert isinstance(body["took_ms"], (int, float))
    assert isinstance(body["cached"], bool) and body["cached"] is False

    # per-source: count + error
    assert set(body["sources"]) == {"ebay", "etsy"}
    for name, meta in body["sources"].items():
        assert set(meta) == {"count", "error"}
        assert isinstance(meta["count"], int)
        assert meta["error"] is None
    assert body["sources"]["ebay"]["count"] == 2
    assert body["sources"]["etsy"]["count"] == 1

    # listings list + required keys on every row
    assert isinstance(body["listings"], list)
    assert len(body["listings"]) == 3
    for row in body["listings"]:
        assert REQUIRED_LISTING_KEYS <= set(row), (
            f"missing keys: {REQUIRED_LISTING_KEYS - set(row)}"
        )
        assert row["source"] in ("ebay", "etsy")


@pytest.mark.asyncio
async def test_search_cached_flag_on_repeat(monkeypatch):
    async with _client() as c:
        first = (await c.get("/api/search", params={"q": "repeat-me"})).json()
        second = (await c.get("/api/search", params={"q": "repeat-me"})).json()
    assert first["cached"] is False
    assert second["cached"] is True
    assert second["listings"] == first["listings"]


# --------------------------------------------------------------------------- #
# one source fails -> 200, that source count:0 + error, other still present
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_one_source_error_never_500(monkeypatch):
    _set_sources(
        monkeypatch,
        {
            "ebay": _stub([_listing("ebay", "e1")]),
            "etsy": _stub(raises=SourceError("etsy", "no credentials (boom)")),
        },
    )
    async with _client() as c:
        r = await c.get("/api/search", params={"q": "shirt"})
    assert r.status_code == 200          # never 500
    body = r.json()
    assert body["sources"]["etsy"]["count"] == 0
    assert isinstance(body["sources"]["etsy"]["error"], str)
    assert "no credentials" in body["sources"]["etsy"]["error"]
    # the healthy source still returns
    assert body["sources"]["ebay"]["count"] == 1
    assert any(row["source"] == "ebay" for row in body["listings"])
    assert all(row["source"] != "etsy" for row in body["listings"])


@pytest.mark.asyncio
async def test_unexpected_exception_is_contained(monkeypatch):
    """A non-SourceError raised by a source must still yield 200 with an error string
    (search._one has a broad except), and the other source must survive."""
    _set_sources(
        monkeypatch,
        {
            "ebay": _stub([_listing("ebay", "e1")]),
            "etsy": _stub(raises=RuntimeError("kaboom")),
        },
    )
    async with _client() as c:
        r = await c.get("/api/search", params={"q": "shirt"})
    assert r.status_code == 200
    body = r.json()
    assert body["sources"]["etsy"]["count"] == 0
    assert "kaboom" in body["sources"]["etsy"]["error"]
    assert body["sources"]["ebay"]["count"] == 1


# --------------------------------------------------------------------------- #
# empty q -> 200 with empty listings
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_empty_query_returns_empty(monkeypatch):
    async with _client() as c:
        r = await c.get("/api/search", params={"q": ""})
    assert r.status_code == 200
    body = r.json()
    assert body["query"] == ""
    assert body["listings"] == []
    assert body["sources"] == {}


@pytest.mark.asyncio
async def test_whitespace_query_returns_empty(monkeypatch):
    async with _client() as c:
        r = await c.get("/api/search", params={"q": "   "})
    assert r.status_code == 200
    body = r.json()
    assert body["listings"] == []


@pytest.mark.asyncio
async def test_empty_query_still_has_cached_key(monkeypatch):
    # Regression: the empty-query early return must carry the full frozen shape.
    async with _client() as c:
        body = (await c.get("/api/search", params={"q": ""})).json()
    assert "cached" in body and body["cached"] is False
    assert isinstance(body["took_ms"], float)


# --------------------------------------------------------------------------- #
# sources=ebay -> only eBay in the sources dict
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_sources_filter_ebay_only(monkeypatch):
    async with _client() as c:
        body = (await c.get("/api/search", params={"q": "x", "sources": "ebay"})).json()
    assert set(body["sources"]) == {"ebay"}
    assert all(row["source"] == "ebay" for row in body["listings"])


@pytest.mark.asyncio
async def test_sources_filter_etsy_only(monkeypatch):
    async with _client() as c:
        body = (await c.get("/api/search", params={"q": "x", "sources": "etsy"})).json()
    assert set(body["sources"]) == {"etsy"}


# --------------------------------------------------------------------------- #
# GET / -> frontend index.html (200, text/html) OR JSON if not built; always 200
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_index_served():
    async with _client() as c:
        r = await c.get("/")
    assert r.status_code == 200
    ctype = r.headers.get("content-type", "")
    if "text/html" in ctype:
        assert "<!DOCTYPE html>" in r.text or "<html" in r.text.lower()
    else:
        # frontend not built yet -> JSON fallback is acceptable
        assert "application/json" in ctype


# --------------------------------------------------------------------------- #
# dedupe: same (source,id) collapses to one row
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_dedupe_same_id(monkeypatch):
    dup = [_listing("ebay", "dup", title="First"), _listing("ebay", "dup", title="Second")]
    _set_sources(monkeypatch, {"ebay": _stub(dup)})
    async with _client() as c:
        body = (await c.get("/api/search", params={"q": "dup"})).json()
    ids = [row["id"] for row in body["listings"]]
    assert ids == ["dup"]               # only one survives in the output (contract req.)
    assert len(body["listings"]) == 1


@pytest.mark.asyncio
async def test_source_count_matches_deduped_rows(monkeypatch):
    dup = [_listing("ebay", "dup", title="First"), _listing("ebay", "dup", title="Second")]
    _set_sources(monkeypatch, {"ebay": _stub(dup)})
    async with _client() as c:
        body = (await c.get("/api/search", params={"q": "dup"})).json()
    # one row actually surfaces, so a self-consistent count would be 1
    assert body["sources"]["ebay"]["count"] == len(body["listings"]) == 1


@pytest.mark.asyncio
async def test_same_id_across_sources_both_kept(monkeypatch):
    """Dedupe key is (source, id) — same id from different sources must both survive."""
    _set_sources(
        monkeypatch,
        {
            "ebay": _stub([_listing("ebay", "SAME")]),
            "etsy": _stub([_listing("etsy", "SAME")]),
        },
    )
    async with _client() as c:
        body = (await c.get("/api/search", params={"q": "x"})).json()
    keys = {(row["source"], row["id"]) for row in body["listings"]}
    assert keys == {("ebay", "SAME"), ("etsy", "SAME")}


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
