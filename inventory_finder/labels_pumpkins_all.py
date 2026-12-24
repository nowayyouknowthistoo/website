"""Smashing Pumpkins long sleeves / hoodies / sweatshirts, plus tees and long sleeves for every band on
Sub Pop (1989-99), K Records and Sarah Records (rosters in data/labels/rosters_89_99.json).

Sources: Depop, Mercari US, Poshmark US + Canada (Pumpkins only) read on Dec 24 (data/crawl45), plus web-search
hits (eBay, Grailed, Etsy, vintage shops) saved in data/crawl45/search_results.json.

Usage: python -m inventory_finder.labels_pumpkins_all   Output: output/labels_pumpkins_all/
"""
import glob
import html
import json
import re
import tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

from . import bands_all_page as A
from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .newest_sort import collapse, patch_page
from .nirvana_ls_all import HOOD, LS, NOT_GARMENT, SCAM, SHORT, SWEAT

OUT = Path("output/labels_pumpkins_all")
FILES = sorted(glob.glob("data/crawl45/*.txt"))
SEARCH = "data/crawl45/search_results.json"
ROSTER = json.load(open("data/labels/rosters_89_99.json"))
LABELS = ["Sub Pop", "K Records", "Sarah Records"]
SP = re.compile(r"smashing ?pumpkins?|billy corgan|corgan|\bzero\b.*pumpkin|pumpkin.*\bzero\b", re.I)
TEE = re.compile(r"\btee\b|t-?shirt|shirt|camiseta|maglietta|\btop\b|jersey|ringer|single stitch", re.I)
CONTEXT = re.compile(r"band|tour|records?|sub ?pop|k rec|sarah|olympia|seattle|grunge|indie|twee|shoegaze|"
                     r"punk|riot grrr?l|19[89]\d|\b9\d\b|90'?s|80'?s|vintage|vtg|promo|concert|album|single stitch",
                     re.I)
LS_K, HOOD_K, SW_K, ZERO_K = "Pumpkins long sleeve", "Pumpkins hoodie", "Pumpkins sweatshirt / crewneck", \
    "Pumpkins Zero shirts"
SP_CHECK = "Pumpkins, not labelled long sleeve (check photo)"
WEB = "Web search finds (link only, no photo)"
OVER, UNDER = "$50 and over", "Under $50"
NEW_MERCH = {"megamart.subpop.com", "krecs.com", "shop.krecs.com", "store.smashingpumpkins.com", "shop.bikinikill.com",
             "bifocalmedia.com", "psyne.co", "altosaxo.net", "nightchannels.com", "public-laundry.com",
             "printerval.com", "tokopyramid.com", "islacorner.com", "us.shein.com", "he.aliexpress.com",
             "skepwax.myshopify.com", "greenslimeshop.com"}
REPRINT = {"5mv.com": "shop sells new reprints (\"new vintage\")"}


ALSO_GENERIC = {"Cat Butt", "Fifth Column", "Earth", "The Wake", "Swallow", "Truly", "Pond", "Hazel", "Orlando",
                "Nebula", "Plexi", "Grifters", "Karp", "Codeine", "Seaweed"}
SCENE = re.compile(r"sub ?pop|k rec|sarah rec|olympia|seattle|grunge|riot grrr?l|twee|indie ?pop|shoegaz|c86|"
                   r"bristol|indie rock|noise rock|lo-?fi", re.I)


def band_res():
    out = []
    for label in LABELS:
        for name in ROSTER[label]:
            generic = name.endswith("*") or name in ALSO_GENERIC
            base = name.rstrip("*")
            if base in ("K Records", "Sarah Records", "International Pop Underground"):
                pat = re.escape(base).replace(r"\ ", r"\s*")
            else:
                b = re.sub(r"^The ", "", base)
                pat = r"\b(the\s*)?" + re.escape(b).replace(r"\ ", r"[\s\-]*").replace(r"\.", r"\.?") + r"\b"
            out.append((label, base, generic, re.compile(pat, re.I)))
    return out


