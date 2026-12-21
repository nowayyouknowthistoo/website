"""Nirvana / Kurt Cobain full rerun, Dec 21-22: every site that answers automated fetches (data/crawl40):
Vinted 9 country sites (several pages deep for "nirvana" and "kurt cobain", plus long sleeve, Nevermind, In Utero,
smiley, vintage, 1992/1993, Bleach, Incesticide and more), Depop, Poshmark and Mercari US (newest and best match),
Kleinanzeigen, Subito, Marktplaats and 2dehands. Etsy, Vestiaire, Leboncoin and eBay block automated fetches; Grailed
returns no listings. Every listing found is shown; ones not on any earlier page get a "Not on earlier pages" tab.

Usage: python -m inventory_finder.nirvana_full_dec21   Output: output/nirvana_full_dec21/
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from . import grunge_deep_new as G
from .art_vu_warhol_all import clothing
from .newest_sort import add_new, patch_page, collapse

OUT = Path("output/nirvana_full_dec21")
SEEN = "data/seen/all_pages_dec21c.json"
NEW = sorted(glob.glob("data/crawl40/*.txt"))
NV = r"(?=.*(nirvana|cobain|kobain))"
FRESH = "Not on earlier pages"
BANDS = [
    ("Nirvana", dict(G.BANDS)["Nirvana"]),
    ("Kurt Cobain", r"cobain|kobain"),
    ("Nevermind", NV + r".*(nevermind|smells like teen|baby.{0,12}(dollar|swim|pool))"),
    ("In Utero", NV + r".*(in utero|heart.?shaped box|angel|wings)"),
    ("Smiley", NV + r".*(smiley|smile|happy face|\bxx\b)"),
    ("Bleach / Incesticide / Sub Pop", NV + r".*(bleach|incesticide|sub ?pop|loser)"),
    ("Tour / dated", NV + r".*(tour|19[89]\d|concert|live)"),
    ("Memorial", NV + r".*(memorial|1967.?1994|r\.?i\.?p\b|in memory)"),
]
JUNK = re.compile(G.JUNK.pattern + r"|yoga|perfume|parfum|incense|nirvana (bikes?|organics|spa|beauty)|cycling|"
                  r"essential oil|candle|bedding|duvet|curtain|athleta|narwhal|nirvana norway|fourrure|\bfur\b|skafander|polaire|"
                  r"\bski\b|parkas?\b|manteaux?\b|\b2 ?cd\b|przypink|soundboard|pranayama", re.I)
SUB = ("Nirvana and Kurt Cobain full rerun, Dec 21: __N__ listings from Vinted (9 country sites, several pages deep, plus "
       "long sleeve, Nevermind, In Utero, smiley, vintage, 1992, 1993, Bleach and Incesticide searches), Depop, Poshmark "
       "and Mercari US (newest and best match), and Kleinanzeigen, Subito, Marktplaats, 2dehands and a few from Leboncoin. __F__ of them were "
       "not on any earlier page: see the \u201cNot on earlier pages\u201d tab. Nothing taken out for looking modern or "
       "fake. Matching is on the title, so check the photos. Sort by newest, highest or lowest price. Prices are the "
       "seller's price in USD before fees. Tap a photo to open the listing.")


def norm(u):
    return re.sub(r"[?#].*$", "", u).rstrip("/").replace("://m.", "://www.")


def rows():
    R.NEW, R.OLD = NEW, []
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = [r for r in R.rows() if not JUNK.search(r["title"]) and not any("earlier crawl" in n for n in r["notes"])]
    names = {n for n, _ in BANDS}
    keep = {r["url"] for r in d if r["kind"] in names}
    d = [r for r in d if r["url"] in keep]
    seen = {norm(u) for u in json.load(open(SEEN))}
    first = {}
    for r in d:
        first.setdefault(r["url"], r)
    d += [dict(r, kind=FRESH) for u, r in first.items() if norm(u) not in seen]
    return add_new(d, NEW, NEW)


def main():
    d = rows()
    n = len({r["url"] for r in d})
    f = len({r["url"] for r in d if r["kind"] == FRESH})
    F.main(d, OUT, "Nirvana full rerun", "Nirvana and Kurt Cobain: every site, every listing",
           SUB.replace("__N__", f"{n:,}").replace("__F__", f"{f:,}"), prefix="nf")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", FRESH] + [b for b, _ in BANDS] + [R.LS, R.SP, R.OVER, R.UNDER]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    (OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    d = main()
    u = {r["url"]: r for r in d}
    print("TOTAL", len(u))
    print(Counter(r["kind"] for r in d).most_common())
    print(Counter(r["src"] for r in u.values()).most_common())
