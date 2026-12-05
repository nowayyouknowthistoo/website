"""Original-90s Nirvana / Kurt Cobain clothing on Vinted that can reach a US address, with photos.

Vinted's own shipping only links the US and UK (and the UK with Australia), so the page has two parts:
  * "us":  listings shown on vinted.com (US sellers) - normal checkout to a US address.
  * "uk":  listings shown on vinted.co.uk from UK / Australian sellers - checkout to a UK address (forwarder).

Inputs: saved search pages in data/vinted/era/ (keyword searches such as "nirvana single stitch"; Vinted search
also matches the description, so a hit means the word is in the title or the description) and data/vinted/full/
(price-banded "nirvana" / "kurt cobain" crawls). Output: output/vinted90s/nirvana_90s.html + photo sheets.
"""
import glob
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

from .sprites import build as build_sprites
from .vinted_parse import parse

OUT = Path("output/vinted90s")
GBP_USD = 1.2810  # rate Vinted used between the two sites on Dec 5 2026

BAND = re.compile(r"nirvana|cobain", re.I)
NOT_APPAREL = re.compile(r"\b(ring|necklace|pendant|bracelet|earrings|poster|wallet|patch|backpatch|pin|badge|vinyl|cd|lp|"
                         r"cassette|mug|sticker|buckle|sunglasses|glasses|cardigan|shoes|sneakers|boots|converse|vans|watch|bag|backpack|tote|jeans|pants|"
                         r"trousers|shorts|skirt|dress|blanket|flag|tapestry|book|magazine|lighter|keychain)\b", re.I)
MODERN = re.compile(r"re-?print|remake|repro|replica|fan ?made|inspired|vintage[- ]style|retro[- ]style|\bstyle\b|"
                    r"custom|handmade|hand made|diy|upcycl|reworked|brand new|bnwt|new with tags|nwt\b|"
                    r"printed tag|print(ed)? label|classic fit|not vintage|\(new\)|- new\b|\bnew$|\b20[0-2]\d\b|y2k|2000s|00s\b", re.I)
MODERN_BRAND = re.compile(r"h&m|primark|zara|pull ?& ?bear|bershka|urban outfitters|bdg|topshop|asos|boohoo|shein|uniqlo|"
                          r"cotton on|hot topic|amplified|rock ?off|live nation|difuzed|merch traffic|forever 21|old navy|"
                          r"spencer|supreme|r13|revenge|marc jacobs|pleasures|number \(n\)ine|bravado|cider|romwe|"
                          r"tultex|free people|daydreamer|american vintage|rockvolution|junk food|trunk ltd|bioworld|kid dangerous|rags ?72|"
                          r"lucky brand|abercrombie|american eagle|\bgap\b|new look|river island|next\b|george\b|tu\b|f&f|matalan|target|walmart|kohl|aeropostale", re.I)
OTHER_BAND = re.compile(r"metallica|smashing pumpkins|foo fighters|pearl jam|soundgarden|alice in chains|guns n|hole\b|"
                        r"sonic youth|mudhoney|green day|pantera|slayer|megadeth|korn|tool\b", re.I)
OWN = re.compile(r"nirvana|cobain|nevermind|utero|bleach|incesticide|unplugged|smiley", re.I)

# evidence in the title
TITLE_EV = [("90s", r"(vintage|vtg|true|late|early|mid|original|from the|\bog|authentic|real)\W+(19)?90'?s|^\W*(19)?90'?s|"
                    r"(19)?90'?s\W+(vintage|original|single|bootleg|nirvana|kurt|tour|era)|1990s|nineties"), ("dated 199x", r"\b199\d\b|\b(?:19)?9[1-6]\b(?=.*(tour|tee|shirt))"),
            ("single stitch", r"single[- ]?stitch"), ("Giant tag", r"\bgiant\b"), ("Brockum", r"brockum"),
            ("Winterland", r"winterland"), ("Screen Stars", r"screen ?stars"), ("Tultex", r"tultex"),
            ("Anvil", r"\banvil\b"), ("Hanes Beefy", r"beefy"), ("Fruit of the Loom", r"fruit of the loom|\bfotl\b"),
            ("euro tag", r"euro ?tag"), ("made in USA", r"made in (the )?usa"), ("bootleg", r"bootleg"),
            ("rap tee", r"rap tee"), ("Sub Pop", r"sub ?pop"), ("parking lot", r"parking lot|lot tee|lot shirt"),
            ("concert", r"concert|bought at (the )?(gig|show)"), ("record shop", r"record (shop|store)"),
            ("memorial 1994", r"1967\s*-\s*1994|memorial"), ("original", r"\boriginal\b|\bog\b|authentic")]
