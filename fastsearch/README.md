# fastsearch

A fast, local search over **eBay** and **Etsy** at once — one box, instant results, no loading
spinner, built to surface newly-listed items quickly. Vintage/band-tee hunting is the use case,
but the query is just text.

Only these two sources are included, because they publish official developer APIs that allow this
use. Depop, Vinted, Poshmark and Mercari do **not** offer a usable public search API, so they are
deliberately left out rather than scraped.

## How it works
- `GET /api/search?q=...` fans out to eBay + Etsy **concurrently**, so total time ≈ the slower of
  the two calls, not the sum.
- A warm keep-alive HTTP client and a short in-process cache make repeat/!near-identical searches
  effectively instant.
- One source being slow, down, or unconfigured never blocks the other — it just shows a small note.
- The frontend never shows a spinner: it keeps the current results on screen until the new ones are
  ready, then swaps them in.

## Get your own API keys (free)
Keys are read only from a local `.env` (gitignored) — they are never committed.

**eBay** — https://developer.ebay.com
1. Create a free developer account, create an application.
2. You get a **Client ID** (App ID) and **Client Secret** (Cert ID).
3. Sandbox keys work immediately (fake data). For real listings you need **Production** keys, which
   may require eBay to approve the app's use of the Browse API.

**Etsy** — https://developers.etsy.com
1. Create an account and register an app to get an **API key (keystring)**.
2. Etsy reviews/approves apps; the key's rate limit is tied to your app.

Then:
```sh
cp .env.example .env     # fill in the keys you have
```

## Run locally
```sh
pip install -r requirements.txt
./run.sh                 # http://127.0.0.1:8000
```
`GET /api/health` shows which sources have keys configured. With no keys the app still runs; each
source simply reports "no credentials" and returns nothing.

## Test
```sh
python -m pytest -q      # runs with NO real keys; the network is mocked
python scripts/smoke.py  # end-to-end with stubbed sources
python scripts/perf.py   # proves the two sources run concurrently
```

## Notes / limits
- Etsy's API returns **active** listings only (no sold data).
- eBay free dev accounts have daily call limits (thousands/day) — fine for personal use.
- Both APIs count every search against your key; the cache exists partly to be gentle with that.