BANDS = band_res()
# other bands / phrases that share a generic roster word
OTHER = re.compile(r"sister hazel|hazel eyes|clarkson|black hole|hole in|small holes?|holes?\b(?! band)|pin ?hole|arm ?hole|"
                   r"earth,? wind|iced earth|wave to earth|enterprise earth|scorching the earth|earth planet|"
                   r"earth day|planet earth|show on earth|winged earth|alternative earth|house of blues|rip ?n ?dip|mother earth|swallow the sun|swallow (it|this|your)|swallow tattoo|"
                   r"across the pond|yours truly|truly madly|grifters? (inc|band tee)?\b(?=.*film)|big chief tablet|"
                   r"heavenly (bodies|hirani|father)|orlando (magic|florida|fl\b)|aberdeen (fc|scotland)|"
                   r"nebula (award)|earth crisis|shelley duvall|springfield|tramway|hovercraft (pilot)|"
                   r"jale bebek|codeine (crazy|future)|plexi ?glass|the wake (of|up)|seaweed (wrap|snack)", re.I)


def which_bands(t):
    hits = []
    for label, base, generic, rx in BANDS:
        if generic and base == "Hole":
            ok = re.search(r"courtney|hole (band|live through|celebrity skin|doll parts|pretty on|heart|tour|"
                           r"vintage|90s|1994|1995|1998|t-?shirt|tee|shirt)", t, re.I) and not \
                re.search(r"black hole|small hole|hole in|pin ?hole", t, re.I)
            if ok:
                hits.append((label, base))
            continue
        if not rx.search(t):
            continue
        strong = re.search(rx.pattern + r"[\s\-]*(band|tour|logo)\b", t, re.I) or SCENE.search(rx.sub(" ", t))
        if not generic or (strong and not OTHER.search(t)):
            hits.append((label, base))
    return hits


def sp_garment(t):
    if HOOD.search(t):
        return HOOD_K
    if LS.search(t) and not SHORT.search(t):
        return LS_K
    if SWEAT.search(t):
        return SW_K
    return None


def web_rows():
    ok = re.compile(r"ebay\.[a-z.]+/itm/|grailed\.com/listings/|etsy\.com/(\w+/)?listing/|poshmark\.com/listing/|"
                    r"reversible\.com/user/.*/listings/|mercari\.com/.*items/|/products?/|/product-page/|"
                    r"/shop/p/|/sold/p/|worthpoint\.com/worthopedia/|defunkd\.com/", re.I)
    for r in json.load(open(SEARCH)):
        url, title = r["url"].split("?srsltid")[0], html.unescape(r["title"])
        host = urlparse(url).netloc.removeprefix("www.")
        if host in SCAM or not ok.search(url) or "japan.us.mercari" in host:
            continue
        snip = r.get("snippet", "")
        m = re.search(r"(?:Price: |US )?\$([\d,]+(?:\.\d\d)?)", snip) or re.search(r"\$([\d,]+(?:\.\d\d)?)", title)
        src = ("eBay" if "ebay." in host else "Grailed" if "grailed" in host else "Etsy" if "etsy" in host else
               "Poshmark" if "poshmark" in host else "Reversible" if "reversible" in host else "Shop: " + host)
        notes = ["found by web search, may have sold"]
        if re.search(r"sold out|sold price|not for sale|archive only|/sold/", snip + url, re.I) or "worthpoint" in host:
            notes.append("looks sold / archive")
        if host in REPRINT:
            notes.append(REPRINT[host])
        if host in NEW_MERCH:
            notes.append("new merch / reprint shop")
        t = re.sub(r"\s*[|\-–]\s*(eBay( UK)?|Grailed|Etsy|REVERSIBLE.*)$", "", title)
        if t.startswith(("ebay.com/itm", "Your place to buy")):
            t = snip[:90]
        yield ({"title": t, "brand": "", "size": "", "condition": "",
                "usd": round(float(m.group(1).replace(",", ""))) if m else 0,
                "local": "" if m else "price on the listing", "image": "", "src": src,
                "where": f"{host} · {snip[:160].strip()}", "url": url, "_notes": notes, "_web": True},
               f"{t} {snip}")


