"""What's new since last night's page (Dec 15 ~23:00 UTC) to Dec 16 midday, every band searched in this project,
nothing left out: every listing for the bands is shown with its 90s label (the era menu narrows it). Vinted and
Depop; eBay blocks the fetcher (data/crawl26).

Coverage: Vinted all 9 sites for the five main bands, Germany/Portugal/UK/US/Australia for every other band;
Depop US newest-first first page for every band. New = Vinted item id above the newest id last night's crawl read
(11231024259); Depop shows no list date, so a Depop listing counts as new when no earlier page showed it.

Usage: python -m inventory_finder.new_dec16_all "<when>"
Output: output/new_dec16_all/index.html + photos/.
"""
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F
from . import fresh24_90s as N
from . import greece_alltime_90s as G
from .greece_all_bands import LABEL, split

OUT = Path("output/new_dec16_all")
CUT = 11231024259
OVER, UNDER = "$50+ (all bands)", "Under $50 (all bands)"
SUB = ("Everything listed on Vinted and Depop since last night's page (Dec 15, about 23:00 UTC) up to __WHEN__, for every band searched in "
       "this project: __N__ listings. Nothing is left out: every listing shows its 90s label (<b style=\"color:"
       "var(--strong)\">strong</b>, <b style=\"color:var(--maybe)\">possible</b>, or why it has none), read from the "
       "title and tag brand only, so check the tag photo; use the era menu to narrow it. Vinted: all 9 country sites "
       "for Nirvana, Kurt Cobain, Red Hot Chili Peppers, Soundgarden and Smashing Pumpkins; Germany (covers most of "
       "the EU), Portugal, UK, US and Australia for every other band. Depop: the newest listings for every band "
       "(Depop shows no list date, so these are the ones no earlier page showed). eBay blocks the fetcher. Prices are the seller's price in USD before "
       "fees. Tap a photo to open the listing.")


def rows():
    G.setup()
    N.FILES, N.OUT, N.ALL_TIME = sorted(glob.glob("data/crawl26/*.txt")), OUT, False
    N.SOURCES = (A.vinted, A.depop)
    before = A.shown_before(OUT)
    N.WHEN = lambda r, _: (int(A.listing_id(r["url"])) > CUT if r["src"] == "Vinted"
                           else A.listing_id(r["url"]) not in before)
    by = {}
    for r in N.rows(Counter()):
        x = by.setdefault(r["url"], {**r, "bands": [], "why": None})
        if r["kind"].startswith(N.DROP):
            x["why"] = r["kind"][len(N.DROP):]
            x["bands"] += [b for b in split(r["notes"][-1]) if b not in x["bands"]]
            x["notes"] = r["notes"][:-1]
        elif r["kind"] not in (N.LS, N.PEERS) and r["kind"] not in x["bands"]:
            x["bands"].append(r["kind"])
        elif r["kind"] == N.PEERS and not x["bands"]:
            x["bands"].append(N.PEERS)
    out = []
    for x in by.values():
        bands, why = x.pop("bands"), x.pop("why")
        base = {k: v for k, v in x.items() if k != "kind"}
        if why:
            base["notes"] = [n for n in base["notes"] if not n.startswith("dropped for")] + \
                [LABEL.get(why, "may not be band merch")]
            if why not in ("no 90s sign", "not band merch"):
                base["level"] = "modern"
        base["notes"] = base["notes"] + [" / ".join(bands)]
        out.append({**base, "kind": OVER if x["usd"] >= 50 else UNDER})
        out += [{**base, "kind": b} for b in bands]
    out.sort(key=lambda r: -r["usd"])
    return out


def main(when):
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "New since last night", "New since last night (Dec 15, ~23:00 UTC): every band, nothing left out",
           SUB.replace("__WHEN__", when).replace("__N__", f"{n:,}"), prefix="n")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    cnt = Counter(r["kind"] for r in d)
    bands = sorted((k for k in json.loads(m.group(1)) if k not in ("all", OVER, UNDER, N.LS)), key=lambda k: -cnt[k])
    page = page[:m.start(1)] + json.dumps(["all", OVER, UNDER] + bands) + page[m.end(1):]
    (OUT / "index.html").write_text(page)
    return d


if __name__ == "__main__":
    d = main(sys.argv[-1])
    print(len({r["url"] for r in d}), Counter(r["kind"] for r in d).most_common())