TAG_BRANDS = re.compile(r"^(giant|brockum|winterland|screen stars|tultex|anvil|murina|signal|oneita|stedman|delta|"
                        r"changes|hanes|fruit of the loom|jerzees|sportswear|sol's|hanes beefy|blue grape|liquid blue|"
                        r"m&o knits|spring ford|nutmeg|salem)", re.I)
STRONG_TAG = re.compile(r"^(giant|brockum|winterland|screen stars|murina|signal|oneita|changes|blue grape|nutmeg|salem)", re.I)
TAG_GONE = re.compile(r"tag(s)? (removed|cut|missing|gone)|(no|cut|missing|removed) (neck )?(tag|label)|tagless|"
                      r"label removed|without (a )?tag", re.I)
# keyword searches whose hit (title or description) is specific evidence
SPECIFIC_Q = {"single stitch": "single stitch", "bootleg": "bootleg", "1991": "1991", "1992": "1992", "1993": "1993",
              "1994": "1994", "1995": "1995", "1996": "1996", "giant": "Giant", "brockum": "Brockum",
              "winterland": "Winterland", "screen stars": "Screen Stars", "anvil": "Anvil", "tultex": "Tultex",
              "fruit of the loom": "Fruit of the Loom", "hanes": "Hanes", "made in usa": "made in USA",
              "euro tag": "euro tag", "sub pop": "Sub Pop", "record store": "record shop", "record shop": "record shop",
              "parking lot": "parking lot", "bought at concert": "bought at concert", "bought in 90s": "bought in the 90s",
              "incesticide": "Incesticide", "vestibule": "Vestibule", "flipper": "Flipper", "90s": "90s", "1990s": "90s",
              "rap tee": "rap tee"}
SPECIFIC_Q = {k: v for k, v in SPECIFIC_Q.items() if k not in ("90s", "1990s")}
# description hits that point at a 90s blank or construction (not just a year printed in the design)
# Tultex was relaunched as a modern blank (~2016) and 90s Nirvana merch rarely used it: treated as modern.
DESC_STRONG = {"single stitch", "Giant", "Brockum", "Winterland", "Screen Stars", "euro tag", "made in USA"}
TAG_GONE_Q = {"tag removed", "no tag", "tag cut", "missing tag", "tagless"}
KIND = [("hat", r"\bcap\b|snapback|hat\b|beanie"), ("hoodie / sweat", r"hoodie|sweat|crewneck|jumper|pullover|fleece"),
        ("long sleeve", r"long ?sleeve|longsleeve|\bls\b"), ("tee", r"")]


def _round(v):
    return round(v * 100) % 100 in (0, 50, 99, 95)


def load():
    items, seen, hits = {}, defaultdict(set), defaultdict(set)
    files = glob.glob("data/vinted/era/*.json") + glob.glob("data/vinted/full/*.json") + glob.glob("data/vinted/uk/*.json")
    for f in files:
        for r in json.load(open(f)).get("results", []):
            site = re.search(r"vinted\.([a-z.]+)/", r["url"]).group(1)
            if site not in ("com", "co.uk"):
                continue
            q = unquote(re.search(r"search_text=([^&]+)", r["url"]).group(1)).lower()
            q = re.sub(r"^(nirvana|kurt cobain) ?", "", q)
            for iid, it in parse(r["text"], site).items():
                seen[iid].add(site)
                if q:
                    hits[iid].add(q)
                if iid not in items or site == "com":   # keep the US view (USD price) when a listing is on both
                    items[iid] = it
    return items, seen, hits


