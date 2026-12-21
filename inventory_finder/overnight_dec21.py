"""Overnight check, Dec 21: newest page 1 on every site for the 36 bands of grunge_deep_new and
seven_bands_alltime. Only listings not on any earlier page (data/seen/all_pages_dec21.json). Nirvana long sleeves only.

Usage: python -m inventory_finder.overnight_dec21   Output: output/overnight_dec21/
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .art_vu_warhol_all import clothing
from . import seven_bands_alltime as S7
from .newest_sort import add_new, patch_page, collapse

OUT = Path("output/overnight_dec21")
SEEN = "data/seen/all_pages_dec21.json"
NEW = sorted(glob.glob("data/crawl38/*.txt"))

BANDS = [
    ("Nirvana", r"nirvana|nevermind|in utero|bleach\b.*(sub ?pop|nirvana)|incesticide|smells like teen|"
                r"smiley.*(nirvana|cobain)|cobain|kobain"),
    ("Smashing Pumpkins", r"smashing pumpkins|billy corgan|siamese dream|mellon collie|zero shirt"),
    ("Soundgarden", r"soundgarden|chris cornell|badmotorfinger|superunknown"),
    ("Patti Smith", r"patti smith"),
    ("Sepultura", r"sepultura|cavalera conspiracy|(max|igor) cavalera|cavalera.{0,30}(beneath|arise|chaos|roots|tour)"),
    ("L7", r"\bl7\b|l-7 band|bricks are heavy|smell the magic|donita sparks"),
    ("Alice in Chains", r"alice in chains|layne staley|\bdirt\b.*(alice|chains)"),
    ("Pearl Jam", r"pearl jam|eddie vedder|\bvitalogy\b|\bvs\. tour"),
    ("Mudhoney", r"mudhoney"),
    ("Melvins", r"melvins|buzz osborne"),
    ("Screaming Trees", r"screaming trees|mark lanegan"),
    ("Stone Temple Pilots", r"stone temple pilots|scott weiland|\bstp\b.{0,20}(band|tour|core|purple|199\d)"),
    ("Babes in Toyland", r"babes in toyland|kat bjelland"),
    ("Bikini Kill", r"bikini kill|kathleen hanna"),
    ("Sonic Youth", r"sonic youth|thurston moore|kim gordon"),
    ("Pixies", r"\bpixies\b|black francis|frank black|surfer rosa|doolittle.{0,30}(pixies|tour|band)"),
    ("Dinosaur Jr", r"dinosaur jr|j mascis"),
    ("Faith No More", r"faith no more|mike patton|\bfnm\b"),
    ("Jane's Addiction", r"jane'?s addiction|perry farrell|ritual de lo habitual"),
    ("TAD", r"\btad\b.{0,20}(band|sub ?pop|8-way|god'?s balls|salem|inhaler|199\d)|tad doyle"),
    ("Mother Love Bone", r"mother love bone"),
    ("Temple of the Dog", r"temple of the dog"),
    ("Butthole Surfers", r"butthole surfers|gibby haynes"),
    ("Jesus Lizard", r"jesus lizard|david yow"),
    ("Pantera", r"(?=.*pantera)(?=.*(band|tour|metal|\btee\b|t-?shirt|\bshirt|koszulk|majica|tri[cč]ko|camiseta|maglietta|"
                r"long ?sleeve|hoodie|sweat|vintage|19[89]\d|20[0-2]\d|anselmo|dimebag))(?!.*(wz[oó]r|c[eę]tk|leopard|kombinezon|"
                r"sukienk|sp[oó]dnic|okular|occhiali|torebk|dress|skirt|rosa|negra|pink))|dimebag|cowboys from hell|"
                r"vulgar display of power|far beyond driven"),
    ("Type O Negative", r"type o negative|peter steele"),
    ("Helmet", r"\bhelmet\b.{0,15}(band|meantime|betty|aftertaste|strap it on|tour|199\d)|page hamilton"),
    ("Fugazi", r"ian mackaye|fugazi.{0,40}(band|tour|dischord|repeater|13 songs|in on the kill|red medicine|steady diet|"
               r"instrument|argument|end hits|punk|hardcore|199\d)|(band|dischord|punk|hardcore|vintage).{0,40}fugazi"),
    ("PJ Harvey", r"p\.? ?j\.? harvey|polly jean"),
]
JUNK = re.compile(r"\bcd\b|vinyl|\blp\b|cassette|poster|\bbook\b|paperback|sticker|\bmug\b|keychain|key chain|"
                  r"pink panther|pantera rosa|\bpatch\b|\bpin\b|badge|\bdvd\b|ticket", re.I)
BANDS = BANDS + S7.BANDS
EXTRA = re.compile(r"sade ?takki|sadetakki|\bsade housut|sportalm|babaroni|allison ny|the sade set|sade hue|"
                   r"lager sade|spilla|orecchini|\bpasek\b|el pantera|black panther|sweterek|leopard|jewelry|choker|"
                   r"lanyard|jelv[eé]ny|naszywk|bransoletk|eau micellaire|\bpet\b$", re.I)
SUB = ("Overnight check, Dec 21: page 1 sorted newest on Vinted (9 country sites), Depop, Poshmark and Mercari US for "
       "Nirvana and Kurt Cobain long sleeves, Smashing Pumpkins, Soundgarden, Patti Smith, Sepultura, L7, Alice in Chains, "
       "Pearl Jam, Sonic Youth, Pixies, Pantera, Type O Negative, Mudhoney, Melvins, Screaming Trees, Stone Temple Pilots, "
       "Babes in Toyland, Bikini Kill, Dinosaur Jr, Faith No More, Jane's Addiction, TAD, Mother Love Bone, Temple of the "
       "Dog, Butthole Surfers, Jesus Lizard, Helmet, Fugazi, PJ Harvey, Sade, The Sundays, Catherine Wheel, Hole / "
       "Courtney Love, Cranberries, Ride and Slowdive: __N__ listings that were not on any earlier page. Nothing taken out "
       "for looking modern or fake. Matching is on the title, so check the photos. Sort by newest, highest or lowest "
       "price. Prices are the seller's price in USD before fees. Tap a photo to open the listing.")


def norm(u):
    return re.sub(r"[?#].*$", "", u).rstrip("/").replace("://m.", "://www.")


def rows():
    R.NEW, R.OLD = NEW, []
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = [r for r in R.rows() if not JUNK.search(r["title"]) and not S7.JUNK.search(r["title"]) and not EXTRA.search(r["title"]) and not any("earlier crawl" in n for n in r["notes"])]
    names = {n for n, _ in BANDS}
    ls = {r["url"] for r in d if r["kind"] == R.LS}
    d = [r for r in d if not (r["kind"] == "Nirvana" and r["url"] not in ls)]
    keep = {r["url"] for r in d if r["kind"] in names}          # a URL needs at least one band tab left
    d = [r for r in d if r["url"] in keep]
    seen = {norm(u) for u in json.load(open(SEEN))}
    d = [r for r in d if norm(r["url"]) not in seen]
    return add_new(d, NEW, NEW)


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Overnight new finds, Dec 21", "Missed overnight: 36 bands, new listings only", SUB.replace("__N__", f"{n:,}"), prefix="od")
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
    print("TOTAL", len(u))
    print(Counter(r["kind"] for r in d).most_common())
    print(Counter(r["src"] for r in u.values()).most_common())
    print(Counter(r.get("level") for r in u.values()).most_common())
