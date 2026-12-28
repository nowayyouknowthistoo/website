"""Nirvana & Kurt Cobain on Vinted US, $200-900 — the same cut as the Depop page.

Reuses the Nirvana type tabs and the price-tier menu. Reads the price-filtered Vinted pulls plus
the high end of the broader Nirvana crawl, keeps $200-900, dedupes.
Usage: python -m inventory_finder.vinted_nirvana_hi
"""
import glob, json
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import sprites
from .nirvana_kurt import NIR, NIR_NO, kind_of

OUT = Path("output/vinted_nirvana_hi")
FILES = sorted(glob.glob("data/crawl_nirvana_hi/*.txt") + glob.glob("data/crawl_nirvana/*.txt"))

def tier(u): return "lo" if u < 350 else ("mid" if u < 550 else "hi")

def rows():
    out, seen = [], set()
    for r in A.vinted(FILES):
        text = f"{r['title']} {r.get('brand','')}"
        if r["url"] in seen or not (200 <= r["usd"] <= 900): continue
        if not NIR.search(text) or NIR_NO.search(text) or A.junk(text, r.get("brand","")): continue
        seen.add(r["url"])
        out.append({**r, "kind": kind_of(text), "level": tier(r["usd"]),
                    "notes": [x for x in [r.get("size"), r.get("brand")] if x]})
    out.sort(key=lambda r: -r["usd"])
    return out

SUB = ("Nirvana &amp; Kurt Cobain on <b>Vinted US</b> (vinted.com), <b>$200–900</b>, read Dec 28, 2026 — "
       "the same cut as the Depop page so you can compare. Tabs are the <b>type</b> of shirt; the menu is a "
       "<b>price tier</b> ($200–349 / $350–549 / $550–900). Prices are the seller's USD price before fees. "
       "Nothing removed for looking fake — you decide. Tap a photo to open the listing.")

def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT/"photos", prefix="vn")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp: r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    counts = Counter(r["kind"] for r in data)
    front = ["Kurt Cobain","Smiley face","Nevermind","In Utero","Bleach","Bootleg / rap / art"]
    kinds = [k for k in front if k in counts] + [k for k,_ in counts.most_common() if k not in front]
    page = Path("inventory_finder/list_page_price.html").read_text()
    page = (page.replace("__TITLE__","Nirvana & Kurt Cobain — Vinted US $200-900")
            .replace("__HEAD__", json.dumps("Nirvana &amp; Kurt Cobain · Vinted US · $200–900"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all",*kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</","<\\/")))
    page = page.replace("</title>",'</title><meta name="claude:search" content="Nirvana Kurt Cobain Vinted US 200 to 900 dollars vintage band shirts">',1)
    (OUT/"index.html").write_text(page)
    return data

if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}), "listings")
    print("tier:", Counter(r["level"] for r in d).most_common())
    print("type:", Counter(r["kind"] for r in d).most_common())
    print("price $", min(r["usd"] for r in d), "-", max(r["usd"] for r in d))
