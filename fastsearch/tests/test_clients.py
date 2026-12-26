"""Unit tests for the per-source clients (backend/clients/ebay.py, etsy.py).

All HTTP is mocked with respx pointed at the real base URLs from config, so nothing
hits the network and no real API keys are needed.
"""
import httpx
import pytest
import respx

from backend import config
from backend.clients import ebay, etsy
from backend.clients.base import SourceError

from .conftest import EBAY_TOKEN_URL, EBAY_SEARCH_URL, ETSY_SEARCH_URL, ETSY_BATCH_URL


# --------------------------------------------------------------------------- eBay


@pytest.mark.asyncio
@respx.mock
async def test_ebay_token_and_search_parsing(ebay_token_data, ebay_search_data):
    token_route = respx.post(EBAY_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=ebay_token_data))
    search_route = respx.get(EBAY_SEARCH_URL).mock(
        return_value=httpx.Response(200, json=ebay_search_data))

    async with httpx.AsyncClient() as client:
        rows = await ebay.search(client, "nirvana shirt", limit=50, newest=True)

    assert token_route.called
    assert search_route.called

    # token sent as Bearer on the search request
    sreq = search_route.calls.last.request
    assert sreq.headers["Authorization"] == "Bearer TESTTOKEN"
    assert sreq.headers["X-EBAY-C-MARKETPLACE-ID"] == config.EBAY_MARKETPLACE
    assert sreq.url.params["q"] == "nirvana shirt"
    assert sreq.url.params["sort"] == "newlyListed"

    assert len(rows) == 5
    first = rows[0]
    assert first.source == "ebay"
    assert first.id == "v1|111111111111|0"
    assert first.title == "Vintage Nirvana In Utero Tour T-Shirt Size L"
    assert first.url == "https://www.ebay.com/itm/111111111111"
    assert first.price == 44.0 and isinstance(first.price, float)
    assert first.currency == "USD"
    assert first.image == "https://i.ebayimg.com/images/g/111/s-l500.jpg"
    assert first.condition == "Pre-owned"
    assert first.seller == "coolvintageseller"
    assert first.location == "US"


@pytest.mark.asyncio
@respx.mock
async def test_ebay_image_falls_back_to_thumbnail(ebay_token_data, ebay_search_data):
    respx.post(EBAY_TOKEN_URL).mock(return_value=httpx.Response(200, json=ebay_token_data))
    respx.get(EBAY_SEARCH_URL).mock(return_value=httpx.Response(200, json=ebay_search_data))

    async with httpx.AsyncClient() as client:
        rows = await ebay.search(client, "nirvana", limit=50)

    # item 2 in the fixture has no `image`, only `thumbnailImages`
    item = next(r for r in rows if r.id == "v1|222222222222|0")
    assert item.image == "https://i.ebayimg.com/thumbs/g/222/s-l225.jpg"


@pytest.mark.asyncio
@respx.mock
async def test_ebay_token_is_cached(ebay_token_data, ebay_search_data):
    token_route = respx.post(EBAY_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=ebay_token_data))
    respx.get(EBAY_SEARCH_URL).mock(return_value=httpx.Response(200, json=ebay_search_data))

    async with httpx.AsyncClient() as client:
        await ebay.search(client, "a", limit=5)
        await ebay.search(client, "b", limit=5)

    # token fetched once, reused for the second search (within expiry)
    assert token_route.call_count == 1


@pytest.mark.asyncio
@respx.mock
async def test_ebay_newest_false_omits_sort(ebay_token_data, ebay_search_data):
    respx.post(EBAY_TOKEN_URL).mock(return_value=httpx.Response(200, json=ebay_token_data))
    route = respx.get(EBAY_SEARCH_URL).mock(
        return_value=httpx.Response(200, json=ebay_search_data))

    async with httpx.AsyncClient() as client:
        await ebay.search(client, "x", limit=5, newest=False)

    assert "sort" not in route.calls.last.request.url.params


@pytest.mark.asyncio
@respx.mock
async def test_ebay_search_500_raises_sourceerror(ebay_token_data):
    respx.post(EBAY_TOKEN_URL).mock(return_value=httpx.Response(200, json=ebay_token_data))
    respx.get(EBAY_SEARCH_URL).mock(return_value=httpx.Response(500, text="boom"))

    async with httpx.AsyncClient() as client:
        with pytest.raises(SourceError) as ei:
            await ebay.search(client, "x", limit=5)
    assert ei.value.source == "ebay"


@pytest.mark.asyncio
@respx.mock
async def test_ebay_search_401_raises_sourceerror(ebay_token_data):
    respx.post(EBAY_TOKEN_URL).mock(return_value=httpx.Response(200, json=ebay_token_data))
    respx.get(EBAY_SEARCH_URL).mock(return_value=httpx.Response(401, text="unauthorized"))

    async with httpx.AsyncClient() as client:
        with pytest.raises(SourceError):
            await ebay.search(client, "x", limit=5)


@pytest.mark.asyncio
@respx.mock
async def test_ebay_token_500_raises_sourceerror():
    respx.post(EBAY_TOKEN_URL).mock(return_value=httpx.Response(500, text="nope"))

    async with httpx.AsyncClient() as client:
        with pytest.raises(SourceError):
            await ebay.search(client, "x", limit=5)


