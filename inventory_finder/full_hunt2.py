"""Every price, every listing for the second band list (Lemonheads through Black Flag), from Vinted on all of its
country sites and Depop US, with a combined long-sleeve tab. Same method and page as full_hunt.py.

Metallica reuses the Dec 9 crawl6 pages; Sade also uses the older Sade crawl. Older crawls are read too, so any
listing for these bands found earlier is included. Nothing is dropped for looking modern.

Usage: python -m inventory_finder.full_hunt2 [--dry]
Input: data/crawl7/ plus the earlier crawls. Output: output/full_hunt2/index.html + photos/.
"""
import glob
import re
from collections import Counter
from pathlib import Path

from . import full_hunt as F
from .bands_all_page import SADE
from .vinted_sade import NOT_SADE

OUT = Path("output/full_hunt2")
FILES = (glob.glob("data/crawl7/*.txt") + F.FILES + glob.glob("data/vinted/sade/*.*")
         + glob.glob("data/vinted/bands*/*.*"))
CTX = r"(band|tour|concert|19[789]\d|[789]0'?s|vintage)"
BANDS = [
    ("Lemonheads", r"lemon ?heads|evan dando"),
    ("Bauhaus", rf"bauhaus\b(?=.*\b({CTX[1:-1]}|bela|lugosi|goth|murphy|flat field|mask|eject)\b)|peter murphy|"
                r"bela lugosi'?s dead"),
    ("Patti Smith", r"patti smith"),
    ("Alanis Morissette", r"alanis|morissette"),
    ("Warren Zevon", r"zevon"),
    ("Siouxsie and the Banshees", r"siouxsie|banshees"),
    ("Sex Pistols", r"sex ?pistols|sid vicious|johnny rotten|never ?mind the bollocks"),
    ("PJ Harvey", r"\bp\.? ?j\.? ?harvey\b|polly jean"),
    ("Pink Floyd", r"pink ?floyd|syd barrett|gilmour|roger waters|dark side of the moon"),
    ("The Cranberries", r"cranberries|dolores o'?riordan"),
    ("Jane's Addiction", r"jane'?s ?addiction|perry farrell"),
    ("Pantera", r"pantera(?!\s+rosa)"),
    ("Metallica", r"metallica"),
    ("The Strokes", r"\bthe strokes\b|casablancas|\bstrokes\b(?=.*\b(band|tour|is this it|room on fire|julian)\b)"),
    ("Venom", rf"\bvenom\b(?=.*\b({CTX[1:-1]}|metal|cronos|welcome to hell|black metal|thrash)\b)|\bcronos\b"),
    ("Crystal Castles", r"crystal ?castles"),
    ("Sepultura", r"sepultura"),
    ("Frank Kozik", r"kozik"),
    ("The Jesus Lizard", r"jesus lizard"),
    ("The Jesus and Mary Chain", r"mary chain|\bjamc\b|psychocandy"),
    ("Black Flag", r"black ?flag|henry rollins|pettibon"),
]
BAND_RE = [(n, re.compile(p, re.I)) for n, p in BANDS]
NOT = {"Venom": re.compile(r"marvel|spider|symbiote|eddie brock|carnage", re.I),
       "Pantera": re.compile(r"pink panther|pantera rosa|pantera negra|black panther|animalier|παπούτσια", re.I),
       "Metallica": F.NOT_METALLICA}
NO_BRAND = {"Bauhaus", "Venom", "The Strokes", "Pantera", "Metallica"}


def bands_of(title, brand):
    out = [n for n, p in BAND_RE if p.search(title) and not (n in NOT and NOT[n].search(title))]
    if not out and brand:
        out = [n for n, p in BAND_RE if p.search(brand) and n not in NO_BRAND]
    if SADE.search(title) and not NOT_SADE.search(f"{title} {brand}"):
        out.append("Sade")
    return out


SUB = ("Every price, every listing for your second band list, from Vinted on all of its country sites and Depop US, "
       "read Dec 9, 2026. Each band was searched on every Vinted site from the priciest down, page after page until "
       "the results stopped naming the band, and on Depop as \"band\" and \"band vintage\" across four price ranges. "
       "Listings for these bands found in earlier crawls are included too. Nothing is left out for looking modern; "
       "you decide. <b>Long sleeves (all bands)</b> collects every long sleeve in one tab. Pick <b>90s signs</b> in "
       "the era menu to see the likely originals. The line under each listing gives the garment and any 90s sign in "
       "the title or tag: <b style=\"color:var(--strong)\">strong</b> (vintage 90s, single stitch, Giant / Brockum / "
       "Winterland / Screen Stars tag, made in USA), <b style=\"color:var(--maybe)\">possible</b> (a 199x date, tour "
       "wording with an old tag, bootleg), or <i>looks modern</i>. Prices are the seller's price in USD before fees. "
       "Tap a photo to open the listing.")


# Shown while the crawl is unfinished (the free fetch allowance ran out); set to "" once it is complete.
PARTIAL = ("<br><b>Still filling in:</b> the Dec 9 free fetch allowance ran out before Black Flag, Crystal Castles, "
           "Frank Kozik, the Jesus and Mary Chain, the Jesus Lizard, Sepultura, Venom and half of the Strokes' Vinted "
           "sites were searched, and before any of the new Depop searches. Those tabs only show what earlier crawls "
           "found for now; this page is updated once the allowance resets.")


def main():
    data = F.rows(FILES, bands_of)
    return F.main(data, OUT, "Band Shirt Hunt II", "Lemonheads to Black Flag, every price: Vinted every country + Depop",
                  SUB + PARTIAL, prefix="g")


if __name__ == "__main__":
    import sys
    d = F.rows(FILES, bands_of) if "--dry" in sys.argv else main()
    print(len(d), len({r["url"] for r in d}), Counter(r["level"] for r in d), Counter(r["src"] for r in d))
    print(Counter(r["kind"] for r in d).most_common())
