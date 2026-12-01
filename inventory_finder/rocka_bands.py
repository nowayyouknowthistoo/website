"""Pull every Rockabilia band collection that carries old-numbered stock, page by page.

Rockabilia's site-wide products.json stops at the newest ~25,000 products, so older stock outside the sale section only
shows up through each band's /collections/<band>/products.json. Input: data/catalogs/sitemaps/rocka_band_todo.json
(collection handles). Output: data/catalogs/rockaband/<band>.json in the same {"results": [{"url", "text"}]} shape as the other
catalog files, so old_stock_catalog.load() reads them.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

DIR = Path("data/catalogs/rockaband")
UA = {"User-Agent": "Mozilla/5.0 (inventory research)"}


def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read().decode()
        except Exception as e:  # rate limits and resets: back off and retry
            if getattr(e, "code", None) in (400, 404):
                return None
            time.sleep(5 * (attempt + 1))
    return None


def main(handles):
    for i, band in enumerate(handles):
        out = DIR / f"{band}.json"
        if out.exists():
            continue
        results = []
        for page in range(1, 30):
            url = f"https://rockabilia.com/collections/{band}/products.json?limit=250&page={page}"
            text = get(url)
            if not text:
                break
            n = len(json.loads(text).get("products", []))
            if n == 0:
                break
            results.append({"url": url, "text": text})
            time.sleep(0.6)
            if n < 250:
                break
        out.write_text(json.dumps({"results": results}))
        print(i, band, sum(len(json.loads(r["text"])["products"]) for r in results), flush=True)


if __name__ == "__main__":
    main(json.load(open(sys.argv[1] if len(sys.argv) > 1 else "data/catalogs/sitemaps/rocka_band_todo.json")))
