"""Nirvana (with Kurt Cobain and Sub Pop), Soundgarden, Hole and Sade clothing from every marketplace page saved so far,
at any price, on one page with a tab per band.

Sources (all saved through TinyFish fetch_content, free allowance, Dec 4-6 2026; nothing new is fetched here):
  Vinted: every Vinted country site (the 9 site groups cover all of them), data/vinted/** and data/crawl2/
  Depop US: data/depop/ and data/crawl2/
  Poshmark US and Canada: data/crawl2/
  Vintage shop websites (Shopify catalogues): data/shops/, vintage shops only (VINTAGE_SHOPS)
Nothing is dropped for looking modern or reprinted: each listing gets the 90s label from vinted_nirvana2.label and the
buyer decides. Only things that aren't clothing, or aren't the band (a "Nirvana" brand bag, a YSL "Sade" bag), are dropped.

Usage: python -m inventory_finder.bands_all_page [--dry]
Output: output/bands_all/index.html + photos/.
"""
import glob
import html
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from . import vinted_nirvana2 as V
from .depop_parse import cards as depop_cards
from .nirvana_designs_page import NOT as NIRV_NOT
from .shops import products as shop_products
from . import sprites
from .sprites import build as build_sprites
from .vinted_bands import BANDS, KIND, NOT_APPAREL, TAG_GONE
from .vinted_nirvana import BAD_BRAND, BAD_WORD
from .vinted_parse import parse as vinted_parse
from .vinted_sade import NOT_SADE

OUT = Path("output/bands_all")
TABS = ["Nirvana", "Soundgarden", "Hole", "Sade"]
GROUPS = {**V.GROUPS, "co.uk": ["co.uk"], "com": ["com"]}
NAMES = {**V.NAMES, "co.uk": "UK", "com": "USA"}
RATE = {**V.RATE, "£": .75, "$": 1.0}
CAD = 1.39       # C$ per US$, Dec 2026 (approximate), for Poshmark Canada
SHIP = {"co.uk": "UK site: ships within the UK", "com": "US site: ships within the US",
        "com.au": "Australia: can ship to a UK address"}
VINTAGE_SHOPS = {
    "wycovintage.com": "Wyco Vintage", "justinreed.com": "Justin Reed", "theretrorecovery.com": "The Retro Recovery",
    "keepitclassiclv.com": "Keep It Classic LV", "officialvintage.com": "Official Vintage", "reedvtg.com": "Reed VTG",
    "driftingthreads.com": "Drifting Threads", "vintagerareusa.com": "Vintage Rare USA",
    "blackshagvintage.com": "Black Shag Vintage", "timetowastevintage.com": "Time to Waste Vintage",
    "thecaptainsvintage.com": "The Captain's Vintage", "twovaultvintage.com": "Two Vault Vintage",
    "barnowlseattle.com": "Barn Owl Vintage", "barnowlballard.com": "Barn Owl Ballard",
    "garmentdistrictvintage.com": "Garment District Vintage", "unsoundrags.com": "Unsound Rags",
    "prettyillvintage.com": "Pretty Ill Vintage", "shop.intivintage.com": "Inti Vintage", "ypcollective.com": "YP Collective",
    "foulmannered.com": "Foul Mannered"}

NIRVANA = re.compile(r"nirvana|cobain|kobain|sub ?pop", re.I)
SOUNDGARDEN = re.compile(BANDS["Soundgarden"][0], re.I)
SOUNDGARDEN_OWN = re.compile(BANDS["Soundgarden"][1], re.I)
HOLE = re.compile(r"courtney love|live through this|celebrity skin|pretty on the inside|doll parts|miss world|"
                  r"\bhole\W{1,3}(band|tour|concert|rock|grunge|live|t-?shirt|tee|shirt|long ?sleeve|ls\b|vintage)|"
                  r"(band|vintage|vtg|90s|1990s|199\d|rare|original|grunge)\W{1,3}hole\b(?!\W+(in|on|at|near|by|under|small)\b)|"
                  r"^hole\b(?!\W+(in|on|at|near|by)\b)", re.I)
SADE = re.compile(r"\bsade\b", re.I)
# the band words that should be ignored when they are only flaws ("small hole") or other uses of the word
NOT_BAND = {"Nirvana": re.compile(NIRV_NOT.pattern + r"|nirvana (by|bag|perfume|scent|candle)|manic nirvana", re.I)}
KEEP = re.compile(r"\b(signed|autograph\w*|photo)\b", re.I)   # NOT_APPAREL words that also appear in shirt titles


