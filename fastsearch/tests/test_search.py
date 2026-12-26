"""Unit tests for the aggregator (backend/search.py): fan-out, merge, dedupe, cache, filter.

All HTTP mocked with respx; no network, no real keys. The autouse fixtures in conftest
reset search._cache / search._client and the eBay token global between tests.
"""
import copy

import httpx
import pytest
import respx

from backend import search

from .conftest import EBAY_TOKEN_URL, EBAY_SEARCH_URL, ETSY_SEARCH_URL, ETSY_BATCH_URL


def _mock_ebay_ok(ebay_token_data, ebay_search_data):
    respx.post(EBAY_TOKEN_URL).mock(return_value=httpx.Response(200, json=ebay_token_data))
    return respx.get(EBAY_SEARCH_URL).mock(
        return_value=httpx.Response(200, json=ebay_search_data))


def _mock_etsy_ok(etsy_search_data):
    # Etsy does a second (batch) call to enrich images; mock it so the enrichment path is exercised
    # cleanly. An empty results list keeps rows photoless but is harmless for aggregator assertions.
    respx.get(ETSY_BATCH_URL).mock(return_value=httpx.Response(200, json={"count": 0, "results": []}))
    return respx.get(ETSY_SEARCH_URL).mock(
        return_value=httpx.Response(200, json=etsy_search_data))


@pytest.mark.asyncio
@respx.mock
async def test_both_sources_merged(ebay_token_data, ebay_search_data, etsy_search_data):
    _mock_ebay_ok(ebay_token_data, ebay_search_data)
    _mock_etsy_ok(etsy_search_data)

    out = await search.search("nirvana shirt", limit=50, newest=True)

    assert out["query"] == "nirvana shirt"
    assert out["cached"] is False
    assert isinstance(out["took_ms"], (int, float))
    assert "took_ms" in out

    assert out["sources"]["ebay"] == {"count": 5, "error": None}
    assert out["sources"]["etsy"] == {"count": 5, "error": None}

    assert len(out["listings"]) == 10
    srcs = {l["source"] for l in out["listings"]}
    assert srcs == {"ebay", "etsy"}
    # each listing carries the full schema
    sample = out["listings"][0]
    for field in ("source", "id", "title", "url", "price", "currency",
                  "image", "condition", "seller", "location"):
        assert field in sample


@pytest.mark.asyncio
@respx.mock
async def test_dedupe_by_source_id(ebay_token_data, ebay_search_data):
    # duplicate the first eBay item (same itemId) -> should collapse to one in listings
    dup = copy.deepcopy(ebay_search_data)
    dup["itemSummaries"].append(copy.deepcopy(dup["itemSummaries"][0]))

    respx.post(EBAY_TOKEN_URL).mock(return_value=httpx.Response(200, json=ebay_token_data))
    respx.get(EBAY_SEARCH_URL).mock(return_value=httpx.Response(200, json=dup))

    out = await search.search("nirvana", limit=50, sources=["ebay"])

    ids = [l["id"] for l in out["listings"]]
    # 6 rows parsed but the duplicate id appears only once in the merged feed
    assert len(ids) == len(set(ids))
    assert ids.count("v1|111111111111|0") == 1
    assert len(out["listings"]) == 5


@pytest.mark.asyncio
@respx.mock
async def test_one_source_errors_other_succeeds(ebay_token_data, ebay_search_data):
    _mock_ebay_ok(ebay_token_data, ebay_search_data)
    respx.get(ETSY_SEARCH_URL).mock(return_value=httpx.Response(500, text="etsy down"))

    out = await search.search("nirvana", limit=50)

    # no exception; eBay still returns, Etsy reports an error with count 0
    assert out["sources"]["ebay"]["count"] == 5
    assert out["sources"]["ebay"]["error"] is None
    assert out["sources"]["etsy"]["count"] == 0
    assert out["sources"]["etsy"]["error"] is not None
    assert "etsy" in out["sources"]["etsy"]["error"]
    assert len(out["listings"]) == 5
    assert all(l["source"] == "ebay" for l in out["listings"])


@pytest.mark.asyncio
@respx.mock
async def test_empty_query_no_http():
    out = await search.search("   ")

    assert out == {"query": "", "took_ms": 0.0, "sources": {}, "listings": [], "cached": False}
    assert len(respx.calls) == 0


@pytest.mark.asyncio
@respx.mock
async def test_cache_hit_makes_no_new_http(ebay_token_data, ebay_search_data, etsy_search_data):
    ebay_route = _mock_ebay_ok(ebay_token_data, ebay_search_data)
    etsy_route = _mock_etsy_ok(etsy_search_data)

    first = await search.search("nirvana shirt", limit=50, newest=True)
    ebay_calls_after_first = ebay_route.call_count
    etsy_calls_after_first = etsy_route.call_count

    second = await search.search("nirvana shirt", limit=50, newest=True)

    assert first["cached"] is False
    assert second["cached"] is True
    # second served from cache -> no additional HTTP to either source
    assert ebay_route.call_count == ebay_calls_after_first
    assert etsy_route.call_count == etsy_calls_after_first
    # payload (minus the cached flag) is identical
    assert second["listings"] == first["listings"]
    assert second["sources"] == first["sources"]


@pytest.mark.asyncio
@respx.mock
async def test_cache_is_case_insensitive(ebay_token_data, ebay_search_data):
    ebay_route = _mock_ebay_ok(ebay_token_data, ebay_search_data)

    await search.search("Nirvana Shirt", limit=50, sources=["ebay"])
    calls = ebay_route.call_count
    out2 = await search.search("nirvana shirt", limit=50, sources=["ebay"])

    assert out2["cached"] is True
    assert ebay_route.call_count == calls


@pytest.mark.asyncio
@respx.mock
async def test_sources_filter_only_calls_ebay(ebay_token_data, ebay_search_data, etsy_search_data):
    ebay_route = _mock_ebay_ok(ebay_token_data, ebay_search_data)
    etsy_route = _mock_etsy_ok(etsy_search_data)

    out = await search.search("nirvana", limit=50, sources=["ebay"])

    assert ebay_route.called
    assert not etsy_route.called
    assert set(out["sources"].keys()) == {"ebay"}
    assert all(l["source"] == "ebay" for l in out["listings"])


@pytest.mark.asyncio
@respx.mock
async def test_unknown_source_is_ignored(ebay_token_data, ebay_search_data):
    ebay_route = _mock_ebay_ok(ebay_token_data, ebay_search_data)

    out = await search.search("nirvana", limit=50, sources=["ebay", "bogus"])

    assert ebay_route.called
    assert set(out["sources"].keys()) == {"ebay"}
