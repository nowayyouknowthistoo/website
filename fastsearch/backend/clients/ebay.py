"""eBay Browse API client. Written thin and directly, async via httpx.

Auth: client-credentials OAuth (app token), cached until ~expiry. One search = one Browse call.
Docs: https://developer.ebay.com/api-docs/buy/browse/resources/item_summary/methods/search
"""
import base64
import time

import httpx

from .. import config
from .base import SourceError
from ..models import Listing

_token = {"value": "", "exp": 0.0}


async def _get_token(client: httpx.AsyncClient) -> str:
    if _token["value"] and time.time() < _token["exp"] - 60:
        return _token["value"]
    basic = base64.b64encode(f"{config.EBAY_CLIENT_ID}:{config.EBAY_CLIENT_SECRET}".encode()).decode()
    r = await client.post(
        f"{config.EBAY_BASE}/identity/v1/oauth2/token",
        headers={"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
        data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"},
    )
    if r.status_code != 200:
        raise SourceError("ebay", f"token {r.status_code}: {r.text[:200]}")
    d = r.json()
    _token["value"] = d["access_token"]
    _token["exp"] = time.time() + float(d.get("expires_in", 7200))
    return _token["value"]


def _parse(data: dict) -> list[Listing]:
    out = []
    for it in data.get("itemSummaries") or []:
        price = (it.get("price") or {})
        img = (it.get("image") or {}).get("imageUrl") or (
            (it.get("thumbnailImages") or [{}])[0].get("imageUrl"))
        loc = (it.get("itemLocation") or {})
        out.append(Listing(
            source="ebay",
            id=str(it.get("itemId", "")),
            title=it.get("title", ""),
            url=it.get("itemWebUrl") or it.get("itemHref", ""),
            price=float(price["value"]) if price.get("value") else None,
            currency=price.get("currency", "USD"),
            image=img,
            condition=it.get("condition"),
            seller=(it.get("seller") or {}).get("username"),
            location=loc.get("country"),
        ))
    return out


async def search(client: httpx.AsyncClient, q: str, limit: int = 50, newest: bool = True) -> list[Listing]:
    if not config.ebay_ready():
        raise SourceError("ebay", "no credentials (set EBAY_CLIENT_ID / EBAY_CLIENT_SECRET)")
    token = await _get_token(client)
    params = {"q": q, "limit": min(limit, 200)}
    if newest:
        params["sort"] = "newlyListed"
    r = await client.get(
        f"{config.EBAY_BASE}/buy/browse/v1/item_summary/search",
        headers={"Authorization": f"Bearer {token}",
                 "X-EBAY-C-MARKETPLACE-ID": config.EBAY_MARKETPLACE},
        params=params,
    )
    if r.status_code != 200:
        raise SourceError("ebay", f"search {r.status_code}: {r.text[:200]}")
    return _parse(r.json())
