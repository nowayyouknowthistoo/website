"""New listings, Dec 28 (last 24 hours): Nirvana, RHCP, Smashing Pumpkins, Soundgarden, Sade, Patti Smith, Radiohead,
Sub Pop (every kind of item) and Dinosaur Jr. Newest pages (data/crawl50), only listings not on any earlier page.

Usage: python -m inventory_finder.new_dec26   Output: output/new_dec28/
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import new_dec24 as N
from . import full_hunt as F
from .newest_sort import patch_page, collapse

_old = dict(N.BANDS)                  # take these first: importing new_dec25 narrows N's band list
from .new_dec25 import designs        # noqa: E402

N.OUT = Path("output/new_dec28")
N.SEEN = "data/seen/all_pages_dec28.json"
N.NEW = sorted(glob.glob("data/crawl50/*.txt"))
N.BANDS = [("Nirvana", _old["Nirvana"]), ("Red Hot Chili Peppers", _old["Red Hot Chili Peppers"]),
           ("Smashing Pumpkins", _old["Smashing Pumpkins"]), ("Soundgarden", _old["Soundgarden"]),
           ("Sade", _old["Sade"]), ("Patti Smith", r"patti ?smith"), ("Radiohead", _old["Radiohead"]),
           ("Sub Pop", r"\bsub[ -]?pop\b"), ("Dinosaur Jr", r"dinosaur ?(jr|junior)\b|j\.? mascis"),
           ("Alice in Chains", r"alice ?in ?chains|\baic\b"), ("Dr Dre", r"dr\.? ?dre|\bn\.?w\.?a\b"),
           ("Butthole Surfers", r"butthole ?surfers")]
_clothing = N.clothing
N.clothing = lambda r: bool(re.search(r"\bsub[ -]?pop\b", r["title"], re.I)) or _clothing(r)   # label: any item
_junk = N.JUNK
N.JUNK = type("J", (), {"search": staticmethod(lambda t: None if re.search(r"\bsub[ -]?pop\b", t, re.I) else
                                              _junk.search(t))})
_s7 = N.S7.JUNK
N.S7.JUNK = type("J", (), {"search": staticmethod(lambda t: None if re.search(r"\bsub[ -]?pop\b", t, re.I) else
                                                 _s7.search(t))})
RARE = "Rare design match (check photo)"
SUB = ("Newest listings from the last day (Dec 28) on Vinted (9 country sites), Depop, Poshmark US and Canada and "
       "Mercari US for Nirvana, Red Hot Chili Peppers, Smashing Pumpkins, Soundgarden, Sade, Patti Smith, Radiohead, "
       "Sub Pop (any kind of item), Dinosaur Jr, Alice in Chains, Dr Dre and Butthole Surfers: __N__ listings not on "
       "any earlier page of yours. Sites do not all "
       "show posting time, so some may be older. Nothing taken out for looking modern or fake. Prices are the seller's "
       "price in USD before fees. Tap a photo to open the listing.")


def main():
    d = N.rows()
    n = len({r["url"] for r in d})
    rules, extra, done = designs(), [], set()
    for r in d:
        t = r["title"]
        if r["url"] not in done and re.search(r"vintage|\bvtg\b|\b9\d'?s\b|\b(19)?9[0-7]\b|single stitch", t, re.I):
            hit = [m for m, rx in rules if rx.search(re.sub(r"crew ?neck|j\.? ?crew", " ", t, flags=re.I))]
            if hit:
                done.add(r["url"])
                r["notes"] = list(r["notes"]) + ["possible: " + hit[0]]
                extra.append(dict(r, kind=RARE))
    d += extra
    F.main(d, N.OUT, "New finds, Dec 28", "Last 24 hours: Nirvana, RHCP, Pumpkins, Soundgarden, Sade, Patti Smith, "
           "Radiohead, Sub Pop, Dinosaur Jr, Alice in Chains, Dr Dre, Butthole Surfers",
           SUB.replace("__N__", f"{n:,}"), prefix="nz")
    page = (N.OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", RARE] + [b for b, _ in N.BANDS] + [N.R.LS, N.R.SP, N.R.OVER, N.R.UNDER]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    page = page.replace("</title>", '</title><meta name="claude:search" content="New listings Dec 28: Nirvana, RHCP, '
                        'Pumpkins, Soundgarden, Sade, Patti Smith, Radiohead, Sub Pop, Dinosaur Jr">', 1)
    (N.OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print(Counter(r["kind"] for r in d).most_common())
    print(Counter(r["src"] for r in {r["url"]: r for r in d}.values()).most_common())
    for r in d:
        if r["kind"] == RARE:
            print(r["usd"], r["src"], r["title"][:80], r["url"])
