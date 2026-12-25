"""Sub Pop era merchandise, everything: tees to posters, hats, jackets and promos, for every 1988-99 Sub Pop band, the
label itself, and the rare pieces from the collector notes. Sources: Poshmark via GitHub (data/merch/*.jsonl), Vinted,
Depop, Mercari, Poshmark Canada and European classifieds (data/crawl47), and web-search links (data/merch/web.json).
Nothing is removed for looking modern or fake.

Usage: python -m inventory_finder.merch_all   Output: output/merch_all/
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import labels_pumpkins_all as L
from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .new_dec25 import designs
from .newest_sort import patch_page, collapse

OUT = Path("output/merch_all")
EXTRA = [("Sub Pop", n, False, re.compile(p, re.I)) for n, p in (
    ("Alice in Chains", r"alice in chains"), ("Mother Love Bone", r"mother love bone"),
    ("Coffin Break", r"coffin break"), ("Skin Yard", r"skin yard"), ("Citizen Dick", r"citizen dick"))]
L.BANDS = [b for b in L.BANDS if b[0] == "Sub Pop"] + EXTRA
L.SEARCH = "data/merch/web.json"
LABEL = re.compile(r"\bsub ?pop\b", re.I)
RARE, WEB, LBL = "Rare design match (check photo)", "Web search links (no photo)", "Sub Pop label items"
TYPES = [("Posters and flyers", r"poster|flyer|affiche|plakat|manifesto|locandina|affiche"),
         ("Jackets", r"jacket|\bcoat\b|windbreaker|blouson|jacke|giacca|veste\b|chaqueta|anorak|parka"),
         ("Hats", r"\bhat\b|\bcap\b|beanie|snapback|m[üu]tze|casquette|berretto|gorra"),
         ("Hoodies and sweatshirts", r"hoodie|hooded|sweatshirt|crew ?neck|sweater|pull\b|felpa|sudadera|kapuzen"),
         ("Long sleeves", r"long ?sleeve|\bl/s\b|langarm|manches longues|manica lunga|manga larga"),
         ("Records, CDs and tapes", r"vinyl|\blps?\b|\bcds?\b|cassette|\b7\s?[\"”]|\b12\s?[\"”]|record\b|single\b(?! stitch)|\bep\b"),
         ("Promos, stickers, passes and paper", r"promo|sticker|press kit|postcard|\bphoto\b|patch|\bpin\b|badge|button|"
                                                r"ticket|backstage|setlist|magazine|zine|catalog|sampler"),
         ("Tees and tanks", r"\btee\b|t-?shirt|shirt|\btop\b|tank|jersey|camiseta|maglietta|single stitch")]
TYPES = [(n, re.compile(p, re.I)) for n, p in TYPES]
OTHER = "Other items"


def posh():
    for f in sorted(glob.glob("data/merch/*.jsonl")):
        for line in open(f):
            d = json.loads(line)
            st = L.POSH_STATUS.get(d["status"])
            yield {"title": d["title"], "brand": d["brand"], "size": d["size"], "image": d["photo"], "local": "",
                   "condition": "new with tags" if d["condition"] == "nwt" else "",
                   "usd": round(float(d["price"] or 0)), "src": "Poshmark US",
                   "where": "Poshmark US · ships within the US",
                   "url": f"https://poshmark.com/listing/{d['id']}", "_notes": [st] if st else []}


def market():
    yield from posh()
    for r in R.gather(sorted(glob.glob("data/crawl47/*.txt"))):
        r.pop("alt", None)
        yield dict(r, _notes=[])


def rows():
    rules, by = designs(), {}
    web = (dict(r) for r, _ in L.web_rows())
    for gen in (market(), web):
        for r in gen:
            t = r["title"]
            isweb = r.pop("_web", False)
            notes = r.pop("_notes", [])
            key = re.sub(r"^(https?://)www\.", r"\1", r["url"]).rstrip("/")
            pm = re.search(r"poshmark\.com/listing/(?:.*-)?([0-9a-f]{24})$", key)
            key = pm.group(1) if pm else key
            if key in by:
                continue
            look = f"{t} {r.get('brand', '')}"
            bands = [b for _, b in L.which_bands(look)]
            old = re.search(r"vintage|\bvtg\b|\b9\d'?s\b|\b(19)?9[0-7]\b|\b1988\b|\b1989\b|single stitch", t, re.I)
            hit = [n for n, rx in rules if old and rx.search(re.sub(r"crew ?neck|j\.? ?crew", " ", t, flags=re.I))]
            label = bool(LABEL.search(look))
            if not (bands or hit or label):
                continue
            kind = next((n for n, rx in TYPES if rx.search(t)), OTHER)
            kinds = ([RARE] if hit else []) + [kind] + ([LBL] if label else []) + bands + ([WEB] if isweb else [])
            r["usd"] = int(r.get("usd") or 0)
            kinds.append("$50 and over" if r["usd"] >= 50 else "Under $50")
            r.update(level="", notes=[kind] + (["possible: " + hit[0]] if hit else []) + notes)
            by[key] = [dict(r, kind=k) for k in dict.fromkeys(kinds)]
    return sorted((x for v in by.values() for x in v), key=lambda r: -r["usd"])


SUB = ("Sub Pop era merchandise of every kind (Dec 25): tees, long sleeves, hoodies, jackets, hats, posters, promos and "
       "records for every 1988-99 Sub Pop band, the label, and the rare pieces in your collector notes: __N__ items. From "
       "Poshmark US and Canada, Vinted (9 country sites), Depop, Mercari US, European classifieds and web-search links "
       "(eBay, Etsy, Grailed, auction houses, vintage shops; no photo). Some are new merch or bootlegs, some web links are "
       "sold, and ordinary-word band names can catch other things: nothing is removed, you decide. 'Rare design match' "
       "only means the title matches. Prices are the seller's price in USD; 0 or ? means see the listing.")


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Sub Pop era merch, everything", "Sub Pop era: every band, every kind of item",
           SUB.replace("__N__", f"{n:,}"), prefix="me")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    have = set(json.loads(m.group(1)))
    counts = Counter(r["kind"] for r in d)
    head = ["all", RARE, "Posters and flyers", "Jackets", "Hats", "Promos, stickers, passes and paper", "Tees and tanks",
            "Long sleeves", "Hoodies and sweatshirts", "Records, CDs and tapes", OTHER, LBL, WEB,
            "$50 and over", "Under $50"]
    order = head + [k for k, _ in counts.most_common() if k not in head]
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    page = page.replace('<div class="price">$${r.usd}', '<div class="price">${r.usd?"$"+r.usd:"?"}')
    page = page.replace("</title>", '</title><meta name="claude:search" content="Sub Pop band merchandise: shirts, '
                        'posters, hats, jackets, promos listings">', 1)
    (OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}
    print("TOTAL", len(u))
    print(Counter(r["kind"] for r in d).most_common(30))
    print(Counter(r["src"] if not r["src"].startswith("Shop") else "Shops" for r in u.values()).most_common())
