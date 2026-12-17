"""Sade clothing posted in the last 7 days (Vinted all 9 countries by listing id; Depop, Poshmark, Mercari newest-first
pages; Leboncoin, Kleinanzeigen, Subito, Marktplaats, 2dehands). data/crawl31.

Usage: python -m inventory_finder.sade_week   Output: output/sade_week/
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .art_vu_warhol_all import clothing
from .newest_sort import add_new, patch_page, vid

OUT = Path("output/sade_week")
CUT7 = 11160000000          # Vinted listing id around Dec 10, 2026 (ids grow ~12M a day)
BANDS = [("Sade", r"\bsade\b|sade adu|sweetest taboo|smooth operator|love deluxe|diamond life|lovers rock|"
                  r"promise tour|stronger than pride|soldier of love")]
NOT_SADE = re.compile(r"carla sade|marquis de sade|de sade|bolso|back ?pack|von furstenberg|\bdvf\b|"
                      r"grove press|\bbook\b|paperback", re.I)
SUB = ("Sade (and Sade Adu, the album and song names) clothing listed in the last 7 days: __N__ listings. Vinted on all "
       "9 country sites, kept only if its listing number is from Dec 10 or later; Depop, Poshmark and Mercari US newest-first "
       "pages (these sites don't show the date, so a few may be a little older); Leboncoin, Kleinanzeigen, Subito, "
       "Marktplaats and 2dehands. Vinted's search is fuzzy, so only titles naming Sade are kept. Sort by newest, "
       "highest or lowest price. Prices are the seller's price in USD before fees. Tap a photo to open the listing.")


def rows():
    R.NEW = sorted(glob.glob("data/crawl31/*.txt")); R.OLD = []
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = [r for r in R.rows() if (r["src"] != "Vinted" or vid(r["url"]) >= CUT7) and not NOT_SADE.search(r["title"])]
    return add_new(d, R.NEW)


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Sade: last 7 days", "Sade: listed in the last 7 days, every country", SUB.replace("__N__", f"{n:,}"),
           prefix="sd")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", R.LS, R.SP, R.OVER, R.UNDER, "Sade"]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have and k != "Sade"]) + page[m.end(1):]
    (OUT / "index.html").write_text(patch_page(page))
    return d


if __name__ == "__main__":
    d = main()
    u = {r["url"]: r for r in d}
    print(len(u), Counter(r["src"] for r in u.values()).most_common())
    for r in sorted(u.values(), key=lambda r: r["new"])[:40]: print(r["src"][:8], int(r["usd"]), r["title"][:80])
