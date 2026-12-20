"""Only the Sade / Sundays / Catherine Wheel / Hole / Cranberries / Ride / Slowdive listings that were NOT on any earlier
page (data/seen/all_pages_dec19.json holds every listing URL shown on a page before the deep search).

Usage: python -m inventory_finder.seven_bands_new   Output: output/seven_bands_new/
"""
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from . import seven_bands_alltime as S
from .newest_sort import patch_page, collapse

OUT = Path("output/seven_bands_new")
SEEN = "data/seen/all_pages_dec19.json"
SUB = ("Sade, The Sundays, Catherine Wheel, Hole / Courtney Love, The Cranberries, Ride and Slowdive: __N__ listings "
       "that were not on any earlier page. Found by the deeper search on Dec 19-20: Vinted (9 country sites, more pages and "
       "album / tour names), Poshmark US and Canada (several pages per search), Depop and Mercari US with extra words "
       "(tee, vintage, hoodie, sweatshirt, long sleeve, album names). Nothing taken out for looking modern or fake. "
       "Matching is on the title, so check the photos. Sort by newest, highest or lowest price. Prices are the seller's "
       "price in USD before fees. Tap a photo to open the listing.")


def norm(u):
    return re.sub(r"[?#].*$", "", u).rstrip("/").replace("://m.", "://www.")


def main():
    seen = {norm(u) for u in json.load(open(SEEN))}
    d = [r for r in S.rows() if norm(r["url"]) not in seen]
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Seven bands: new finds", "New: Sade, Sundays, Catherine Wheel, Hole, Cranberries, Ride, Slowdive",
           SUB.replace("__N__", f"{n:,}"), prefix="sn")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all"] + [b for b, _ in S.BANDS] + [R.LS, R.SP, R.OVER, R.UNDER]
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
    print(Counter(r.get("level") for r in u.values()).most_common())
