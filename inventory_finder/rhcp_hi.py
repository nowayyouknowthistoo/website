"""Red Hot Chili Peppers on Depop and Vinted US, $200-900 — same format as the Nirvana pages.

Depop: public search read via TinyFish browser. Vinted US: price-filtered search.
Tabs = type of shirt; menu = price tier ($200-349 / $350-549 / $550-900).
Usage: python -m inventory_finder.rhcp_hi
"""
import glob, json, re
from collections import Counter
from pathlib import Path
from . import bands_all_page as A
from . import sprites

RH = re.compile(r"red hot chili|chili peppers|\brhcp\b|blood sugar sex magik|californication|"
                r"by the way|one hot minute|mother'?s milk|anthony kiedis|frusciante|"
                r"under the bridge|give it away|otherside|stadium arcadium", re.I)
RH_NO = re.compile(r"flea market|flea collar|chili recipe|chili cook|hot sauce", re.I)

KIND_RULES = [
    ("Blood Sugar Sex Magik", re.compile(r"blood sugar|bssm|give it away|under the bridge", re.I)),
    ("Californication", re.compile(r"californication", re.I)),
    ("By the Way", re.compile(r"by the way", re.I)),
    ("One Hot Minute", re.compile(r"one hot minute", re.I)),
    ("Mother's Milk", re.compile(r"mother'?s milk", re.I)),
    ("Asterisk logo", re.compile(r"asterisk|star logo|\bstar\b", re.I)),
    ("Bootleg / rap / art", re.compile(r"bootleg|rap tee|parking lot|single ?stitch|homemade", re.I)),
]


def tier(u):
    return "lo" if u < 350 else ("mid" if u < 550 else "hi")


def kind_of(text):
    for name, rx in KIND_RULES:
        if rx.search(text):
            return name
    return "RHCP (other)"


FRONT = ["Blood Sugar Sex Magik", "Californication", "By the Way", "One Hot Minute",
         "Mother's Milk", "Asterisk logo", "Bootleg / rap / art"]


def build(parser, files, outdir, prefix, where_sub, meta):
    data, seen = [], set()
    for r in parser(files):
        text = f"{r['title']} {r.get('alt','')} {r.get('brand','')}"
        if r["url"] in seen or not r["usd"] or not (180 <= r["usd"] <= 980):
            continue
        if not RH.search(text) or RH_NO.search(text) or A.junk(text, r.get("brand", "")):
            continue
        seen.add(r["url"])
        title = (r["title"] or r.get("alt") or "RHCP listing").strip()
        if parser is A.depop:
            title = title.title()
        data.append({**r, "title": title, "kind": kind_of(text), "level": tier(r["usd"]),
                     "notes": [x for x in [r.get("size"), r.get("brand")] if x]})
    data.sort(key=lambda r: -r["usd"])
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    sprites.CELL, sprites.PER_SHEET = 120, 200
    uniq = [dict(r) for r in {r["url"]: r for r in data}.values()]
    sprites.build(uniq, out / "photos", prefix=prefix)
    sp = {r["url"]: r["sprite"] for r in uniq if r.get("sprite")}
    for r in data:
        r.pop("image", None)
        if r["url"] in sp:
            r["sprite"] = sp[r["url"]]
    data = [r for r in data if r.get("sprite")] + [r for r in data if not r.get("sprite")]
    counts = Counter(r["kind"] for r in data)
    kinds = [k for k in FRONT if k in counts] + [k for k, _ in counts.most_common() if k not in FRONT]
    page = Path("inventory_finder/list_page_price.html").read_text()
    page = (page.replace("__TITLE__", meta[0]).replace("__HEAD__", json.dumps(meta[1]))
            .replace("__SUB__", json.dumps(where_sub)).replace("__KINDS__", json.dumps(["all", *kinds]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    page = page.replace("</title>", f'</title><meta name="claude:search" content="{meta[2]}">', 1)
    (out / "index.html").write_text(page)
    return data


DEPOP_SUB = ("Red Hot Chili Peppers on <b>Depop (US)</b>, <b>$200–900</b>, read live Dec 28, 2026 through the "
             "browser. Tabs are the <b>type</b> of shirt; the menu is a <b>price tier</b>. Depop's shown price "
             "includes buyer protection, so a few sit just over $900. First results Depop renders per search, "
             "gathered across many terms — a big sample, not every listing. Nothing removed for looking fake — "
             "you decide. Tap a photo to open the listing.")
VINTED_SUB = ("Red Hot Chili Peppers on <b>Vinted US</b> (vinted.com), <b>$200–900</b>, read Dec 28, 2026. Tabs "
              "are the <b>type</b> of shirt; the menu is a <b>price tier</b>. Prices are the seller's USD price "
              "before fees. Nothing removed for looking fake — you decide. Tap a photo to open the listing.")


def main():
    d = build(A.depop, sorted(glob.glob("data/crawl_depop_rhcp/*.txt")), "output/rhcp_depop", "rd",
              DEPOP_SUB, ("Red Hot Chili Peppers — Depop $200-900", "Red Hot Chili Peppers · Depop US · $200–900",
                          "Red Hot Chili Peppers Depop US 200 to 900 dollars vintage band shirts"))
    v = build(A.vinted, sorted(glob.glob("data/crawl_vinted_rhcp/*.txt")), "output/rhcp_vinted", "rv",
              VINTED_SUB, ("Red Hot Chili Peppers — Vinted US $200-900", "Red Hot Chili Peppers · Vinted US · $200–900",
                           "Red Hot Chili Peppers Vinted US 200 to 900 dollars vintage band shirts"))
    print("DEPOP", len({r["url"] for r in d}), "| VINTED", len({r["url"] for r in v}))
    for name, x in (("depop", d), ("vinted", v)):
        if x:
            print(name, "tier", Counter(r["level"] for r in x).most_common(),
                  "type", Counter(r["kind"] for r in x).most_common(3),
                  "$", min(r["usd"] for r in x), "-", max(r["usd"] for r in x))
    return d, v


if __name__ == "__main__":
    main()