GH = sorted(glob.glob("data/ghsearch/*/*.jsonl"))        # free GitHub Actions search (tools/gh_search/run.py)
POSH_STATUS = {"sold_out": "sold", "not_for_sale": "not for sale now", "reserved": "reserved"}


def gh_lines(source):
    for f in GH:
        if f.endswith(f"/{source}.jsonl"):
            for line in open(f):
                r = json.loads(line)
                if r.get("status") == 200:
                    yield r


def gh_posh():
    for r in gh_lines("poshmark"):
        try:
            data = json.loads(r["body"])["data"]
        except (ValueError, KeyError):
            continue
        for d in data:
            if d.get("price_amount", {}).get("currency_code", "USD") != "USD":
                continue
            st = POSH_STATUS.get(d.get("inventory", {}).get("status"))
            feats = " ".join(x.get("display", "") for x in d.get("category_features") or [])
            yield ({"title": d.get("title", ""), "brand": d.get("brand", ""), "size": d.get("size", ""),
                    "condition": "new with tags" if d.get("condition") == "nwt" else "",
                    "usd": round(float(d.get("price") or 0)), "local": "", "image": d.get("picture_url", ""),
                    "src": "Poshmark US", "where": "Poshmark US · ships within the US",
                    "url": f"https://poshmark.com/listing/{d['id']}", "_notes": [st] if st else []},
                   f"{d.get('title', '')} {d.get('brand', '')} {feats}")


def gh_depop():
    res = [{"url": r["url"], "text": r["body"]} for r in gh_lines("depop")]
    if not res:
        return
    tmp = Path(tempfile.gettempdir()) / "gh_depop.json"
    tmp.parent.mkdir(exist_ok=True)
    tmp.write_text(json.dumps({"results": res}))
    for r in A.depop([str(tmp)]):
        words = f"{r['title']} {r.get('brand', '')} {r.get('alt', '')}"
        yield {k: v for k, v in r.items() if k != "alt"} | {"_notes": []}, words


def market_rows():
    yield from gh_posh()
    yield from gh_depop()
    for r in R.gather(FILES):
        if not R.clothing(r):
            continue
        words = f"{r['title']} {r.get('brand', '')} {r.get('alt', '')}"
        yield {k: v for k, v in r.items() if k != "alt"} | {"_notes": []}, words