def classify(it, sites, qhits):
    title, brand = it["title"], it["brand"]
    text = f"{title} {brand}"
    if not BAND.search(title) or NOT_APPAREL.search(title):
        return None
    if re.search(r"sweater|knit|cardigan|flannel|mohair|jumper", title, re.I) and not re.search(r"nirvana", title, re.I):
        return None   # "Kurt Cobain style" knitwear, not band merch
    if OTHER_BAND.search(title) and not OWN.search(title):
        return None
    if MODERN.search(title) or MODERN_BRAND.search(brand) or re.search(r"live ?'?93|live ?’93", title, re.I):
        return None
    ev_title = [name for name, p in TITLE_EV if re.search(p, title, re.I)]
    ev_desc = sorted({SPECIFIC_Q[q] for q in qhits if q in SPECIFIC_Q} - set(ev_title))
    tag = brand if TAG_BRANDS.search(brand or "") else ""
    tag_gone = bool(TAG_GONE.search(title)) or bool(qhits & TAG_GONE_Q)
    vint = bool(re.search(r"vintage|vtg|\bold\b", title, re.I))
    hard_title = [e for e in ev_title if e in ("90s", "single stitch", "Giant tag", "Brockum", "Winterland", "Screen Stars",
                                              "euro tag", "made in USA", "Hanes Beefy")]
    soft_title = [e for e in ev_title if e not in hard_title]
    d_strong = [e for e in ev_desc if e in DESC_STRONG]
    tag_gone = tag_gone and (vint or bool(d_strong) or bool(hard_title) or bool(TAG_GONE.search(title)))
    desc_noyear = [e for e in ev_desc if not re.fullmatch(r"199\d", e)]
    memorial = bool(re.search(r"memorial|1967\s*-\s*1994|r\.?i\.?p|rest in peace|\b1994\b", title, re.I)) or "memorial" in qhits
    if (hard_title or STRONG_TAG.search(brand or "") or (vint and d_strong) or len(d_strong) >= 2 or (memorial and vint)
            or ("Anvil" in ev_title + [tag] and vint) or ("Fruit of the Loom" in ev_title and vint)):
        level = "strong"
    elif memorial or d_strong or (tag and vint) or (soft_title and (vint or desc_noyear)) or (vint and desc_noyear) or tag_gone:
        level = "possible"
    else:
        return None
    # section: on vinted.com = US seller; UK-site-only listings whose GBP price is a converted round USD price are
    # US sellers not caught by the US crawl, so they also go to the US section.
    if "com" in sites:
        sec, usd = "us", it["price"]
    else:
        gbp = it["price"]
        usd = round(gbp * GBP_USD, 2)
        sec = "us" if (_round(usd) and not _round(gbp)) else "uk"
    kind = next(k for k, p in KIND if re.search(p, title, re.I))
    flags = []
    if memorial:
        flags.append("1994 / memorial")
    if re.search(r"concert|gig", title, re.I) or "bought at concert" in qhits:
        flags.append("bought at concert")
    if re.search(r"record (shop|store)", title, re.I) or qhits & {"record store", "record shop"}:
        flags.append("record shop")
    if re.search(r"parking lot|\blot\b", title, re.I) or "parking lot" in qhits:
        flags.append("parking lot / lot")
    if "bootleg" in ev_title or "bootleg" in qhits:
        flags.append("bootleg")
    return {"title": title, "brand": brand, "size": it["size"], "condition": it["condition"], "kind": kind,
            "usd": round(usd), "local": f"£{it['price']:g}" if sec == "uk" and "com" not in sites else f"${it['price']:g}",
            "sec": sec, "level": level, "ev_title": ev_title, "ev_desc": ev_desc, "tag": tag, "tag_gone": tag_gone,
            "flags": flags, "image": it["image"],
            "url": ("https://www.vinted.com" if sec == "us" else "https://www.vinted.co.uk") + it["path"]}


def rows():
    items, seen, hits = load()
    out = [r for iid, it in items.items() if (r := classify(it, seen[iid], hits[iid]))]
    out.sort(key=lambda r: (r["level"] != "strong", r["usd"]))
    return out


def main():
    data = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    build_sprites(data, OUT / "photos")
    for r in data:
        r.pop("image")
    page = Path(__file__).with_name("vinted_90s.html").read_text().replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    (OUT / "nirvana_90s.html").write_text(page)
    return data


if __name__ == "__main__":
    from collections import Counter
    d = rows()
    print(len(d), Counter((r["sec"], r["level"]) for r in d), Counter(r["tag_gone"] for r in d))
