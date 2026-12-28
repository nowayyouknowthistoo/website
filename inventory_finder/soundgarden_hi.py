"""Soundgarden on Depop and Vinted US, $200-900 — same format as the Nirvana/RHCP pages.
Usage: python -m inventory_finder.soundgarden_hi
"""
import glob, re
from collections import Counter
from . import bands_all_page as A
from . import rhcp_hi as R

SG = re.compile(r"soundgarden|badmotorfinger|superunknown|black hole sun|chris cornell|"
                r"louder than love|down on the upside|spoonman|outshined|fell on black days|ultramega", re.I)
SG_NO = re.compile(r"\bgarden\s+(tool|hose|gnome|flag)|sound ?bar|audioslave\b", re.I)
KIND_RULES = [
    ("Badmotorfinger", re.compile(r"badmotorfinger|outshined|rusty cage|jesus christ pose", re.I)),
    ("Superunknown", re.compile(r"superunknown|black hole sun|spoonman|fell on black days|my wave", re.I)),
    ("Louder Than Love", re.compile(r"louder than love|hands all over", re.I)),
    ("Down on the Upside", re.compile(r"down on the upside|pretty noose|burden in my hand", re.I)),
    ("Chris Cornell", re.compile(r"chris cornell|cornell", re.I)),
    ("Bootleg / rap / art", re.compile(r"bootleg|rap tee|single ?stitch|homemade", re.I)),
]

def kind_of(text):
    for name, rx in KIND_RULES:
        if rx.search(text): return name
    return "Soundgarden (other)"

# monkeypatch the shared build to use Soundgarden filters
R.RH, R.RH_NO, R.kind_of = SG, SG_NO, kind_of
R.FRONT = ["Badmotorfinger","Superunknown","Louder Than Love","Down on the Upside","Chris Cornell","Bootleg / rap / art"]

DEPOP_SUB = R.DEPOP_SUB.replace("Red Hot Chili Peppers","Soundgarden")
VINTED_SUB = R.VINTED_SUB.replace("Red Hot Chili Peppers","Soundgarden")

def main():
    d = R.build(A.depop, sorted(glob.glob("data/crawl_depop_sg/*.txt")), "output/sg_depop", "sd",
        DEPOP_SUB, ("Soundgarden — Depop $200-900","Soundgarden · Depop US · $200–900",
                    "Soundgarden Depop US 200 to 900 dollars vintage band shirts"))
    v = R.build(A.vinted, sorted(glob.glob("data/crawl_vinted_sg/*.txt")), "output/sg_vinted", "sv",
        VINTED_SUB, ("Soundgarden — Vinted US $200-900","Soundgarden · Vinted US · $200–900",
                     "Soundgarden Vinted US 200 to 900 dollars vintage band shirts"))
    print("DEPOP", len({r["url"] for r in d}), "| VINTED", len({r["url"] for r in v}))
    for name,x in (("depop",d),("vinted",v)):
        if x: print(name, Counter(r["kind"] for r in x).most_common(3), "$",min(r["usd"] for r in x),"-",max(r["usd"] for r in x))
    return d,v

if __name__ == "__main__": main()
