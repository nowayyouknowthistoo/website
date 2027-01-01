# New marketplaces for vintage Kurt Cobain / Nirvana shirts

Reconnaissance run (all via **free** Firecrawl scrape, $0). Goal: find marketplaces
*beyond* the ones already used (Vinted, Depop, Poshmark, Mercari, eBay, Etsy, Grailed,
Mercado Libre MX, GoTrendier, Wallapop, Yahoo JP) that (a) are readable by our scraper,
(b) expose title/price/listing-URL, and (c) serve product images from a host our artifact
image allowlist already permits — because any row without a sprite-able (allowlisted)
image is dropped at build time.

Each site below was hit with one Nirvana/Kurt search and graded on: **reads?**,
**listing URLs exposed?**, **image host**, **allowlisted now?**, **fit** (how much real
vintage/memorial apparel vs. CDs/vinyl/modern fast-fashion tees).

## Tier 1 — usable right now, NO environment change needed

These read cleanly and their image host is **already on our allowlist**, so sprites pack
and rows survive the build. Biggest immediate win.

| Market | Country | Image host (allowlisted) | Notes |
|---|---|---|---|
| **Kleinanzeigen** | DE | `img.kleinanzeigen.de` ✅ | Reads; Alexandria provider `kleinanzeigen-de` available for typed records. Germany's biggest classifieds. |
| **Marktplaats** | NL | `images.marktplaats.com` ✅ | Reads; provider `marktplaats-nl`. 73 links/listing hrefs exposed. |
| **2dehands** | BE | `images.2dehands.com` ✅ | Same eBay-Benelux engine as Marktplaats (not separately re-tested, very high confidence). |
| **Leboncoin** | FR | `img.leboncoin.fr` ✅ | Reads; ~7k "nirvana" hits. Images inline. ⚠️ listing hrefs NOT in link list — need the `leboncoin-fr` Alexandria provider (free discovery, billed exec) or a per-listing scrape to get the URL. |
| **Subito** | IT | `images.sbito.it` ✅ | Reads; images present. hrefs thin — same per-listing caveat as Leboncoin. |
| **WyCo Vintage** | US (ships intl) | `cdn.shopify.com` ✅ | **Specialist vintage band-tee store.** 563 "nirvana" hits incl. multiple *1994 / 1990s Kurt Cobain Memorial* shirts, Incesticide, Vestibule, Sub Pop. Shopify → product URLs `/products/<handle>`, images on allowlisted Shopify CDN. Needs collection/per-product scrape (search page is JS-lazy), but best *fit* of anything found. |

**Apparel filtering caveat:** a bare "nirvana" query on the general classifieds (Kleinanzeigen,
Leboncoin, Marktplaats, Subito, 2dehands) is mostly CDs/vinyl/books. Must filter to apparel
with local terms — DE `t-shirt/shirt/pullover`, FR `t-shirt/chemise/sweat`, IT `maglietta/felpa`,
NL `shirt/trui` — plus the memorial terms (`1967 1994`, `memorial`, `bootleg`, `in utero`, `nevermind`).

## Tier 2 — readable + hrefs exposed, but image host NOT yet allowlisted

Good content and we can parse them, but every row would be **dropped at build** until the
image CDN is allowlisted (an environment network change — needs Ash's OK). Ranked by value.

| Market | Country | Image host (needs allowlist) | Why it's worth it |
|---|---|---|---|
| **Enjoei** | BR | `photos.enjoei.com.br` / Enjoei CDN | Reads great; listing hrefs + titles exposed. Huge Nirvana apparel volume (camisetas, moletom, cropped, In Utero). Brazil = big grunge-tee secondhand market. |
| **Willhaben** | AT | `cache.willhaben.at` | 687 "nirvana" hits; JSON-LD gives hrefs+titles. Austria's biggest marketplace. Has a native agent search API. |
| **Fril / Rakuma** | JP | `img.fril.jp` | Reads; 5,000+ items, item hrefs exposed (`item.fril.jp/...`). Japan had heavy 90s Nirvana bootleg printing → strong for rare graphics. Japanese titles (translate). |
| **Tradera** | SE | Tradera CDN | Reads (80 links); provider `tradera-com`. Images lazy-loaded — would need per-listing scrape + allowlist. |
| **Gumtree** | UK | `img.gumtree.com` | Reads best of all (titles+prices+hrefs+JSON-LD inline). But "nirvana shirt" was almost all *modern* H&M/Pull&Bear repro tees — low vintage fit. Only worth allowlisting if we want UK coverage cheaply. |
| **Grailed** | US/intl | `media-assets.grailed.com` | (from earlier recon) Best single NEW source for Kurt memorial — ~170 memorial listings, ~125 black / ~28 white. Images lazy + not allowlisted. **Decision already pending with Ash.** |

## Tier 3 — not usable

| Market | Verdict |
|---|---|
| **Allegro** (PL) | Blocked — all scrape engines failed (bot wall). |
| **Whatnot** | No static search page (404); livestream-auction app, needs real browser + login. |
| **Defunkd** | Not a marketplace — it's a vintage-tee authentication *blog/archive*. Useful as a reference for spotting fakes, not for buyable listings. |

## Recommendation

1. **Add now, zero cost, zero config:** Kleinanzeigen, Marktplaats, 2dehands, Leboncoin,
   Subito (general EU classifieds) + **WyCo Vintage** (specialist, richest memorial fit). All
   image hosts already allowlisted.
2. **One env allowlist change unlocks a lot:** add `photos.enjoei.com.br`, `cache.willhaben.at`,
   `img.fril.jp` (and, per the still-open decision, `media-assets.grailed.com` + `img.gumtree.com`).
   Then Enjoei/Willhaben/Rakuma/Grailed all become build-able with photos.
3. Skip Allegro, Whatnot, Defunkd for automated gathering.