def bands_of(title, brand=""):
    out = []
    if NIRVANA.search(title) and not NOT_BAND["Nirvana"].search(f"{title} {brand}"):
        out.append("Nirvana")
    if SOUNDGARDEN.search(title) or (SOUNDGARDEN.search(brand or "") and SOUNDGARDEN_OWN.search(title)):
        out.append("Soundgarden")
    if HOLE.search(title) and not (re.search(r"\bthe hole\b|black hole|outta", title, re.I)
                                   and not re.search(r"courtney|live through|celebrity skin", title, re.I)):
        out.append("Hole")
    if SADE.search(title) and not NOT_SADE.search(f"{title} {brand}"):
        out.append("Sade")
    return out


def junk(title, brand=""):
    t = KEEP.sub(" ", title)
    return bool(NOT_APPAREL.search(t) or BAD_WORD.search(t) or BAD_BRAND.search(brand or ""))


from .grail_cues import cues as grail_cues


def notes_for(title, brand, extra=()):
    level, ev, tag = V.label(title, brand)
    notes = [next(k for k, p in KIND if re.search(p, title, re.I))]
    notes += ev + ([f"{tag} tag"] if tag and f"{tag} tag".lower() not in " ".join(ev).lower() else [])
    for word, note in ((r"bootleg", "bootleg"), (r"cobain|kobain", "Kurt Cobain"), (r"sub ?pop", "Sub Pop"),
                       (r"courtney", "Courtney Love"), (r"mtv|unplugged", "MTV Unplugged")):
        if re.search(word, title, re.I) and note not in notes:
            notes.append(note)
    if TAG_GONE.search(title):
        notes.append("tag removed")
    low = " ".join(notes).lower()
    notes += [f"grail cue: {c}" for c in grail_cues(title) if c.split(" tag")[0].lower() not in low]
    return level, notes + list(extra)


def results(files):
    for f in files:
        try:
            d = json.load(open(f))
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(d, dict):
            yield from d.get("results", [])


def vinted(files=None):
    items, sites = {}, defaultdict(set)
    files = files or glob.glob("data/vinted/**/*.json", recursive=True) + glob.glob("data/vinted/**/*.txt", recursive=True) + \
        glob.glob("data/crawl2/*.txt")
    for r in results(files):
        m = re.search(r"vinted\.([a-z.]+)/(catalog|vetements|kleidung)", r.get("url", ""))
        if not m or m.group(1) not in GROUPS or not r.get("text"):
            continue
        for iid, it in vinted_parse(r["text"], m.group(1)).items():
            sites[iid].add(m.group(1))
            items.setdefault(iid, it)
    for iid, x in items.items():
        if not x["price"] or x["currency"] not in RATE:
            continue
        s = sorted(sites[iid], key=lambda g: list(GROUPS).index(g))
        countries = sorted({c for g in s for c in GROUPS[g]}, key=lambda c: NAMES[c])
        yield {"title": x["title"], "brand": x["brand"], "size": x["size"], "condition": x["condition"],
               "usd": round(x["price"] / RATE[x["currency"]]), "local": f"{x['price']:g} {x['currency']}",
               "image": x["image"], "src": "Vinted",
               "where": f"Vinted · {SHIP.get(s[0], 'EU: ships within the EU')} · Seen in {', '.join(NAMES[c] for c in countries)}",
               "url": f"https://www.vinted.{s[0]}{x['path']}"}


def depop(files=None):
    seen = set()
    files = files or glob.glob("data/depop/*.json") + glob.glob("data/depop/*.txt") + glob.glob("data/crawl2/*.txt")
    for r in results(files):
        if "depop.com/search/" not in r.get("url", ""):
            continue
        for c in depop_cards(r.get("text") or ""):
            if c["url"] in seen or not c["price"]:
                continue
            seen.add(c["url"])
            title = " ".join(c["slug"].split("-")[1:-1])      # slug minus seller handle and hash suffix
            yield {"title": title, "brand": c["text"][0] if c["text"] else "", "size": c["text"][1] if len(c["text"]) > 1 else "",
                   "condition": "", "usd": round(c["price"]), "local": f"was ${c['orig']:g}" if c["orig"] else "",
                   "image": c["image"], "src": "Depop", "where": "Depop US · ships within the US", "url": c["url"],
                   "alt": c["alt"]}


POSH_TILE = re.compile(r'<div class="tile-grid-redesign p--t')


