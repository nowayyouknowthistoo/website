"""Nirvana & Kurt Cobain on Depop (US), $200-900, read live through TinyFish's browser.

Depop blocks our other routes, so these come from the browser rendering Depop's public search
results (same kind of public listing data as the Vinted pages). Tabs are the TYPE of shirt; the
menu is a price tier ($200-349 / $350-549 / $550-900). Depop's card price includes buyer
protection, so a few land a little above $900.

Input : data/crawl_depop_nk/*.txt   Output: output/depop_nirvana/
Usage : python -m inventory_finder.depop_nirvana
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import sprites

OUT = Path("output/depop_nirvana")
FILES = sorted(glob.glob("data/crawl_depop_nk/*.txt"))

NIR = re.compile(r"nirvana|kurt ?cobain|\bcobain\b|in utero|nevermind|smells like teen spirit|"
                 r"heart[\s-]?shaped box|come as you are|in bloom|smiley", re.I)

KIND_RULES = [
    ("Kurt Cobain", re.compile(r"kurt ?cobain|\bcobain\b", re.I)),
    ("Smiley face", re.compile(r"smiley|smile face|flower sniffin", re.I)),
    ("In Utero", re.compile(r"in utero|heart[\s-]?shaped box|\bangel\b", re.I)),
    ("Nevermind", re.compile(r"nevermind|never mind|come as you are|smells like teen spirit", re.I)),
    ("Bleach", re.compile(r"\bbleach\b|about a girl", re.I)),
    ("Bootleg / rap / art", re.compile(r"bootleg|rap tee|parking lot|single ?stitch|homemade", re.I)),
]


def tier(usd):
    if usd < 350:
        return "lo"
    if usd < 550:
        return "mid"
    return "hi"


def kind_of(text):
    for name, rx in KIND_RULES:
        if rx.search(text):
            return name
    return "Nirvana (other)"


def rows(files=None):
    files = files or FILES
    out, seen = [], set()
    for r in A.depop(files):
        text = f"{r['title']} {r.get('alt', '')} {r.get('brand', '')}"
        if r["url"] in seen or not r["usd"] or r["usd"] < 180 or r["usd"] > 980:
            continue
        if not NIR.search(text):
            continue
        seen.add(r["url"])
        title = (r["title"] or r.get("alt") or "Nirvana listing").strip().title()
        out.append({**r, "title": title, "kind": kind_of(text), "level": tier(r["usd"]),
                    "notes": [x for x in [r.get("size"), r.get("brand")] if x]})
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Nirvana &amp; Kurt Cobain on <b>Depop (US)</b>, <b>$200–900</b>, read live on Dec 28, 2026 through "
       "the browser. Tabs across the top are the <b>type</b> of shirt (Kurt Cobain, Smiley face, Nevermind, "
       "In Utero, Bleach, Bootleg/art). The menu is a <b>price tier</b> — $200–349 / $350–549 / $550–900. "
       "Depop's shown price includes buyer protection, so a few sit just over $900. This is a snapshot of the "
       "first results Depop renders per search, gathered across many search terms — it is a big sample, not "
       "every single listing (Depop loads the rest only as you scroll). Nothing removed for looking fake — "
       "you decide. Tap a photo to open the listing.")


def main(data=None):
    data = rows() if data is None else data
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="dn")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    counts = Counter(r["kind"] for r in data)
    front = ["Kurt Cobain", "Smiley face", "Nevermind", "In Utero", "Bleach", "Bootleg / rap / art"]
    kinds = [k for k in front if k in counts] + [k for k, _ in counts.most_common() if k not in front]
    head = "Nirvana &amp; Kurt Cobain · Depop US · $200–900"
    page = Path(__file__).with_name("list_page_price.html").read_text()
    page = (page.replace("__TITLE__", "Nirvana & Kurt Cobain — Depop $200-900")
            .replace("__HEAD__", json.dumps(head))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Nirvana Kurt Cobain Depop '
                        'US 200 to 900 dollars vintage band shirts">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}), "listings")
    print("tier:", Counter(r["level"] for r in d).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("price $", min(r["usd"] for r in d), "-", max(r["usd"] for r in d))
