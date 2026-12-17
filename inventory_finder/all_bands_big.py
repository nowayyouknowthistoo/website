"""Every listing for the user's band list (90s alt / grunge / britpop / goth / shoegaze / Wu-Tang and friends), all
countries and apps the fetcher reads. data/crawl32 is the newest read; data/crawl19-31 add everything matching from
the last week of crawls (marked, may have sold). Nothing is left out for looking modern. Sort newest / high / low.

Usage: python -m inventory_finder.all_bands_big        Output: output/all_bands_big/
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .art_vu_warhol_all import clothing
from .newest_sort import add_new, collapse, patch_page

OUT = Path("output/all_bands_big")
B = r"(band|tour|concert|shirt|tee|vintage|90s|1990|199\d|merch|bootleg|album)"
BANDS = [
    ("Nirvana / Kurt Cobain", r"nirvana|kurt cobain|cobain"),
    ("Red Hot Chili Peppers", r"red hot chil+i|\brhcp\b|chili peppers|blood sugar sex|californication|flea\b.*(rhcp|chili|bass)|kiedis|frusciante"),
    ("Pearl Jam", r"pearl jam|eddie vedder|\bvitalogy\b|\bvs\. tour"),
    ("Smashing Pumpkins", r"smashing pumpkins|billy corgan|siamese dream|mellon collie|zero shirt"),
    ("Soundgarden", r"soundgarden|chris cornell|badmotorfinger|superunknown"),
    ("Alice in Chains", r"alice in chains|layne staley|\bdirt\b.*(alice|chains)"),
    ("Foo Fighters", r"foo fighters|dave grohl"),
    ("Mudhoney", r"mudhoney"),
    ("Sub Pop", r"sub ?pop"),
    ("Dickless", r"dickless"),
    ("Dinosaur Jr", r"dinosaur jr|j mascis"),
    ("Hole / L7", r"courtney love|hole.{0,12}(band|live through this|celebrity skin|courtney)|\bl7\b|l-7 band|bricks are heavy"),
    ("Lollapalooza", r"lollapalooza"),
    ("Morrissey / The Smiths", r"morrissey|\bthe smiths\b|smiths.{0,15}(band|queen is dead|meat is murder|strangeways|hatful)|johnny marr"),
    ("The Cure", r"\bthe cure\b|robert smith|disintegration tour|cure.{0,10}(band|tour|wish|kiss me)"),
    ("Psychic TV", r"psychic tv|genesis p.?orridge|throbbing gristle"),
    ("The Sundays", r"the sundays"),
    ("Wu-Tang / GZA", r"wu[- ]?tang|\bgza\b|liquid swords|method man|ol'? dirty bastard|\bodb\b|ghostface|raekwon|rza\b|inspectah deck|u-god|masta killa|cappadonna"),
    ("Oasis", r"oasis.{0,25}" + B + r"|" + B + r".{0,25}oasis|gallagher|definitely maybe|morning glory|knebworth|be here now|maine road"),
    ("Cranberries", r"cranberries|dolores o.?riordan"),
    ("Ride / Helmet", r"\bride\b.{0,12}(band|shoegaze|nowhere|going blank|creation records)|helmet.{0,12}(band|meantime|betty|aftertaste|strap it on|tour)"),
    ("More 90s bands", r"melvins|screaming trees|mother love bone|\btad\b.{0,10}(band|sub pop|8-way)|green river|babes in toyland|bikini kill|"
                       r"sonic youth|pixies|the breeders|jane'?s addiction|my bloody valentine|slowdive|cocteau twins|stone roses|"
                       r"happy mondays|joy division|new order|depeche mode|siouxsie|bauhaus|nine inch nails|\bnin\b|stone temple pilots|"
                       r"beastie boys|rage against|radiohead|\bblur\b.{0,15}(band|tour|parklife|britpop)|\bpulp\b.{0,15}(band|tour|britpop|common people)|"
                       r"\bsuede\b.{0,12}(band|tour|britpop)|\bpavement\b.{0,12}(band|tour|slanted)|sebadoh|jesus lizard|butthole surfers|"
                       r"meat puppets|mazzy star|elastica|faith no more|\bprimus\b|fugazi|\bmf ?doom\b|tribe called quest|cypress hill|"
                       r"mobb deep|the verve|inspiral carpets|the charlatans|jesus and mary chain|throwing muses|veruca salt|"
                       r"temple of the dog|mad season|candlebox|silverchair|\bbush\b.{0,12}(band|sixteen stone|tour)|"),
]
BANDS[-1] = (BANDS[-1][0], BANDS[-1][1].rstrip("|"))

SUB = ("Every listing found for your list: Nirvana / Kurt Cobain, Red Hot Chili Peppers, Pearl Jam, Smashing Pumpkins, "
       "Soundgarden, Alice in Chains, Foo Fighters, Mudhoney, Sub Pop, Dickless, Dinosaur Jr, Hole / L7, Lollapalooza, "
       "Morrissey / The Smiths, The Cure, Psychic TV, The Sundays, Wu-Tang / GZA, Oasis, Cranberries, Ride / Helmet, and "
       "a More 90s bands tab (Melvins, Screaming Trees, Sonic Youth, Pixies, Jane's Addiction, MBV, Slowdive, Stone "
       "Roses, Joy Division, Depeche Mode, NIN, Beastie Boys, Radiohead, Blur, Pulp, Fugazi, MF DOOM, Tribe, Cypress "
       "Hill and more). __N__ listings, every price, nothing left out for looking modern. Vinted (9 country sites), "
       "Depop, Poshmark, Mercari US, Leboncoin, Kleinanzeigen, Subito, Marktplaats and 2dehands: the newest read is "
       "__WHEN__; listings from the last week of crawls are included and marked (may have sold). Sort by newest, highest "
       "or lowest price. The 90s label comes from title words only, so trust your eyes. Prices are the seller's price "
       "in USD before fees. Tap a photo to open the listing.")
WHEN = "Dec 17"


def rows():
    R.NEW = sorted(glob.glob("data/crawl32/*.txt"))
    R.OLD = sorted(f for n in range(31, 18, -1) for f in glob.glob(f"data/crawl{n}/*.txt"))
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = R.rows()
    for r in d:
        r["notes"] = [n.replace("(Dec 12-16)", "(Dec 12-17)") for n in r["notes"]]
    return add_new(d, R.NEW + R.OLD, R.NEW)


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "All bands: every listing", "Your bands, every listing: newest, highest, lowest",
           SUB.replace("__N__", f"{n:,}").replace("__WHEN__", WHEN), prefix="b")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", R.LS, R.SP, R.OVER, R.UNDER] + [b for b, _ in BANDS]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    (OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}
    print(len(u), len(d), Counter(r["src"] for r in u.values()).most_common())
    print(Counter(r["kind"] for r in d).most_common())