def poshmark(files=None):
    seen = set()
    for r in results(files or glob.glob("data/crawl2/*.txt")):
        u = r.get("url", "")
        if "poshmark." not in u:
            continue
        ca = "poshmark.ca" in u
        for t in POSH_TILE.split(r.get("text") or "")[1:]:
            href = re.search(r'href="(/listing/[^"]+)"', t)
            title = re.search(r'tile-grid-redesign__title">([^<]+)<', t)
            price = re.search(r'price-current">\s*C?\$([\d,]+)', t)
            if not (href and title and price) or href.group(1) in seen:
                continue
            seen.add(href.group(1))
            img = re.search(r'<img alt="[^"]*" class="[^"]*" src="([^"]+)"', t) or \
                re.search(r'<img [^>]*data-src="(https://di2ponv0v5otw[^"]+)"', t)   # lazy-loaded tiles
            size = re.search(r'tile-grid-redesign__size">([^<]+)<', t)
            p = float(price.group(1).replace(",", ""))
            nwt = re.search(r'aria-label="(NWT|Boutique)"', t)
            yield {"title": html.unescape(title.group(1)).strip(), "brand": "", "size": size.group(1).strip() if size else "",
                   "condition": "new with tags" if nwt and nwt.group(1) == "NWT" else "",
                   "usd": round(p / CAD) if ca else round(p), "local": f"C${p:g}" if ca else "",
                   "image": img.group(1) if img else "", "src": "Poshmark Canada" if ca else "Poshmark US",
                   "where": "Poshmark Canada · ships within Canada" if ca else "Poshmark US · ships within the US",
                   "url": f"https://poshmark.{'ca' if ca else 'com'}{href.group(1)}"}


def shops():
    for host, p in shop_products():
        name = VINTAGE_SHOPS.get(host)
        variants = p.get("variants") or []
        if not name or not variants or not any(v.get("available") for v in variants):
            continue
        try:
            price = float(variants[0]["price"])
        except (KeyError, TypeError, ValueError):
            continue
        size = ", ".join(v["title"] for v in variants if v.get("available") and v.get("title") != "Default Title")
        imgs = p.get("images") or []
        yield {"title": p["title"], "brand": "", "size": size[:40], "condition": "", "usd": round(price), "local": "",
               "image": imgs[0]["src"] if imgs else "", "src": "Vintage shop sites",
               "where": f"{name} ({host}) · vintage shop website", "url": f"https://{host}/products/{p['handle']}"}


def shown_before(skip=OUT):
    """Vinted item ids and Depop product slugs on every page built before this one (output/*)."""
    ids = set()
    for f in glob.glob("output/**/*.html", recursive=True):
        if not f.startswith(str(skip)):
            t = open(f, errors="ignore").read()
            ids |= set(re.findall(r"vinted\.[a-z.]+\\?/items\\?/(\d+)", t))
            ids |= set(re.findall(r"depop\.com\\?/products\\?/([^\"\\/]+)", t))
    return ids


def listing_id(url):
    m = re.search(r"vinted\.[a-z.]+/items/(\d+)|depop\.com/products/([^/]+)", url)
    return m and (m.group(1) or m.group(2))


def rows(new_only=False):
    out = []
    old = shown_before() if new_only else set()
    for gen in (vinted, depop, poshmark, shops):
        for r in gen():
            if listing_id(r["url"]) in old or junk(f"{r['title']} {r.pop('alt', '')}", r["brand"]):
                continue
            level, notes = notes_for(r["title"], r["brand"])
            for band in bands_of(r["title"], r["brand"]):     # a listing naming two of the bands shows in both tabs
                out.append({**r, "kind": band, "level": level, "notes": notes})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Nirvana (with Kurt Cobain and Sub Pop), Soundgarden, Hole and Sade clothing at any price from every listing "
       "page saved so far: Vinted on all of its country sites, Depop US, Poshmark US and Canada, and the vintage "
       "shop websites (Shopify shops, only items still in stock). Read Dec 4–6, 2026. Nothing is left out for looking "
       "modern, reprinted or fake; only things that aren't clothing, or aren't the band, are removed. Use the tabs for "
       "the band, the menus to narrow the era or site, and the search box for a word, a size or a country. The line "
       "under each listing gives the garment and any 90s sign in the title or tag: <b style=\"color:var(--strong)\">"
       "strong</b> (vintage 90s, single stitch, Giant / Brockum / Screen Stars / Winterland tag, made in USA), <b "
       "style=\"color:var(--maybe)\">possible</b> (a 199x date, memorial / 1994, bootleg wording), or <i>looks "
       "modern</i>. Prices are the seller's price in USD before fees (Vinted £ at 0.75, € at 0.93, Poshmark Canada "
       "C$ at 1.39). Grailed isn't here: its search pages only load in a real browser. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL = 120    # ~15k photos: smaller cells keep the published sheets under the size limit
    build_sprites(data, OUT / "photos", prefix="b")
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    for r in data:
        r.pop("image", None)
    page = Path(__file__).with_name("list_page.html").read_text()
    page = (page.replace("__TITLE__", "Grunge Band Listings").replace("__HEAD__", json.dumps("Nirvana, Soundgarden, Hole and Sade: every marketplace"))
            .replace("__SUB__", json.dumps(SUB)).replace("__KINDS__", json.dumps(["all", *TABS]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    print(len(d), Counter(r["kind"] for r in d), Counter(r["src"] for r in d), Counter(r["level"] for r in d))
    print(sum(1 for r in d if r.get("sprite")), "with photos")
