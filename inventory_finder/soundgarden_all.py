"""Soundgarden across every US-shipping app I can read — Depop US, Vinted US, Mercari US, Poshmark US
(eBay blocks automated reads). All prices. Tabs = album/type; menu = era (90s / 00s / undated).
Usage: python -m inventory_finder.soundgarden_all
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import gd_allapps as GD
from . import sprites

OUT = Path("output/soundgarden_all")
SG = re.compile(r"soundgarden|badmotorfinger|superunknown|black hole sun|chris cornell|"
                r"louder than love|down on the upside|spoonman|outshined|fell on black days|ultramega", re.I)
SG_NO = re.compile(r"\bgarden (tool|hose|gnome|flag)|sound ?bar|audioslave", re.I)
NON_APPAREL = re.compile(r"\b(poster|vinyl|\blp\b|\bcd\b|cassette|ticket|stub|pin|button|magazine|book|"
                         r"funko|figure|mug|sticker|patch|photo|postcard)\b", re.I)
APPAREL = re.compile(r"shirt|tee|\bt-?shirt\b|long ?sleeve|longsleeve|tank|hoodie|sweat|crew", re.I)

KIND_RULES = [
    ("Badmotorfinger", re.compile(r"badmotorfinger|outshined|rusty cage|jesus christ pose", re.I)),
    ("Superunknown", re.compile(r"superunknown|black hole sun|spoonman|fell on black days|my wave", re.I)),
    ("Louder Than Love", re.compile(r"louder than love|hands all over", re.I)),
    ("Down on the Upside", re.compile(r"down on the upside|pretty noose|burden in my hand", re.I)),
    ("Chris Cornell", re.compile(r"chris cornell|cornell", re.I)),
    ("Bootleg / art", re.compile(r"bootleg|rap tee|single ?stitch|homemade", re.I)),
]
NINETIES = re.compile(r"\b199\d\b|single ?stitch|made in usa|giant|brockum|winterland", re.I)
Y2K = re.compile(r"\b200\d\b", re.I)


def kind_of(t):
    for n, rx in KIND_RULES:
        if rx.search(t):
            return n
    return "Soundgarden (other)"


def era(t):
    if NINETIES.search(t):
        return "90s"
    if Y2K.search(t):
        return "00s"
    return "unsure"


def rows():
    out, seen = [], set()
    srcs = [(A.depop, "data/crawl_soundgarden_all_depop/*.txt"),
            (A.vinted, "data/crawl_soundgarden_all_vinted/*.txt"),
            (A.poshmark, "data/crawl_soundgarden_all_posh/*.txt"),
            (GD.mercari, "data/crawl_soundgarden_all_mercari/*.txt")]
    for gen, g in srcs:
        for r in gen(sorted(glob.glob(g))):
            text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            if r["url"] in seen or not SG.search(text) or SG_NO.search(text):
                continue
            if NON_APPAREL.search(text) and not APPAREL.search(text):
                continue
            seen.add(r["url"])
            src = r.get("src", "")
            app = ("Depop US" if "Depop" in src else "Vinted US" if "Vinted" in src
                   else "Mercari US" if "Mercari" in src else "Poshmark US")
            out.append({k: v for k, v in r.items() if k != "alt"} |
                       {"kind": kind_of(text), "level": era(text),
                        "notes": [x for x in [r.get("size"), app] if x]})
    order = {"90s": 0, "00s": 1, "unsure": 2}
    out.sort(key=lambda r: (order[r["level"]], -r["usd"]))
    return out


SUB = ("Soundgarden from every US-shipping app I can read — <b>Depop US, Vinted US, Mercari US and "
       "Poshmark US</b> — at <b>all prices</b>. Read Dec 29, 2026. Tabs are the album / type "
       "(Badmotorfinger, Superunknown, Louder Than Love, Down on the Upside, Chris Cornell, Bootleg/art); "
       "the menu is the era — <b>90s</b> (199x, single stitch, Giant/Brockum/Winterland, made in USA), "
       "<b>00s</b>, or <b>undated</b>. Non-clothing (vinyl, posters, pins, tickets) removed. Nothing removed "
       "for looking modern, reprinted or fake — you decide. eBay isn't here: it blocks automated reads. "
       "First results each search renders, across many search terms. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="soa")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Badmotorfinger", "Superunknown", "Louder Than Love", "Down on the Upside",
             "Chris Cornell", "Bootleg / art"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts] + [k for k, _ in counts.most_common() if k not in front]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any era"],["90s","90s"],["00s","00s"],["unsure","Undated"]]'
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];',
                  'const L={"90s":["90s","strong"],"00s":["00s","possible"],'
                  '"unsure":["undated","search"]}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Soundgarden — all US apps")
            .replace("__HEAD__", json.dumps("Soundgarden · Depop · Vinted · Mercari · Poshmark (US) · all prices"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Soundgarden Chris Cornell '
                        'vintage shirts Depop Vinted Mercari Poshmark US all prices">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("app:", Counter(r["notes"][-1] for r in d if r["notes"]).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("era:", Counter(r["level"] for r in d).most_common())
