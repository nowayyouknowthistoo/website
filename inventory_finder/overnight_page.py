"""Build a page showing ONLY the listings a given overnight incremental run gathered
(data/<rowdir>/new_overnight_*.json) — no re-gathering, no TinyFish, just assemble + sprite
what we already pulled. One flat page per band, newest/priciest first.
Usage: python -m inventory_finder.overnight_page <nirvana|rhcp|sade>
"""
import glob
import json
import re
import sys
from pathlib import Path
from . import sprites

CFG = {
    "nirvana": {"dir": "kurtmem_rows", "out": "kurtmem_overnight", "prefix": "no",
                "title": "Nirvana / Kurt — newly gathered (overnight)",
                "head": "Nirvana / Kurt · newly gathered overnight", "noun": "Nirvana / Kurt Cobain"},
    "rhcp": {"dir": "rhcp_rows", "out": "rhcp_overnight", "prefix": "ro",
             "title": "Red Hot Chili Peppers — newly gathered (overnight)",
             "head": "RHCP · newly gathered overnight", "noun": "Red Hot Chili Peppers"},
    "sade": {"dir": "sade_rows", "out": "sade_overnight", "prefix": "so",
             "title": "Sade — newly gathered (overnight)",
             "head": "Sade · newly gathered overnight", "noun": "Sade"},
    "smashing": {"dir": "smashing_rows", "out": "smashing_overnight", "prefix": "sp",
                 "title": "Smashing Pumpkins — newly gathered (overnight)",
                 "head": "Smashing Pumpkins · newly gathered overnight", "noun": "Smashing Pumpkins"},
    "soundgarden": {"dir": "sg_rows", "out": "sg_overnight", "prefix": "sg",
                    "title": "Soundgarden — newly gathered (overnight)",
                    "head": "Soundgarden · newly gathered overnight", "noun": "Soundgarden"},
    "dino": {"dir": "dino_rows", "out": "dino_overnight", "prefix": "dj",
             "title": "Dinosaur Jr — newly gathered (overnight)",
             "head": "Dinosaur Jr · newly gathered overnight", "noun": "Dinosaur Jr"},
}


def build(slug):
    c = CFG[slug]
    rows = []
    for f in glob.glob(f"data/{c['dir']}/new_overnight_*.json"):
        try:
            rows += json.load(open(f))
        except Exception:
            pass
    uniq = {}
    for r in rows:
        u = r.get("url")
        if u and r.get("usd"):
            uniq[u] = r
    data = [{"title": (r.get("title") or f"{c['noun']} listing").strip(),
             "brand": r.get("brand", ""), "size": r.get("size", ""), "usd": r["usd"],
             "local": r.get("local", ""), "image": r.get("image", ""), "src": r.get("src", ""),
             "where": r.get("where", ""), "url": u} for u, r in uniq.items()]

    OUT = Path(f"output/{c['out']}")
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uq = [dict(r) for r in data]
    sprites.build(uq, OUT / "photos", prefix=c["prefix"])
    sp = {r["url"]: r["sprite"] for r in uq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    data.sort(key=lambda r: -r["usd"])

    page = Path("inventory_finder/list_page_eras.html").read_text()
    page = re.sub(r'const ERAS=\[.*?\];', 'const ERAS=[["all","Any"]];', page, count=1)
    page = re.sub(r'const L=\{.*?\}\[r\.level\];', 'const L={}[r.level];', page, count=1)
    sub = (f"<b>Only</b> the {len(data)} listings our overnight run newly gathered for "
           f"<b>{c['noun']}</b> — items not already in our records — across Vinted (all country "
           "sites), Depop, Poshmark and Mercari, pulled newest-first. Prices converted to USD "
           "(seller price before fees). Nothing removed for looking modern or reprinted — you "
           "decide. Tap a photo to open the listing.")
    page = (page.replace("__TITLE__", c["title"])
            .replace("__HEAD__", json.dumps(c["head"]))
            .replace("__SUB__", json.dumps(sub))
            .replace("__KINDS__", json.dumps(["all"]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", f'</title><meta name="claude:search" content="{c["noun"]} '
                        'newly listed overnight vintage shirts marketplaces">', 1)
    (OUT / "index.html").write_text(page)
    print(slug, "TOTAL", len(data))
    return data


if __name__ == "__main__":
    build(sys.argv[1])
