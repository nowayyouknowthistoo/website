"""New-old-stock (NOS) / deadstock 90s shirts — acid house, rave, 90s art, music, novelty.

Explicitly NOS/deadstock-labeled vintage tees (stained-but-NOS kept, stain noted in condition).
Tabs = source site. Usage: python -m inventory_finder.nos
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

OUT = Path("output/nos")
ROWS = "data/nos_rows/*.json"

SUB = ("<b>New old stock</b> / deadstock 90s shirts — never worn, still labeled NOS. 90s art, acid "
       "house / rave / smiley, music and novelty graphics, plus genuine deadstock blanks. A few are "
       "<b>stained from storage</b> but sold as NOS — kept, with the stain noted. Tabs are the "
       "<b>source site</b>. Prices in USD. Tap a photo to open the listing.")


def rows():
    out, seen = [], set()
    for f in sorted(glob.glob(ROWS)):
        try:
            data = json.load(open(f))
        except Exception:
            continue
        for r in data:
            url = r.get("url", "")
            if not url or url in seen or not r.get("usd"):
                continue
            seen.add(url)
            out.append({"title": (r.get("title") or "NOS 90s shirt").strip(),
                        "brand": r.get("brand", ""), "size": r.get("size", ""),
                        "usd": r["usd"], "local": r.get("local", ""),
                        "image": r.get("image", ""), "src": r.get("src", ""),
                        "where": r.get("where", ""), "url": url,
                        "kind": r.get("src", "other") or "other", "level": "all",
                        "notes": [x for x in [r.get("condition"), r.get("size"), r.get("where")] if x]})
    out.sort(key=lambda r: -r["usd"])
    return out


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="ns")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    kinds = [k for k, _ in Counter(r["kind"] for r in data).most_common()]
    page = Path("inventory_finder/list_page_eras.html").read_text()
    page = re.sub(r'const ERAS=\[.*?\];', 'const ERAS=[["all","Any"]];', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];', 'const L={}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "NOS / deadstock 90s shirts")
            .replace("__HEAD__", json.dumps("New old stock · deadstock 90s shirts"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="NOS new old stock '
                        'deadstock 90s vintage shirt acid house rave smiley art novelty eBay Etsy">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("source:", Counter(r["kind"] for r in d).most_common())
