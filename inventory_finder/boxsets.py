"""Music box sets (CD / VHS) that INCLUDE a shirt — any band, sealed or open.

Deluxe / promo / fan-club / limited-edition music box sets bundled with a t-shirt (often plus poster
+ stickers). Sold-out/archive listings kept as a catalog. Tabs = source site.
Usage: python -m inventory_finder.boxsets
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites

OUT = Path("output/boxsets")
ROWS = "data/boxsets_rows/*.json"

SUB = ("Music <b>box sets</b> — CD or VHS, any band — that come <b>with a shirt</b> (often bundled with "
       "a poster and stickers too). Sealed or open. <b>Sold-out / archive</b> listings are kept as a "
       "catalog, marked as such. Tabs are the <b>source site</b>. Prices in USD (last/sold price where "
       "sold out). Tap a photo to open the listing.")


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
            flags = []
            s = r.get("sealed")
            if s is True:
                flags.append("sealed")
            elif s is False:
                flags.append("opened")
            if str(r.get("condition", "")).lower().find("sold") >= 0 or r.get("soldout"):
                flags.append("SOLD OUT")
            out.append({"title": (r.get("title") or "Music box set with shirt").strip(),
                        "brand": r.get("brand", ""), "size": r.get("size", ""),
                        "usd": r["usd"], "local": r.get("local", ""),
                        "image": r.get("image", ""), "src": r.get("src", ""),
                        "where": r.get("where", ""), "url": url,
                        "kind": r.get("src", "other") or "other", "level": "all",
                        "notes": [x for x in [*flags, r.get("where")] if x]})
    out.sort(key=lambda r: -r["usd"])
    return out


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="bx")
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
    page = (page.replace("__TITLE__", "Music box sets that include a shirt")
            .replace("__HEAD__", json.dumps("Music box sets · CD/VHS · with a shirt"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="music box set CD VHS '
                        'with t-shirt poster stickers band deluxe promo fan club limited edition">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("source:", Counter(r["kind"] for r in d).most_common())
