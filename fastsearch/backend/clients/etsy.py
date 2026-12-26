"""Etsy Open API v3 client, thin and direct. Key-only auth (x-api-key) is enough for public search.

Two calls per search, by necessity:
  1. findAllListingsActive (GET /listings/active) — keyword search, newest-first. Returns the plain
     ShopListing schema, which has NO images and no vintage flag.
  2. getListingsByListingIds (GET /listings/batch?includes=Images) — enriches up to 100 ids with
     images[].url_570xN and when_made (so we can label vintage). Images only ever come from an
     includes-capable endpoint, so step 1 alone yields photoless rows.

Docs: https://developers.etsy.com/documentation/reference#operation/findAllListingsActive
      https://developers.etsy.com/documentation/reference#operation/getListingsByListingIds
Note: active listings only; Etsy has no "sold" search.
"""
import re

import httpx

from .. import config
from .base import SourceError
from ..models import Listing

# Etsy counts "vintage" as 20+ years old. Derive it from when_made's leading year.
_VINTAGE_CUTOFF = 2006


def _is_vintage(when_made) -> bool:
    if not when_made:
        return False
    m = re.search(r"\d{4}", str(when_made))
    if m:
        return int(m.group()) <= _VINTAGE_CUTOFF
    return "before" in str(when_made).lower()


def _img(it: dict):
    imgs = it.get("images") or []
    return imgs[0].get("url_570xN") if imgs else None


def _parse(data: dict) -> list[Listing]:
    out = []
    for it in data.get("results") or []:
        price = it.get("price") or {}
        amt = None
        if price.get("amount") is not None and price.get("divisor"):
            amt = float(price["amount"]) / float(price["divisor"])
        out.append(Listing(
            source="etsy",
            id=str(it.get("listing_id", "")),
            title=it.get("title", ""),
            url=it.get("url", ""),
            price=amt,
            currency=price.get("currency_code", "USD"),
            image=_img(it),                                    # usually None from /active
            condition="vintage" if _is_vintage(it.get("when_made")) else None,
            seller=str(it.get("shop_id")) if it.get("shop_id") else None,
        ))
    return out


async def _enrich(client: httpx.AsyncClient, rows: list[Listing]) -> None:
    """Fill in image + vintage for rows lacking them, via one batch call. Non-fatal on failure."""
    ids = [r.id for r in rows if r.id and (r.image is None or r.condition is None)]
    if not ids:
        return
    try:
        r = await client.get(
            f"{config.ETSY_BASE}/listings/batch",
            headers={"x-api-key": config.ETSY_API_KEY},
            params={"listing_ids": ",".join(ids[:100]), "includes": "Images"},
        )
        if r.status_code != 200:
            return
        by_id = {str(it.get("listing_id")): it for it in (r.json().get("results") or [])}
    except Exception:
        return
    for row in rows:
        it = by_id.get(row.id)
        if not it:
            continue
        if row.image is None:
            row.image = _img(it)
        if row.condition is None and _is_vintage(it.get("when_made")):
            row.condition = "vintage"


async def search(client: httpx.AsyncClient, q: str, limit: int = 50, newest: bool = True) -> list[Listing]:
    if not config.etsy_ready():
        raise SourceError("etsy", "no credentials (set ETSY_API_KEY)")
    params = {"keywords": q, "limit": min(limit, 100),
              "sort_on": "created" if newest else "score", "sort_order": "down"}
    r = await client.get(
        f"{config.ETSY_BASE}/listings/active",
        headers={"x-api-key": config.ETSY_API_KEY},
        params=params,
    )
    if r.status_code != 200:
        raise SourceError("etsy", f"search {r.status_code}: {r.text[:200]}")
    rows = _parse(r.json())
    await _enrich(client, rows)
    return rows
