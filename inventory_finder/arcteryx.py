"""Arc'teryx jackets across every US-shipping app I can read: Depop US, Vinted US, Mercari US,
Poshmark US. Jackets only (shells, insulated, softshell) — tees, hats, bags, pants left out.

Tabs = model family (Beta, Alpha, Atom, Gamma, Cerium, Other). Menu = app.
Usage: python -m inventory_finder.arcteryx
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import gd_allapps as GD
from . import sprites

OUT = Path("output/arcteryx")

ARC = re.compile(r"arc.?teryx|arcteryx", re.I)
JACKET = re.compile(r"jacket|shell|gore|gtx|hoody|hoodie|parka|anorak|insulated|softshell|hardshell|"
                    r"windbreaker|\bcoat\b|beta|alpha|atom|gamma|cerium|zeta|theta|proton|nuclei|"
                    r"squamish|covert|\bsv\b|\bsl\b|\blt\b|\bar\b", re.I)
NOT_JACKET = re.compile(r"\b(tee|t-?shirt|\bshirt\b|\bhat\b|\bcap\b|beanie|\bbag\b|backpack|\bpants\b|"
                        r"\bshorts\b|glove|\bsock\b|bottle|\bbelt\b|\bvest\b|shoes?|sneaker|"
                        r"norvan|footwear|running shoe|trail running|\bboots?\b|cleat|sandal)\b", re.I)

MODELS = [
    ("Beta", re.compile(r"\bbeta\b", re.I)),
    ("Alpha", re.compile(r"\balpha\b", re.I)),
    ("Atom", re.compile(r"\batom\b", re.I)),
    ("Gamma", re.compile(r"\bgamma\b", re.I)),
    ("Cerium", re.compile(r"\bcerium\b", re.I)),
]


def model_of(text):
    for name, rx in MODELS:
        if rx.search(text):
            return name
    return "Other shell / jacket"


def rows():
    out, seen = [], set()
    srcs = [
        ("depop", A.depop, sorted(glob.glob("data/crawl_arcteryx_depop/*.txt"))),
        ("vinted", A.vinted, sorted(glob.glob("data/crawl_arcteryx_vinted/*.txt"))),
        ("posh", A.poshmark, sorted(glob.glob("data/crawl_arcteryx_posh/*.txt"))),
        ("mercari", GD.mercari, sorted(glob.glob("data/crawl_arcteryx_mercari/*.txt"))),
    ]
    for app, gen, files in srcs:
        for r in gen(files):
            text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
            if r["url"] in seen or not ARC.search(text):
                continue
            if not JACKET.search(text) or NOT_JACKET.search(text):
                continue
            seen.add(r["url"])
            out.append({k: v for k, v in r.items() if k != "alt"} |
                       {"kind": model_of(text), "level": app,
                        "notes": [x for x in [r.get("size"), r.get("src", "")] if x]})
    aorder = {"depop": 0, "vinted": 1, "mercari": 2, "posh": 3}
    out.sort(key=lambda r: (aorder[r["level"]], -r["usd"]))
    return out


SUB = ("<b>Arc'teryx jackets</b> from every US-shipping app I can read — Depop US, Vinted US, Mercari US and "
       "Poshmark US. Read Dec 29, 2026. Tabs are the <b>model family</b> (Beta, Alpha, Atom, Gamma, Cerium, or "
       "other shell / jacket); the menu is the <b>app</b>. Jackets only — shells, insulated and softshell; tees, "
       "hats, bags and pants are left out. Nothing removed for looking modern or fake — you decide. Prices are "
       "the seller's USD price before fees. This is the first page of results each search renders, across many "
       "model searches. Tap a photo to open the listing.")


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, OUT / "photos", prefix="ax")
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")]
    front = ["Beta", "Alpha", "Atom", "Gamma", "Cerium", "Other shell / jacket"]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in front if k in counts]
    apps = [a for a in ("depop", "vinted", "mercari", "posh") if any(r["level"] == a for r in data)]
    lbl = {"depop": "Depop US", "vinted": "Vinted US", "mercari": "Mercari US", "posh": "Poshmark US"}
    page = Path("inventory_finder/list_page_eras.html").read_text()
    eras = '[["all","Any app"],' + ",".join(f'["{a}","{lbl[a]}"]' for a in apps) + "]"
    page = re.sub(r'const ERAS=\[.*?\];', f'const ERAS={eras};', page, count=1)
    ldict = "{" + ",".join(f'"{a}":["{lbl[a]}","strong"]' for a in apps) + "}"
    page = re.sub(r'const L=\{.*?\}\[r\.level\];', f'const L={ldict}[r.level];', page, count=1)
    page = (page.replace("__TITLE__", "Arc'teryx jackets")
            .replace("__HEAD__", json.dumps("Arc'teryx jackets · Depop · Vinted · Mercari · Poshmark (US)"))
            .replace("__SUB__", json.dumps(SUB))
            .replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", '</title><meta name="claude:search" content="Arcteryx jackets Beta Alpha '
                        'Atom Gamma Cerium gore-tex shell Depop Vinted Mercari Poshmark US">', 1)
    (OUT / "index.html").write_text(page)
    return data


if __name__ == "__main__":
    d = main()
    print("TOTAL", len({r["url"] for r in d}))
    print("model:", Counter(r["kind"] for r in d).most_common())
    print("app:", Counter(r["level"] for r in d).most_common())
    print("$", min((r["usd"] for r in d), default=0), "-", max((r["usd"] for r in d), default=0))
