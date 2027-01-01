"""Rage Against the Machine shirts — vintage priority, any era. Tabs = source site.
Usage: python -m inventory_finder.ratm
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

OUT = Path("output/ratm")
ROWS = "data/ratm_rows/*.json"

SUB = ("<b>Rage Against the Machine</b> shirts from across the secondhand market — vintage tour tees "
       "first, but all eras kept. Tabs are the <b>source site</b>. Prices in USD. Tap a photo to open "
       "the listing.")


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
            out.append({"title": (r.get("title") or "Rage Against the Machine shirt").strip(),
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
    sprites.build(uniq, OUT / "photos", prefix="ra")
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
    page = (page.replace("__TITLE__", "Rage Against the Machine — shirts")
            .replace("__HEAD__", json.dumps("Rage Against the Machine · shirts"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Rage Against the Machine '
                        'RATM vintage shirt tour tee Evil Empire Battle of Los Angeles eBay Grailed">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("source:", Counter(r["kind"] for r in d).most_common())
