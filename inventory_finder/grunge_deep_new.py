"""Deep search, Dec 20: Nirvana / Kurt Cobain long sleeves, Smashing Pumpkins, Soundgarden, Patti Smith, Sepultura, L7,
Alice in Chains and 22 bands like them. Only listings that were NOT on any earlier page
(data/seen/all_pages_dec19.json holds every listing URL shown on a page before this search).
Nirvana / Kurt Cobain listings are kept only when they are long sleeves.

Usage: python -m inventory_finder.grunge_deep_new   Output: output/grunge_deep_new/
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

OUT = Path("output/grunge_deep_new")
SEEN = "data/seen/all_pages_dec19.json"
NEW = sorted(glob.glob("data/crawl37/*.txt") + glob.glob("data/crawl36/*.txt"))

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
SUB = ("Nirvana and Kurt Cobain long sleeves, Smashing Pumpkins, Soundgarden, Patti Smith, Sepultura, L7, Alice in "
       "Chains, plus Pearl Jam, Mudhoney, Melvins, Screaming Trees, Stone Temple Pilots, Babes in Toyland, Bikini Kill, "
       "Sonic Youth, Pixies, Dinosaur Jr, Faith No More, Jane's Addiction, TAD, Mother Love Bone, Temple of the Dog, "
       "Butthole Surfers, Jesus Lizard, Pantera, Type O Negative, Helmet, Fugazi and PJ Harvey: __N__ listings that were "
       "not on any earlier page. Deep search on Dec 20: Vinted (9 country sites, up to 4 pages per band), Poshmark "
       "(newest and best match, extra pages for the big bands), Depop and Mercari US. Nothing taken out for looking modern "
       "or fake. Matching is on the title, so check the photos. Sort by newest, highest or lowest price. Prices are the "
       "seller's price in USD before fees. Tap a photo to open the listing.")


def norm(u):
    return re.sub(r"[?#].*$", "", u).rstrip("/").replace("://m.", "://www.")


def rows():
    R.NEW, R.OLD = NEW, []
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = [r for r in R.rows() if not JUNK.search(r["title"]) and not any("earlier crawl" in n for n in r["notes"])]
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
    F.main(d, OUT, "Grunge deep search: new finds", "New: Nirvana long sleeves, Pumpkins, Soundgarden, Patti Smith, "
           "Sepultura, L7, Alice in Chains + 22 more", SUB.replace("__N__", f"{n:,}"), prefix="gn")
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
