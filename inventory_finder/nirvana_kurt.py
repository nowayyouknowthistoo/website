"""Nirvana & Kurt Cobain on Vinted US (vinted.com) — vintage-leaning, with the bootleg/art variants.

Same idea as the Grateful Dead page: tabs are the TYPE of shirt (Kurt Cobain, Smiley face, Nevermind,
In Utero, Bleach, Bootleg/rap/art, Nirvana other) and the era menu is 90s / 00s / Undated. Only
listings that carry a vintage or decade signal are kept (a 199x/200x date, single stitch, a Delta/
Hanes/Giant tag, bootleg, parking lot, vintage/vtg) — plain modern reprints with no signal are
dropped. You decide real vs. fake vs. repro.

Input : data/crawl_nirvana/*.txt   Output: output/nirvana_kurt/
Usage : python -m inventory_finder.nirvana_kurt
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import sprites

OUT = Path("output/nirvana_kurt")
FILES = sorted(glob.glob("data/crawl_nirvana/*.txt"))

NIR = re.compile(r"nirvana|kurt ?cobain|\bcobain\b|in utero|nevermind|smells like teen spirit|"
                 r"heart[\s-]?shaped box|come as you are|in bloom|\bbleach\b|smiley", re.I)
NIR_NO = re.compile(r"nirvana (yoga|cbd|water|spa|candle|incense|perfume|resort|hotel|smart|battery)|"
                    r"brand ?nirvana|nirvana\s*by", re.I)

KIND_RULES = [
    ("Kurt Cobain", re.compile(r"kurt ?cobain|\bcobain\b", re.I)),
    ("Smiley face", re.compile(r"smiley|smile face|flower sniffin|x ?eyes|xheyesx|happy face", re.I)),
    ("In Utero", re.compile(r"in utero|heart[\s-]?shaped box|\bangel\b|rape me", re.I)),
    ("Nevermind", re.compile(r"nevermind|never mind|swimming baby|\bbaby\b.*pool|come as you are|"
        r"smells like teen spirit", re.I)),
    ("Bleach", re.compile(r"\bbleach\b|about a girl|love buzz", re.I)),
    ("Bootleg / rap / art", re.compile(r"bootleg|rap tee|parking lot|single ?stitch|homemade|"
        r"\bart tee|\bvtg movie|photo tee|\bmugshot\b", re.I)),
]

Y90 = re.compile(r"\b199\d\b|(?<!\d)'?90'?s\b|\bnineties\b")
Y00 = re.compile(r"\b200\d\b|(?<!\d)'?00'?s\b|\by2k\b|\b2000s\b")
SOFT90 = re.compile(r"single ?stitch|\b(giant|brockum|winterland|screen ?stars)\b", re.I)
VINT = re.compile(r"\bvintage\b|\bvtg\b|\bretro\b|\bbootleg\b|\bdeadstock\b|\bog\b|parking lot|"
                  r"\bdelta\b|single ?stitch|\bnos\b", re.I)
SIG = re.compile(r"\b199\d\b|\b200\d\b|'?[90]0'?s\b|single ?stitch|parking lot|bootleg|\bdelta\b|"
                 r"vintage|vtg|deadstock|giant|brockum|winterland|y2k", re.I)
GARMENT = re.compile(r"long ?sleeve|longsleeve|\bl/?s\b|hoodie|sweat ?shirt|crew ?neck|\btee\b|"
                     r"t[- ]?shirt|tank|jersey|flannel", re.I)


def era_of(text):
    y90, y00 = Y90.search(text), Y00.search(text)
    if y90 and not y00:
        return "90s"
    if y00 and not y90:
        return "00s"
    if y90 and y00:
        return "unsure"
    if SOFT90.search(text):
        return "90s"
    return "unsure"   # keep everything; undated goes here (you decide real/vintage/modern)


def kind_of(text):
    for name, rx in KIND_RULES:
        if rx.search(text):
            return name
    return "Nirvana (other)"


def notes_of(text):
    out = []
    g = GARMENT.search(text)
    if g:
        out.append(g.group(0).lower().replace("t shirt", "tee").replace("t-shirt", "tee"))
    out += list(dict.fromkeys(m.group(0).lower() for m in SIG.finditer(text)))[:3]
    return out


def rows(files=None):
    files = files or FILES
    out, seen = [], set()
    for r in A.vinted(files):
        text = f"{r['title']} {r.get('brand', '')}"
        if r["url"] in seen or r["usd"] > 50000 or r["usd"] <= 0:
            continue
        if not NIR.search(text) or NIR_NO.search(text) or A.junk(text, r.get("brand", "")):
            continue
        era = era_of(text)
        if era is None:
            continue
        seen.add(r["url"])
        out.append({**r, "kind": kind_of(text), "level": era, "notes": notes_of(text)})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Nirvana &amp; Kurt Cobain on <b>Vinted US</b> (vinted.com), read Dec 28, 2026. Tabs across the top "
       "are the <b>type</b> of shirt — Kurt Cobain, Smiley face, Nevermind, In Utero, Bleach, and "
       "Bootleg / rap / art. The <b>era menu</b> is <b style=\"color:var(--strong)\">90s</b> / "
       "<b style=\"color:var(--maybe)\">00s</b> / <b>Undated</b> (says vintage/bootleg or has an old tag but "
       "no clear year — your call). Everything Nirvana/Kurt is here; dated 90s/00s pieces sort into those "
       "buckets and the rest (undated vintage and modern reprints alike) land in Undated for you to judge. "
       "The line under each listing gives the garment and the sign I read (a 199x/"
       "200x date, single stitch, a Delta/Giant tag, bootleg, parking lot, vintage). Nothing removed for "
       "looking fake — you decide. Prices are the seller's USD price before fees. Tap a photo to open the "
       "listing.")


def main(data=None):
    data = rows() if data is None else data
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="nk")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    counts = Counter(r["kind"] for r in data)
    front = ["Kurt Cobain", "Smiley face", "Nevermind", "In Utero", "Bleach", "Bootleg / rap / art"]
    kinds = [k for k in front if k in counts] + [k for k, _ in counts.most_common() if k not in front]
    head = "Nirvana &amp; Kurt Cobain · Vinted US · 90s / 00s / undated"
    page = Path(__file__).with_name("list_page_eras.html").read_text()
    page = (page.replace("__TITLE__", "Nirvana & Kurt Cobain — Vinted US")
            .replace("__HEAD__", json.dumps(head))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Nirvana Kurt Cobain Vinted '
                        'US vintage 90s bootleg smiley face Nevermind In Utero Bleach shirts">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}), "listings")
    print("era:", Counter(r["level"] for r in d).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("price $", min(r["usd"] for r in d), "-", max(r["usd"] for r in d))