@pytest.mark.asyncio
@respx.mock
async def test_ebay_missing_credentials_raises_without_http(monkeypatch):
    monkeypatch.setattr(config, "EBAY_CLIENT_ID", "")
    monkeypatch.setattr(config, "EBAY_CLIENT_SECRET", "")
    token_route = respx.post(EBAY_TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"access_token": "x", "expires_in": 1}))
    search_route = respx.get(EBAY_SEARCH_URL).mock(return_value=httpx.Response(200, json={}))

    async with httpx.AsyncClient() as client:
        with pytest.raises(SourceError) as ei:
            await ebay.search(client, "x", limit=5)

    assert ei.value.source == "ebay"
    assert not token_route.called
    assert not search_route.called


# --------------------------------------------------------------------------- Etsy


@pytest.mark.asyncio
@respx.mock
async def test_etsy_search_parsing(etsy_search_data, etsy_batch_data):
    # /active carries the core fields but NO images; images arrive from the batch call.
    route = respx.get(ETSY_SEARCH_URL).mock(
        return_value=httpx.Response(200, json=etsy_search_data))
    batch = respx.get(ETSY_BATCH_URL).mock(
        return_value=httpx.Response(200, json=etsy_batch_data))

    async with httpx.AsyncClient() as client:
        rows = await etsy.search(client, "nirvana shirt", limit=50, newest=True)

    req = route.calls.last.request
    assert req.headers["x-api-key"] == config.ETSY_API_KEY
    assert req.url.params["keywords"] == "nirvana shirt"
    # newest-first -> created / down
    assert req.url.params["sort_on"] == "created"
    assert req.url.params["sort_order"] == "down"
    # enrichment call carries the ids + includes=Images
    assert batch.called
    breq = batch.calls.last.request
    assert breq.url.params["includes"] == "Images"
    assert "1700000001" in breq.url.params["listing_ids"]

    assert len(rows) == 5
    first = rows[0]
    assert first.source == "etsy"
    assert first.id == "1700000001"
    assert first.title == "Vintage Nirvana Band Tee 1990s Single Stitch"
    assert first.url == "https://www.etsy.com/listing/1700000001"
    # price = amount / divisor = 4400 / 100 = 44.0
    assert first.price == 44.0
    assert first.currency == "USD"
    assert first.image == "https://i.etsystatic.com/1/570xN.1.jpg"   # from batch enrichment
    assert first.condition == "vintage"        # when_made "1990s"
    assert first.seller == "9000001"           # shop_id, stringified


@pytest.mark.asyncio
@respx.mock
async def test_etsy_non_vintage_condition_is_none(etsy_search_data, etsy_batch_data):
    respx.get(ETSY_SEARCH_URL).mock(return_value=httpx.Response(200, json=etsy_search_data))
    respx.get(ETSY_BATCH_URL).mock(return_value=httpx.Response(200, json=etsy_batch_data))

    async with httpx.AsyncClient() as client:
        rows = await etsy.search(client, "x", limit=50)

    non_vintage = next(r for r in rows if r.id == "1700000002")
    assert non_vintage.condition is None       # when_made "2020_2025"
    # price = 2599 / 100 = 25.99
    assert non_vintage.price == 25.99


@pytest.mark.asyncio
@respx.mock
async def test_etsy_batch_failure_is_nonfatal(etsy_search_data):
    # If the image-enrichment batch call fails, search still returns the core rows (photoless).
    respx.get(ETSY_SEARCH_URL).mock(return_value=httpx.Response(200, json=etsy_search_data))
    respx.get(ETSY_BATCH_URL).mock(return_value=httpx.Response(500, text="boom"))

    async with httpx.AsyncClient() as client:
        rows = await etsy.search(client, "x", limit=50)

    assert len(rows) == 5
    assert all(r.image is None for r in rows)   # no images, but no exception


@pytest.mark.asyncio
@respx.mock
async def test_etsy_newest_false_sorts_by_score(etsy_search_data, etsy_batch_data):
    route = respx.get(ETSY_SEARCH_URL).mock(
        return_value=httpx.Response(200, json=etsy_search_data))
    respx.get(ETSY_BATCH_URL).mock(return_value=httpx.Response(200, json=etsy_batch_data))

    async with httpx.AsyncClient() as client:
        await etsy.search(client, "x", limit=50, newest=False)

    assert route.calls.last.request.url.params["sort_on"] == "score"


@pytest.mark.asyncio
@respx.mock
async def test_etsy_non_200_raises_sourceerror():
    respx.get(ETSY_SEARCH_URL).mock(return_value=httpx.Response(500, text="server error"))

    async with httpx.AsyncClient() as client:
        with pytest.raises(SourceError) as ei:
            await etsy.search(client, "x", limit=5)
    assert ei.value.source == "etsy"


@pytest.mark.asyncio
@respx.mock
async def test_etsy_missing_key_raises_without_http(monkeypatch):
    monkeypatch.setattr(config, "ETSY_API_KEY", "")
    route = respx.get(ETSY_SEARCH_URL).mock(return_value=httpx.Response(200, json={}))

    async with httpx.AsyncClient() as client:
        with pytest.raises(SourceError) as ei:
            await etsy.search(client, "x", limit=5)

    assert ei.value.source == "etsy"
    assert not route.called
