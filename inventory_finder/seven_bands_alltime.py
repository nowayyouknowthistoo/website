"""Sade, The Sundays, Catherine Wheel, Hole, The Cranberries, Ride and Slowdive clothing, everything ever collected:
a fresh search on every site (data/crawl36) plus every earlier crawl and archive. Nothing left out for looking modern.

Usage: python -m inventory_finder.seven_bands_alltime
Output: output/seven_bands_alltime/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .art_vu_warhol_all import clothing
from .newest_sort import add_new, patch_page, collapse

OUT = Path("output/seven_bands_alltime")
BANDS = [
    ("Sade", r"\bsade\b(?!-)|sade adu|sweetest taboo|smooth operator|love deluxe|(?<!the )diamond life(?!.{0,30}(tyga|yacht))|lovers rock|promise tour|"
             r"stronger than pride|soldier of love"),
    ("The Sundays", r"the sundays|harriet wheeler|reading,? writing (and|&) arithmetic|blind.{0,8}sundays"),
    ("Catherine Wheel", r"catherine wheel|rob dickinson"),
    ("Hole", r"courtney love|\bhole\b.{0,15}(band|live through this|celebrity skin|courtney|pretty on the inside|doll parts|"
             r"tour|199\d)|(live through this|celebrity skin|pretty on the inside).{0,40}(\bhole\b|courtney|band|tour|tee\b|t-?shirt|shirt)|"
             r"(\bhole\b|courtney|band|tour).{0,40}(live through this|celebrity skin|pretty on the inside)"),
    ("Cranberries", r"cranberries|dolores o.?riordan"),
    ("Ride", r"\bride\b.{0,15}(band|shoegaze|nowhere|going blank|creation records|vapour trail|twisterella|carnival of light|"
             r"leave them all behind|smile|199\d)|(shoegaze|creation records).{0,15}\bride\b"),
    ("Slowdive", r"slowdive|neil halstead|(souvlaki|pygmalion).{0,40}(band|tour|shoegaze|tee\b|t-?shirt)"),
]
JUNK = re.compile(r"carla sade|marquis de sade|de sade|bolso|back ?pack|von furstenberg|\bdvf\b|grove press|\bbook\b|"
                  r"paperback|\bcd\b|vinyl|\blp\b|cassette|poster|ride the lightning|mcbride and the ride|palette|eyeshadow|lipstick|make-?up|konturow|blush|mascara|links of london|diamond supply|sadetakki|tuulitakki|sadeasu|jakke |\bcharm\b|sundays sportswear|hole sun\b|glitz|body (trio|mist|lotion|butter|oil|wash|scrub)|perfume|fragrance", re.I)
SUB = ("Sade, The Sundays, Catherine Wheel, Hole / Courtney Love, The Cranberries, Ride and Slowdive clothing: __N__ "
       "listings, all time. Shirts, long sleeves, sweatshirts, any price, nothing taken out for looking modern or fake. A "
       "fresh search on Dec 19 on Vinted (9 country sites), Depop, Poshmark, Mercari US, Kleinanzeigen, Subito, "
       "Marktplaats and 2dehands, plus every listing from earlier searches since November (marked: may have sold). "
       "eBay and Leboncoin block the search tool today. Matching is on the title, so check the photos. Sort by newest, "
       "highest or lowest price. Prices are the seller's price in USD before fees. Tap a photo to open the listing.")


def old_files():
    pats = ["data/crawl*/*.txt", "data/depop/*.json", "data/depop/*.txt", "data/vinted/**/*.json", "data/vinted_nov22/*.json",
            "data/hunt_*/*.json", "data/bands90s/*.json", "data/bands90s/*.txt", "data/raw/*.json", "data/raw_bands/*.json"]
    fs = {f for p in pats for f in glob.glob(p, recursive=True)}
    return sorted(f for f in fs if "/crawl36/" not in f)


def rows():
    R.NEW, R.OLD = sorted(glob.glob("data/crawl36/*.txt")), old_files()
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = [r for r in R.rows() if not JUNK.search(r["title"])]
    for r in d:
        r["notes"] = [n.replace("from an earlier crawl (Dec 12-16), may have sold", "from an earlier search, may have sold")
                      for n in r["notes"]]
    return add_new(d, R.NEW + R.OLD, R.NEW)


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Seven bands, all time", "Sade, Sundays, Catherine Wheel, Hole, Cranberries, Ride, Slowdive", SUB.replace("__N__", f"{n:,}"),
           prefix="sv")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all"] + [b for b, _ in BANDS] + [R.LS, R.SP, R.OVER, R.UNDER]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    (OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    d = main()
    u = {r["url"]: r for r in d}
    print(len(u), len(d), Counter(r["src"] for r in u.values()).most_common())
    print(Counter(r["kind"] for r in d).most_common())
    print("fresh", sum(1 for r in u.values() if not any("earlier search" in x for x in r["notes"])))
