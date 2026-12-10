"""Last-24-hours listings for Nirvana / Kurt Cobain, Red Hot Chili Peppers, Soundgarden, the other grunge bands,
Sub Pop, Sonic Youth and the Melvins, from every Vinted country site, Depop US, Poshmark US and eBay (US and UK).

Each term was searched newest-first. How "last 24 hours" is decided per site:
  Vinted: item ids rise over time; a listing is kept when its id is above the highest id seen on any page fetched at
          least 24 hours before this crawl (data/crawl8/cutoff.json, written by the planner).
  eBay:   the results say "Listed 3h ago"; kept when under 24 hours.
  Poshmark: listing ids are MongoDB ObjectIds whose first 8 hex digits are the creation time; kept when under 24h.
  Depop shows no listing date: its newest-first results are kept when no earlier page showed them.
All prices; nothing is dropped for looking modern.

Usage: python -m inventory_finder.fresh24 [--dry]
Input: data/crawl8/. Output: output/fresh24/index.html + photos/.
"""
import glob
import json
import re
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F
from .bands90s_hunt import NOT_TOP

OUT = Path("output/fresh24")
FILES = glob.glob("data/crawl8/*.txt")
CUT = Path("data/crawl8/cutoff.json")
TODAY = date.today()


def crawl_time():
    """When the crawl ran (latest fetch, from the tool-result file names' epoch ms): the 24h windows end here."""
    ms = [int(m.group(1)) for f in FILES if (m := re.search(r"-(\d{13})-", f))]
    return max(ms) / 1000 if ms else time.time()
GRUNGE = [
    ("Alice In Chains", r"alice ?in ?chains|layne staley|jar of flies|facelift"),
    ("Pearl Jam", r"pearl ?jam|eddie vedder|vitalogy"),
    ("Mudhoney", r"mudhoney"),
    ("Stone Temple Pilots", r"stone ?temple ?pilots|\bstp\b|scott weiland"),
    ("Screaming Trees", r"screaming trees"),
    ("Mother Love Bone", r"mother love bone|andrew wood"),
    ("Temple of the Dog", r"temple of the dog"),
    ("Hole", r"courtney love"),
    ("L7", r"\bl-?7\b"),
    ("Babes in Toyland", r"babes in toyland"),
    ("Mad Season", r"mad season"),
    ("Silverchair", r"silverchair"),
    ("Tad", r"\btad\b(?=.*\b(sub ?pop|band|tour|8-way|god'?s balls|salt lick)\b)"),
    ("Green River", r"green river\b(?=.*\b(band|sub ?pop|tour|grunge)\b)"),
    ("grunge", r"\bgrunge\b.*\b(band|tour|concert)\b|\b(band|tour|concert)\b.*\bgrunge\b"),
]
TABS = [
    ("Red Hot Chili Peppers", r"red ?hot ?chil+i|\brhcp\b|chili peppers|blood ?sugar ?sex"),
    ("Soundgarden", r"sound ?garden|chris cornell|badmotorfinger|superunknown"),
    ("Sub Pop", r"sub ?pop"),
    ("Sonic Youth", r"sonic ?youth|thurston moore|kim gordon|goo\b.*sonic"),
    ("Melvins", r"melvins|buzz osborne|king buzzo"),
]
TAB_RE = [(n, re.compile(p, re.I)) for n, p in TABS]
GRUNGE_RE = [(n, re.compile(p, re.I)) for n, p in GRUNGE]


def bands_of(title, brand):
    out = [n for n in F.bands_of(title, brand) if n in ("Nirvana", "Kurt Cobain")]
    out += [n for n, p in TAB_RE if p.search(title) or (brand and p.search(brand) and n != "Melvins")]
    g = [n for n, p in GRUNGE_RE if p.search(title)]
    if "Hole" in A.bands_of(title, brand) and "Hole" not in g:
        g.append("Hole")
    if g:
        out.append("Other grunge bands")
    return out, g


def ebay(files):
    """eBay newly-listed results (clothing category) listed in the last 24 hours ("Listed 3h ago")."""
    from datetime import datetime, timezone
    from .ebay_html import age_hours, cards
    now = datetime.fromtimestamp(crawl_time(), timezone.utc).replace(tzinfo=None)
    for r in A.results(files):
        if "ebay." not in r.get("url", ""):
            continue
        for c in cards(r):
            age = age_hours(c["listed"], now)
            if not c["price"] or age is None or age >= 24:
                continue
            uk = c["cur"] == "£"
            yield {"title": c["title"], "brand": "", "size": "", "condition": c["cond"],
                   "usd": round(c["price"] / A.RATE["£"]) if uk else round(c["price"]),
                   "local": f"£{c['price']:g}" if uk else "", "image": c["image"],
                   "src": "eBay UK" if uk else "eBay US",
                   "where": f"eBay {'UK' if uk else 'US'} · {c['listed']}"
                            + (f" · {c['bids']}" if c["bids"] else "") + (f" · {c['where']}" if c["where"] else ""),
                   "url": c["url"]}


