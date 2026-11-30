"""Read Shopify /products.json pages saved from TinyFish fetch_content results (markdown escapes underscores).

TinyFish cuts very large pages off at about 1 MB, so a page can end mid-product. products() then returns every
product that arrived whole (and complete=False), instead of nothing.
"""
import json

_dec = json.JSONDecoder()


def products(result, partial=True):
    t = (result.get("text") or "").replace("\\_", "_")
    try:
        return json.loads(t)["products"]
    except (ValueError, KeyError):
        if not partial:
            return None
    i = t.find('"products":[')
    if i < 0:
        return None
    i += len('"products":[')
    out = []
    while True:
        while i < len(t) and t[i] in " ,\n":
            i += 1
        try:
            obj, i = _dec.raw_decode(t, i)
        except ValueError:
            break
        out.append(obj)
    return out
