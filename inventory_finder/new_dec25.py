"""New listings, Dec 25 (last 24 hours): Nirvana / Kurt Cobain, Red Hot Chili Peppers, Smashing Pumpkins, Soundgarden.
Newest pages (data/crawl46), only listings not on any earlier page (data/seen/all_pages_dec25.json). Titles matching a
rare design from data/knowledge/*_designs.json are noted and get their own tab; nothing is removed for it.

Usage: python -m inventory_finder.new_dec25   Output: output/new_dec25/
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import new_dec24 as N
from . import full_hunt as F
from .newest_sort import patch_page, collapse

N.OUT = Path("output/new_dec25")
N.SEEN = "data/seen/all_pages_dec25.json"
N.NEW = sorted(glob.glob("data/crawl46/*.txt"))
N.BANDS = [(n, p) for n, p in N.BANDS if n in ("Nirvana", "Red Hot Chili Peppers", "Smashing Pumpkins", "Soundgarden")]
RARE = "Rare design match (check photo)"
SUB = ("Newest listings from the last day (Dec 25) on Vinted, Depop, Poshmark (US and Canada) and Mercari US for Nirvana / "
       "Kurt Cobain, Red Hot Chili Peppers, Smashing Pumpkins and Soundgarden: __N__ listings that were not on any earlier "
       "page of yours. Sites do not all show the posting time, so a few may be older listings not collected before. "
       "Nothing taken out for looking modern or fake. 'Rare design match' only means the title matches a design from your "
       "collector notes, so check the photos. Prices are the seller's price in USD before fees. Tap a photo to open it.")


def designs():
    out = []
    for f in ("data/knowledge/nirvana_designs.json", "data/knowledge/grunge_rare_designs.json"):
        d = json.load(open(f))
        for x in d if isinstance(d, list) else d["designs"]:
            if x.get("rare", True):
                out.append((x["name"], re.compile(x["match"], re.I)))
    return out


def main():
    d = N.rows()
    n = len({r["url"] for r in d})
    rules, extra = designs(), []
    for r in d:
        t = r["title"]
        old = re.search(r"vintage|\bvtg\b|\b9\d'?s\b|\b(19)?9[0-7]\b|single stitch", t, re.I)
        t2 = re.sub(r"crew ?neck|j\.? ?crew", " ", t, flags=re.I)
        hit = [name for name, rx in rules if old and rx.search(t2)]
        if hit and r["url"] not in {x["url"] for x in extra}:
            r["notes"] = list(r["notes"]) + ["possible: " + hit[0]]
            extra.append(dict(r, kind=RARE))
    d += extra
    F.main(d, N.OUT, "New finds, Dec 25", "Last 24 hours: Nirvana, Kurt Cobain, RHCP, Smashing Pumpkins, Soundgarden",
           SUB.replace("__N__", f"{n:,}"), prefix="nz")
    page = (N.OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", RARE] + [b for b, _ in N.BANDS] + [N.R.LS, N.R.SP, N.R.OVER, N.R.UNDER]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    page = page.replace("</title>", '</title><meta name="claude:search" content="New Nirvana, Kurt Cobain, RHCP, Smashing '
                        'Pumpkins and Soundgarden shirt listings, Dec 25">', 1)
    (N.OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    d = main()
    u = {r["url"]: r for r in d}
    print("TOTAL", len(u))
    print(Counter(r["kind"] for r in d).most_common())
    print(Counter(r["src"] for r in u.values()).most_common())
    for r in d:
        if r["kind"] == RARE:
            print(r["notes"][-1], "|", r["title"][:80], "|", r.get("price"))
