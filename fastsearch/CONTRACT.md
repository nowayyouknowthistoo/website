# fastsearch — internal contract (do not break)

Local-first vintage/listings search over **eBay** (Browse API) and **Etsy** (Open API v3),
aggregated into one feed. Python 3.11, FastAPI + httpx (async). No build step for the frontend.

## Layout
```
backend/
  config.py        # env/.env -> settings; ebay_ready()/etsy_ready()
  models.py        # Listing dataclass (.dict())
  clients/ebay.py  # async search(client, q, limit, newest) -> [Listing]
  clients/etsy.py  # async search(client, q, limit, newest) -> [Listing]
  clients/base.py  # SourceError(source, message)
  search.py        # search(q, limit, newest, sources) -> dict  (fan-out, cache, dedupe)
  app.py           # FastAPI: /api/search, /api/health, serves frontend/
frontend/          # index.html (+ optional app.js/style.css), served at /
tests/             # pytest
scripts/           # smoke/perf helpers
run.sh             # uvicorn backend.app:app on 127.0.0.1:8000
```

## HTTP API (frozen — frontend & tests depend on this)
`GET /api/health` -> `{"ok": true, "ebay": bool, "etsy": bool}`

`GET /api/search?q=<str>&limit=<1..200>&newest=<bool>&sources=<csv>`
```json
{
  "query": "nirvana shirt",
  "took_ms": 142.0,
  "cached": false,
  "sources": { "ebay": {"count": 50, "error": null},
               "etsy": {"count": 23, "error": "etsy: no credentials ..."} },
  "listings": [
    { "source": "ebay", "id": "v1|123|0", "title": "...", "url": "https://...",
      "price": 44.0, "currency": "USD", "image": "https://...",
      "condition": "Pre-owned", "seller": "user123", "location": "US" }
  ]
}
```
- `sources` csv optional (e.g. `ebay` or `ebay,etsy`); empty = all ready sources.
- A missing/broken source returns `count:0` + `error`, never 500. The other source still returns.
- `listings` is deduped by `(source,id)`, newest-first within each source.

## Listing fields
`source` ("ebay"|"etsy"), `id`, `title`, `url`, `price` (float|null), `currency`,
`image` (url|null), `condition` (str|null), `seller` (str|null), `location` (str|null).

## Keys / secrets
Read only from env/.env via `backend/config.py`. Never hard-code or commit a key.
`.env` is gitignored. Tests must run with NO real keys (mock the HTTP layer).