def rows():
    cut = json.loads(CUT.read_text())["id"]
    old = A.shown_before(skip=OUT)
    out, seen = [], set()
    gens = [(A.vinted, FILES), (A.depop, FILES), (A.poshmark, FILES), (ebay, FILES)]
    for gen, files in gens:
        for r in gen(files):
            alt = r.pop("alt", "")
            text = f"{r['title']} {alt}"
            if r["url"] in seen or r["usd"] > 50000 or A.junk(text, r["brand"]) or NOT_TOP.search(text):
                continue
            seen.add(r["url"])
            lid = A.listing_id(r["url"])
            if r["src"] == "Vinted":
                if int(lid) <= cut:
                    continue
                r["where"] = "NEW in the last 24h · " + r["where"]
            elif r["src"].startswith("Poshmark"):
                # Poshmark listing ids are MongoDB ObjectIds: the first 8 hex digits are the creation time
                oid = re.search(r"([0-9a-f]{24})$", r["url"])
                if not oid or crawl_time() - int(oid.group(1)[:8], 16) > 86400:
                    continue
                r["where"] = "NEW in the last 24h · " + r["where"]
            elif r["src"] == "Depop":
                if lid in old:
                    continue
                r["where"] = "Newest on the site, not on any earlier page (no date shown) · " + r["where"]
            bands, grunge = bands_of(r["title"], r["brand"])
            if not bands:
                continue
            level, notes = A.notes_for(r["title"], r["brand"])
            if F.LONG.search(text) and "long sleeve" not in notes:
                notes[0] = "long sleeve"
            if grunge:
                notes = notes + [" / ".join(grunge)]
            for band in dict.fromkeys(bands):
                out.append({**r, "kind": band, "level": level, "notes": notes})
            if notes[0] == "long sleeve":
                out.append({**r, "kind": "Long sleeves (all bands)", "level": level,
                            "notes": notes + [" / ".join(dict.fromkeys(bands))]})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Listings from the last 24 hours for Nirvana / Kurt Cobain, Red Hot Chili Peppers, Soundgarden, Sub Pop, Sonic "
       "Youth, the Melvins and the other grunge bands (Alice in Chains, Pearl Jam, Mudhoney, Stone Temple Pilots, "
       "Screaming Trees, Mother Love Bone, Temple of the Dog, Hole, L7, Babes in Toyland, Mad Season, Silverchair, "
       "Tad, Green River), every price, read __WHEN__. Sources: Vinted on all of its country sites, Depop US, "
       "Poshmark US and eBay US and UK, each searched newest first. <b>Vinted</b>, <b>Poshmark</b> and <b>eBay</b> "
       "listings are dated (Vinted by item number against a crawl from 24 hours earlier, Poshmark by the time inside "
       "its listing number, eBay by its \"listed 3h ago\"). <b>Depop</b> shows no dates, so its newest results that "
       "weren't on any page I sent you before are included and marked. Nothing is left out for looking modern; you "
       "decide. <b>Long sleeves (all bands)</b> collects every long sleeve in one tab; the grunge band is named on "
       "each card in the Other grunge bands tab. The line under each listing gives the garment and any 90s sign: "
       "<b style=\"color:var(--strong)\">strong</b>, <b style=\"color:var(--maybe)\">possible</b>, or <i>looks "
       "modern</i>. Prices are the seller's price in USD before fees. Tap a photo to open the listing.__EXTRA__")


EXTRA = ("<br><b>eBay is partial:</b> eBay started blocking the reader after the first few searches, so eBay here covers "
         "Nirvana (newest 60 in clothing plus the newest across all of eBay), Kurt Cobain, Red Hot Chili Peppers (US), "
         "Soundgarden and Sub Pop (US) only. Vinted, Poshmark and Depop are complete for every band.")   # "" when complete


def main(when="Dec 10, 2026"):
    return F.main(rows(), OUT, "Last 24 Hours: Grunge", "Last 24 hours: Nirvana, Chili Peppers, Soundgarden, "
                  "grunge, Sub Pop, Sonic Youth, Melvins", SUB.replace("__WHEN__", when).replace("__EXTRA__", EXTRA), prefix="h")


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    print(len(d), len({r["url"] for r in d}), Counter(r["level"] for r in d), Counter(r["src"] for r in d))
    print(Counter(r["kind"] for r in d).most_common())


def vinted_abroad(when):
    """The Vinted-only rerun (every country site except the US one): data/crawl9 -> output/fresh24_vinted.
    Its cutoff.json is interpolated between two earlier crawls' newest item ids, since no crawl ran exactly 24h before."""
    global FILES, CUT, OUT
    FILES, CUT, OUT = glob.glob("data/crawl9/*.txt"), Path("data/crawl9/cutoff.json"), Path("output/fresh24_vinted")
    sub = (SUB.replace("__WHEN__", when).replace("__EXTRA__", "")
           .replace("Sources: Vinted on all of its country sites, Depop US, Poshmark US and eBay US and UK, each searched "
                    "newest first.", "Source: Vinted only, every country site except the US one (Germany, Czechia, "
                    "Denmark, Portugal, Ireland, Greece, Australia and the UK sites, which together cover all of "
                    "Vinted's European countries), searched newest first."))
    return F.main(rows(), OUT, "Last 24 Hours: Vinted Abroad", "Last 24 hours on Vinted outside the US: Nirvana, "
                  "Chili Peppers, Soundgarden, grunge, Sub Pop, Sonic Youth, Melvins", sub, prefix="v")
