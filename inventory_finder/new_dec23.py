"""New listings, Dec 23 catch-up (everything posted since the Dec 21-22 runs): Nirvana / Kurt Cobain, Red Hot Chili
Peppers, Smashing Pumpkins, Sade, Sinead O'Connor, Ride, Soundgarden and 26 similar bands. Newest pages on every site
(data/crawl42). Only listings not on any earlier page (data/seen/all_pages_dec22.json).

Usage: python -m inventory_finder.new_dec23   Output: output/new_dec23/
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from . import rhcp_nirvana_all as R
from . import grunge_deep_new as G
from . import seven_bands_alltime as S7
from .art_vu_warhol_all import clothing
from .newest_sort import add_new, patch_page, collapse

OUT = Path("output/new_dec23")
SEEN = "data/seen/all_pages_dec22.json"
NEW = sorted(glob.glob("data/crawl42/*.txt"))
_g, _s = dict(G.BANDS), dict(S7.BANDS)
BANDS = [
    ("Nirvana", _g["Nirvana"]),
    ("Red Hot Chili Peppers", dict(R.BANDS)["Red Hot Chili Peppers"]),
    ("Smashing Pumpkins", _g["Smashing Pumpkins"]),
    ("Sade", _s["Sade"]),
    ("Sinead O'Connor", r"sin[eé]ad o['’]? ?connor|sin[eé]ad.{0,25}(tour|nothing compares|lion and the cobra|universal mother|band|singer)|"
                        r"nothing compares 2 u"),
    ("Ride", _s["Ride"]),
    ("Soundgarden", _g["Soundgarden"]),
    ("Mazzy Star", r"mazzy star|hope sandoval"),
    ("Cocteau Twins", r"cocteau twins|elizabeth fraser|heaven or las vegas"),
    ("My Bloody Valentine", r"my bloody valentine|\bmbv\b|kevin shields|loveless.{0,30}(mbv|valentine|tour|band)"),
    ("Lush", r"\blush\b.{0,20}(band|spooky|lovelife|4ad|tour|shoegaze|199\d)|miki berenyi"),
    ("Swervedriver", r"swervedriver"),
    ("Teenage Fanclub", r"teenage fanclub|bandwagonesque"),
    ("The Breeders", r"\bbreeders\b(?!['’]? ?cup)(?!.{0,15}(association|cup))|kim deal|last splash"),
    ("Belly", r"\bbelly\b.{0,20}(star\b|tanya donelly|king\b|4ad|tour|199\d)|tanya donelly|belly band shirt"),
    ("Veruca Salt", r"veruca salt"),
    ("Garbage", r"\bgarbage\b.{0,25}(band|shirley manson|version 2|tour|stupid girl|199\d)|shirley manson"),
    ("Bjork / Sugarcubes", r"bj[oö]rk|sugarcubes"),
    ("Portishead", r"portishead|beth gibbons"),
    ("Massive Attack", r"massive attack|mezzanine.{0,30}(tour|massive|band)"),
    ("Everything But the Girl", r"everything but the girl|\bebtg\b|tracey thorn"),
    ("Elastica", r"elastica|justine frischmann"),
    ("Silverchair", r"silverchair|daniel johns"),
    ("Bush", r"\bbush\b.{0,20}(band|sixteen stone|razorblade suitcase|gavin rossdale|tour|199\d)|gavin rossdale"),
    ("Radiohead", r"radiohead|thom yorke|\bok computer\b|kid a\b|pablo honey|the bends"),
    ("Jesus and Mary Chain", r"jesus (and|&) (the )?mary chain|\bjamc\b|psychocandy"),
    ("Chapterhouse", r"chapterhouse"),
    ("Pale Saints", r"pale saints"),
    ("The Verve", r"\bthe verve\b|richard ashcroft|urban hymns|bitter sweet symphony"),
    ("Foo Fighters", r"foo fighters|dave grohl"),
    ("Red House Painters", r"red house painters|mark kozelek"),
]
JUNK = re.compile(r"\bcd\b|vinyl|\blp\b|cassette|poster|\bbook\b|paperback|sticker|\bmug\b|keychain|key chain|\bpatch\b|"
                  r"\bpin\b|badge|\bdvd\b|ticket|sade ?takki|sadetakki|\bsade housut|sportalm|babaroni|allison ny|"
                  r"the sade set|lager sade|jewelry|choker|lanyard|naszywk|bransoletk|bush ?hat|bush ?jacket|"
                  r"radiohead\b.{0,15}(cap|beanie)|respected breeders|churchill downs|keeneland|maternity|pregnan|premaman|"
                  r"belly bandit|neoprene|goldring|cecilie bahnsen|d(ae|æ)hlie|ski de fond|breeders (crown|classic|group)|longhorn breeders|ear muff|clogs?\b|sandal|cult bj|bj[oö]rk ?borg|schampoo|forma (textur|h)|colmar|lindex|masque|nursing|swedish comfort|stivalett", re.I)
SUB = ("New listings since the last run (Dec 23 catch-up): the newest pages on Vinted (9 country sites), Depop, Poshmark and Mercari US for Nirvana "
       "and Kurt Cobain, Red Hot Chili Peppers, Smashing Pumpkins, Sade, Sinead O'Connor, Ride and Soundgarden, plus bands like them: Mazzy Star, Cocteau Twins, My Bloody Valentine, Lush, Swervedriver, Teenage Fanclub, The "
       "Breeders, Belly, Veruca Salt, Garbage, Bjork and the Sugarcubes, Portishead, Massive Attack, Everything But the "
       "Girl, Elastica, Silverchair, Bush, Radiohead, Jesus and Mary Chain, Chapterhouse, Pale Saints, The Verve, Foo "
       "Fighters and Red House Painters: __N__ listings that were not on any earlier page. Nothing taken out for looking "
       "modern or fake. Matching is on the title, so check the photos. Sort by newest, highest or lowest price. Prices "
       "are the seller's price in USD before fees. Tap a photo to open the listing.")


def norm(u):
    return re.sub(r"[?#].*$", "", u).rstrip("/").replace("://m.", "://www.")


def rows():
    R.NEW, R.OLD = NEW, []
    R.clothing = clothing
    R.BANDS, R.BAND_RE = BANDS, [(n, re.compile(p, re.I)) for n, p in BANDS]
    d = [r for r in R.rows() if not JUNK.search(r["title"]) and not S7.JUNK.search(r["title"])
         and not any("earlier crawl" in n for n in r["notes"])]
    names = {n for n, _ in BANDS}
    keep = {r["url"] for r in d if r["kind"] in names}
    d = [r for r in d if r["url"] in keep]
    seen = {norm(u) for u in json.load(open(SEEN))}
    d = [r for r in d if norm(r["url"]) not in seen]
    return add_new(d, NEW, NEW)


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "New finds, Dec 23", "New since last run: Nirvana, RHCP, Pumpkins, Sade, Sinead, Ride, Soundgarden + 26 more",
           SUB.replace("__N__", f"{n:,}"), prefix="nx")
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
