"""Ralph Steadman / Fear and Loathing in Las Vegas / Hunter S. Thompson / Gonzo clothing, all time, every app the
fetcher can read (data/crawl29), plus anything matching in the earlier crawls (data/crawl19-28). Nothing left out
for looking modern.

Usage: python -m inventory_finder.steadman_all
Output: output/steadman_all/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R

OUT = Path("output/steadman_all")
GONZO_CTX = r"(fist|journalis|thompson|hunter|steadman|fear|loathing|duke|peyote|cactus)"
BANDS = [
    ("Fear and Loathing", r"fear (and|&|n'?|\+) ?loathing|las vegas parano|paura e delirio|angst und schrecken|miedo y asco|"
                          r"raoul duke|dr\.? gonzo|bat country|too weird to live|buy the ticket,? take the ride"),
    ("Ralph Steadman", r"ralph steadman|r\.? ?steadman|(supreme|vans|stussy|gonzo|thompson|fear|loathing|flying dog|bonny doon|"
                       r"whale|bukowski|\bart\b|artist|illustrat).*steadman|steadman.*(supreme|vans|stussy|gonzo|thompson|fear|"
                       r"loathing|flying dog|bonny doon|whale|art\b|artist|illustrat)"),
    ("Hunter S. Thompson / Gonzo", r"hunter s\.? ?thompson|hunter thompson|\bhst\b|gonzo.*" + GONZO_CTX + r"|" + GONZO_CTX + r".*gonzo|"
                                   r"owl farm|woody creek"),
    ("Flying Dog", r"flying dog"),
]

SUB = ("Ralph Steadman, Fear and Loathing in Las Vegas (with Raoul Duke / Dr. Gonzo, the 1998 movie, and the French, "
       "Italian, German and Spanish titles), Hunter S. Thompson / Gonzo fist, and Flying Dog brewery (Steadman drew "
       "its labels): __N__ listings, short and long sleeves, any price, nothing taken out for looking modern. Read "
       "Dec 17 from Vinted (all 9 country sites for the main names, Germany/Portugal/UK/US/Australia for the rest), "
       "Depop, Poshmark, Mercari US, Leboncoin, Kleinanzeigen, Subito, Marktplaats and 2dehands, plus anything "
       "matching in the crawls of the last few days (marked, may have sold). A bare \"gonzo\" only counts next to "
       "Thompson / fist / Fear and Loathing words, so Muppets and the like stay out; art in Steadman's style with no "
       "name in the title can't be found by text. Prices are the seller's price in USD before fees. Tap a photo to "
       "open the listing.")


NOT_WEAR = re.compile(r"tap handle|magazine|\bmag\b|\bbook\b|paperback|hardcover|hardback|first edition|1st edition|"
                      r"\bnovel\b|white cover|\bdvd\b|blu-?ray|\bvhs\b|poster|\bprint\b|lithograph|sticker|pint glass|"
                      r"\bglass(es)?\b|coaster|bottle|\blabel\b|tin sign|\bsign\b|\bmug\b|figure|funko|\bpin\b|patch|"
                      r"\bcd\b|vinyl|\blp\b|soundtrack|ticket|lighter|ashtray|card\b|\bart ?print|canvas|frame[d]?\b", re.I)
_clothing = R.clothing


def clothing(r):
    if r["src"] != "Vinted" and NOT_WEAR.search(r["title"]):
        return False
    return _clothing(r)


def rows():
    R.NEW = sorted(glob.glob("data/crawl29/*.txt"))
    R.OLD = sorted(f for n in range(19, 29) for f in glob.glob(f"data/crawl{n}/*.txt"))
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = R.rows()
    for r in d:
        r["notes"] = [n.replace("(Dec 12-16)", "(Dec 12-17)") for n in r["notes"]]
    return d


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Steadman + Fear and Loathing", "Ralph Steadman + Fear and Loathing + Hunter S. Thompson: every listing found",
           SUB.replace("__N__", f"{n:,}"), prefix="s")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", R.LS, R.SP, R.OVER, R.UNDER] + [b for b, _ in BANDS]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    (OUT / "index.html").write_text(page)
    return d


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}
    print(len(u), Counter(r["src"] for r in u.values()).most_common())
    print(Counter(r["kind"] for r in d).most_common())
