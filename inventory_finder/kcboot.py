"""Kurt Cobain / Nirvana BOOTLEG + MEMORIAL shirts — NEW finds only (unofficial/vintage).

Only unofficial bootlegs, 1967-1994 memorials and vintage unlicensed graphics — and only listings
that are NOT already on any earlier page (deduped against all of data/ and output/ via seen.py, so
nothing from the 1,310-listing memorial page repeats). Tabs = source site.
Usage: python -m inventory_finder.kcboot
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import sprites, seen

OUT = Path("output/kcboot")
ROWS = "data/kcboot_rows/*.json"

SUB = ("Nirvana / Kurt Cobain <b>bootlegs &amp; 1967&ndash;1994 memorials</b> — unofficial and vintage "
       "graphics only, no licensed/retail merch. <b>Every listing here is new</b>: none appear on the "
       "earlier memorial page (deduped against everything gathered before). Tabs are the <b>source "
       "site</b>. Prices in USD. Tap a photo to open the listing.")


def rows():
    own = glob.glob(ROWS)
    hist = seen.history_ids(exclude_json=own, exclude_output_dirs=["kcboot"])
    out, seen_urls = [], set()
    for f in sorted(own):
        try:
            data = json.load(open(f))
        except Exception:
            continue
        for r in data:
            url = r.get("url", "")
            if not url or url in seen_urls or not r.get("usd"):
                continue
            if seen.iid(url) in hist:   # already shown on an earlier page — skip
                continue
            seen_urls.add(url)
            out.append({"title": (r.get("title") or "Nirvana bootleg / memorial shirt").strip(),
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
    sprites.build(uniq, OUT / "photos", prefix="kb")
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
    page = (page.replace("__TITLE__", "Nirvana / Kurt bootlegs & memorials — new finds")
            .replace("__HEAD__", json.dumps("Nirvana / Kurt · bootlegs &amp; memorials · new finds"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Nirvana Kurt Cobain '
                        'bootleg memorial 1967 1994 unofficial vintage single stitch new finds eBay Grailed">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("source:", Counter(r["kind"] for r in d).most_common())