def rows():
    by, seen = {}, set()
    for gen in (market_rows, web_rows):
        for r, words in gen():
            t = r["title"]
            r["url"] = re.sub(r"^(https?://)www\.", r"\1", r["url"]) if r.get("_web") else r["url"]
            pm = re.search(r"poshmark\.com/listing/(?:.*-)?([0-9a-f]{24})/?$", r["url"])
            key = ("posh", pm.group(1)) if pm else r["url"].rstrip("/")
            if key in seen or NOT_GARMENT.search(t):
                continue
            web = r.get("_web")
            look = t if web else f"{t} {r.get('brand', '')}"
            sp = bool(SP.search(look))
            bands = which_bands(look)
            if not sp and not bands:
                continue
            g = sp_garment(t) if sp else None
            if web and not (g or TEE.search(t) or TEE.search(words) or LS.search(words)):
                continue
            try:
                level, notes = A.notes_for(t, r.get("brand", ""))
            except StopIteration:
                level, notes = "", []
            level = "" if level == "modern" else level
            sleeve = ("hoodie" if HOOD.search(t) else "long sleeve" if LS.search(t) and not SHORT.search(t) else
                      "sweatshirt" if SWEAT.search(t) else "tee / shirt")
            notes = [sleeve] + [n for n in notes if n not in ("tee", "long sleeve")] + r.pop("_notes", [])
            r.pop("_web", None)
            seen.add(key)
            by[r["url"]] = {**r, "usd": int(r["usd"] or 0), "level": level, "notes": notes,
                            "_sp": sp, "_g": g, "_b": bands, "_w": look, "_web": bool(web)}
    out = []
    for x in by.values():
        sp, g, bands, w, web = (x.pop(k) for k in ("_sp", "_g", "_b", "_w", "_web"))
        kinds = []
        if sp:
            kinds.append(g or SP_CHECK)
            if re.search(r"\bzero\b", w, re.I):
                kinds.append(ZERO_K)
            kinds.append("Smashing Pumpkins (all)")
        for label in dict.fromkeys(lb for lb, _ in bands):
            kinds.append(f"{label} bands (all)")
        for label, b in bands:
            kinds.append(f"{label}: {b}")
        if x["notes"][0] == "long sleeve":
            kinds.append("Long sleeves (all bands)")
        if web:
            kinds.append(WEB)
        kinds.append(OVER if x["usd"] >= 50 else UNDER)
        out += [{**x, "kind": k} for k in dict.fromkeys(kinds)]
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Smashing Pumpkins long sleeves, hoodies and sweatshirts, plus tees and long sleeves for every band that put out "
       "records on Sub Pop (1989\u201399), K Records and Sarah Records, found Dec 24: __N__ listings. The band lists come "
       "first (__B__ names, in the label tabs). Every band was searched by name on Poshmark US (through a free search run "
       "on GitHub); Smashing Pumpkins and the Sub Pop bands up to Zumpano were also searched on Depop and Mercari US, and "
       "web search found eBay, Grailed, Etsy and vintage-shop listings for the rarer names. Not searched yet: Vinted, and "
       "Depop/Mercari for the later Sub Pop names and the K and Sarah bands. A listing is matched when its title names the "
       "band; names that are ordinary words (Hole, Earth, Pond, Hazel, Cat Butt\u2026) only count when the title also says "
       "band, tour, Sub Pop, grunge, Seattle and so on, so a few may still be something else: you decide. Nothing removed "
       "for looking modern or fake. Prices are the seller's price in USD. Tap a photo or title to open the listing.")


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Smashing Pumpkins + Sub Pop, K and Sarah bands",
           "Smashing Pumpkins long sleeves · Sub Pop 89–99, K Records, Sarah Records band shirts",
           SUB.replace("__N__", f"{n:,}").replace("__B__", str(len({b for _, b, _, _ in BANDS}))), prefix="lp")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    have = set(json.loads(m.group(1)))
    order = ["all", "Long sleeves (all bands)", LS_K, HOOD_K, SW_K, ZERO_K, SP_CHECK, "Smashing Pumpkins (all)"]
    for label in LABELS:
        order.append(f"{label} bands (all)")
        order += sorted((k for k in have if k.startswith(label + ": ")),
                        key=lambda k: ROSTER[label].index(next(n for n in ROSTER[label] if n.rstrip("*") == k[len(label) + 2:])))
    order += [WEB, OVER, UNDER]
    order += sorted(have - set(order))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    page = page.replace('<div class="price">$${r.usd}', '<div class="price">${r.usd?"$"+r.usd:"?"}')
    if 'name="claude:search"' not in page:
        page = re.sub(r"(</title>)", r'\1<meta name="claude:search" content="Smashing Pumpkins long sleeve hoodie; '
                      r'Sub Pop K Records Sarah Records band vintage t-shirts listings">', page, count=1)
    (OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}
    print("TOTAL", len(u))
    print(Counter(r["kind"] for r in d).most_common())
    print(Counter(r["src"] if not r["src"].startswith("Shop") else "Shops" for r in u.values()).most_common())
