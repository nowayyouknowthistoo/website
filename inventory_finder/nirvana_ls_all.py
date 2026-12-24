"""Nirvana / Kurt Cobain / Sub Pop / grunge long sleeves, hoodies and sweatshirts from every source that answered,
fresh crawl of Dec 24 (data/crawl44), nothing filtered against earlier pages.

Sources: Vinted (9 country sites), Depop, Poshmark US + Canada, Mercari US, Kleinanzeigen, Subito, Marktplaats,
2dehands, Kijiji Canada, about 28 vintage shops found by web search (their own search), one Etsy search page, and
web-search hits for eBay, Grailed, Etsy, Carousell, Kijiji, Facebook Marketplace, OfferUp and Mercado Libre.

Usage: python -m inventory_finder.nirvana_ls_all   Output: output/nirvana_ls_all/
"""
import glob
import html
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote_plus, urlparse

from . import bands_all_page as A
from . import full_hunt as F
from . import rhcp_nirvana_all as R
from .nirvana_full_dec21 import JUNK
from .newest_sort import collapse, patch_page

OUT = Path("output/nirvana_ls_all")
FILES = sorted(glob.glob("data/crawl44/*.txt"))
SEARCH = "data/crawl44/search_results.json"

BAND = re.compile(r"nirvana|cobain|kobain|sub ?pop|grunge|nevermind|in utero|incesticide|vestibule", re.I)
NIRV = re.compile(r"nirvana|cobain|kobain", re.I)
NOT_NIRV = A.NOT_BAND["Nirvana"]
LS = re.compile(F.LONG.pattern + r"|\blong$|\blongs?\b|\bls\b|pitkähiha|långärm|hosszú ujjú|mânec[ăa] lung|"
                r"ロンT|ロングスリーブ|長袖|thermal|waffle|raglan|baseball tee|manga comprida", re.I)
HOOD = re.compile(r"hood|kapuz|capuche|cappuccio|capucha|zip.?up|full.?zip|hættetrøje|huppari|huvtröja|"
                  r"s kapucí|z kapturem|bluza z kaptur|capuz|パーカー", re.I)
SWEAT = re.compile(r"sweat|crew ?neck|pullover|jumper|sweater|felpa|sudadera|bluza|mikina|trui\b|pulli|pull\b|"
                   r"jersey\b|maglione|strickpullover|cardigan|knit|tröja|trøje|collegepaita|svetr|mikiny|buzo|"
                   r"moletom|スウェット|トレーナー|fleece", re.I)
SHORT = re.compile(r"short ?sleeve|kurzarm|manches? courtes?|manga corta|manica corta|tank ?top|\btank\b|"
                   r"sleeveless|débardeur|canotta|korte mouw|krótki rękaw|krátký rukáv|半袖", re.I)
NOT_GARMENT = re.compile(r"poster|vinyl|vinyle|\blp\b|\bcd\b|cassette|patch|pin\b|badge|sticker|mug|beanie|\bhat\b|"
                         r"\bcap\b|socks|shoes|sneaker|converse|\bbag\b|book|dvd|flag|blanket|guitar pick|necklace|"
                         r"earrings?|keychain|boots?\b|comic|figure|funko|lunch ?box|puzzle|wallet|ring\b|lighter|jeans|pants|shorts|skirt|dress\b|baby ?grow|onesie|bodysuit", re.I)
LS_K, HOOD_K, SW_K = "Long sleeve tee", "Hoodie / zip hoodie", "Sweatshirt / crewneck / sweater"
CHECK = "Not labelled as long sleeve (check photo)"
SHOPS, WEB = "Vintage shops (own sites)", "Web search finds (link only, no photo)"
THEMES = [
    ("Kurt Cobain", r"cobain|kobain"),
    ("Nevermind", r"nevermind|smells like teen|baby.{0,12}(dollar|swim|pool)"),
    ("In Utero", r"in utero|heart.?shaped box|angel"),
    ("Smiley", r"smiley|smile|happy face|\bxx\b"),
    ("Bleach / Incesticide / Sub Pop / Vestibule", r"bleach|incesticide|sub ?pop|vestibule|fudge|loser|sliver"),
    ("Memorial", r"memorial|1967.?1994|r\.?i\.?p\b|in memory|tribute|追悼"),
    ("Bootleg", r"bootleg|boot\b|parking lot|unofficial|\bboot\b"),
    ("Tour / dated / 90s", r"tour|19[89]\d|concert|\b9[0-9]s?\b|90'?s|vintage 9"),
    ("Tie dye / colour", r"tie.?dye|batik|bleach(ed)? dye|yellow|pink|purple|green|red\b|blue|white|grey|gray"),
    ("Grunge only (no band named)", None),
]
OVER, UNDER = "$50 and over", "Under $50"
SCAM = {"aevevotechnology.com", "djzeemusic.com", "gregoriomartin.es", "educatorinservice.com", "hom-ease.com",
        "nigeriaeconomiczones.com", "oakandbroad.com", "intl-interpreters.com", "m.xmarksthespot.co.uk",
        "novoplast-dz.com", "ct-no1.de", "dmwingame.org", "pgh-ingenieure.de"}
NEW_MERCH = {"nirvanamerch.store", "avianstore.com", "teefoxstore.com", "shop.tiktok.com", "myrocktshirt.com",
             "hemlockandrose.co.uk", "little-lies.com", "sellmerchandise.shop", "megamart.subpop.com"}
RATE = {"lovebubbleco.com.au": (0.63, "A$"), "officialvintage.com": (0.63, "A$"), "nostalgic.dk": (0.15, "kr "),
        "unifiedgoods.com": (0.63, "A$"), "lostblueheaven.com": (1.25, "£"), "public-laundry.com": (1.0, "$")}
REPRINT = {"5mv.com": "shop sells new reprints (\"new vintage\")"}


def garment(words):
    if HOOD.search(words):
        return HOOD_K
    if LS.search(words) and not SHORT.search(words):
        return LS_K
    if SWEAT.search(words):
        return SW_K
    return None


def band_ok(words):
    return BAND.search(words) and not (NIRV.search(words) and NOT_NIRV.search(words)) and not JUNK.search(words)


def marketplaces():
    for r in R.gather(FILES):
        if not R.clothing(r):
            continue
        words = f"{r['title']} {r.get('brand', '')} {r.get('alt', '')}"
        r = {k: v for k, v in r.items() if k != "alt"}
        yield r, words


def shop_items():
    for f in FILES:
        try:
            j = json.load(open(f))
        except ValueError:
            continue
        for res in j.get("results", []):
            if "/search/suggest.json" not in res.get("url", ""):
                continue
            host = urlparse(res["url"]).netloc
            try:
                ps = json.loads(res["text"].strip())["resources"]["results"]["products"]
            except (ValueError, KeyError, TypeError):
                try:
                    ps = json.loads(re.sub(r"\\([_*\[\]#+\-.!`>~|()])", r"\1", res["text"].strip()))[
                        "resources"]["results"]["products"]
                except (ValueError, KeyError, TypeError):
                    continue
            rate, sym = RATE.get(host, (1.0, "$"))
            for p in ps:
                price = float(p.get("price") or 0)
                tags = " ".join(p.get("tags") or [])
                img = p.get("image") or ""
                img = ("https:" + img) if img.startswith("//") else img
                notes = [] if p.get("available") else ["sold out at the shop"]
                if host in REPRINT:
                    notes.append(REPRINT[host])
                if host in NEW_MERCH:
                    notes.append("new merch shop")
                yield ({"title": html.unescape(p["title"]), "brand": host, "size": "", "condition": "",
                        "usd": round(price * rate), "local": f"{sym}{price:,.0f}" if sym != "$" else "",
                        "image": img, "src": "Shop: " + host, "where": f"{host} (vintage shop)",
                        "url": f"https://{host}{p['url'].split('?')[0]}", "_notes": notes, "_shop": True},
                       f"{p['title']} {p.get('type', '')} {tags}")


def kijiji():
    card = re.compile(r'data-listingid="(\d+)".*?data-testid="listing-price">([^<]*)<.*?href="([^"]+)"[^>]*>'
                      r'(?:<strong[^>]*>)?([^<]+)<.*?data-testid="listing-location">([^<]*)<', re.S)
    for f in FILES:
        try:
            j = json.load(open(f))
        except ValueError:
            continue
        for res in j.get("results", []):
            if "kijiji.ca/b-" not in res.get("url", ""):
                continue
            for lid, price, url, title, loc in card.findall(res.get("text", "")):
                m = re.search(r"[\d,.]+", price)
                cad = float(m.group().replace(",", "")) if m else 0
                yield ({"title": html.unescape(title), "brand": "", "size": "", "condition": "",
                        "usd": round(cad * 0.73), "local": price.strip(), "image": "", "src": "Kijiji (Canada)",
                        "where": f"Kijiji Canada · {loc} · photo host not allowed here, open the listing",
                        "url": url, "_notes": []}, title)


def etsy_page():
    for f in FILES:
        try:
            j = json.load(open(f))
        except ValueError:
            continue
        for res in j.get("results", []):
            if "etsy.com/search" not in res.get("url", ""):
                continue
            t = res["text"]
            blocks = re.findall(r"### (.+?)\n\n\s*(?:Ad from shop|From shop) (\S+)\n\n(.*?)More like this", t, re.S)
            ids = list(dict.fromkeys(re.search(r"/il/\w+/(\d+)/", u).group(1)
                                     for u in res.get("image_links", []) if "/il/" in u))
            imgs = {i: next(u for u in res["image_links"] if f"/{i}/" in u) for i in ids}
            for n, (title, shop, rest) in enumerate(blocks):
                m = re.search(r"(?:Sale Price )?\$([\d,.]+)", rest)
                img = imgs.get(ids[n], "") if len(ids) == len(blocks) else ""
                yield ({"title": title.strip(), "brand": shop, "size": "", "condition": "",
                        "usd": round(float(m.group(1).replace(",", ""))) if m else 0, "local": "",
                        "image": img, "src": "Etsy", "where": f"Etsy shop {shop} · link opens an Etsy search for "
                                                              "this title (Etsy blocks reading listing pages)",
                        "url": "https://www.etsy.com/search?q=" + quote_plus(title.strip()), "_notes": []}, title)


def web_hits():
    ok = re.compile(r"ebay\.[a-z.]+/itm/|grailed\.com/listings/|etsy\.com/(\w+/)?listing/|carousell\.[a-z.]+/p/|"
                    r"kijiji\.ca/v-|facebook\.com/marketplace/item/|offerup\.com/item/|mercadolibre\.[a-z.]+/.*(MLM|MLA|"
                    r"MLC|/up/)|reversible\.com/user/.*/listings/|/products?/|/product-page/|/shop/p/|/shop/[a-z0-9-]+$|"
                    r"/item/|mav\.farm/products|joopiter\.com/products|/tops/p/", re.I)
    for r in json.load(open(SEARCH)):
        url, title = r["url"].split("?srsltid")[0], html.unescape(r["title"])
        host = urlparse(url).netloc.removeprefix("www.")
        if host in SCAM or not ok.search(url) or "Pardon Our Interruption" in title:
            continue
        snip = r.get("snippet", "")
        m = re.search(r"(?:Price: |US )?\$([\d,]+(?:\.\d\d)?)", snip) or re.search(r"\$([\d,]+(?:\.\d\d)?)", title)
        src = ("eBay" if "ebay." in host else "Grailed" if "grailed" in host else "Etsy" if "etsy" in host else
               "Carousell" if "carousell" in host else "Kijiji (Canada)" if "kijiji" in host else
               "Facebook Marketplace" if "facebook" in host else "OfferUp" if "offerup" in host else
               "Mercado Libre" if "mercadolibre" in host else "Reversible" if "reversible" in host else
               "Shop: " + host)
        notes = ["found by web search, may have sold"]
        if host in REPRINT:
            notes.append(REPRINT[host])
        if host in NEW_MERCH:
            notes.append("new merch shop")
        yield ({"title": re.sub(r"\s*[|\-–]\s*(eBay( UK)?|Grailed|Etsy|REVERSIBLE.*)$", "", title), "brand": "",
                "size": "", "condition": "", "usd": round(float(m.group(1).replace(",", ""))) if m else 0,
                "local": "" if m else "price on the listing", "image": "", "src": src,
                "where": f"{host} · {snip[:140].strip()}", "url": url, "_notes": notes, "_web": True},
               f"{title} {snip}")


def rows():
    by = {}
    for gen in (marketplaces, shop_items, kijiji, etsy_page, web_hits):
        for r, words in gen():
            title_words = r["title"] if r["src"].startswith("Shop: ") else f"{r['title']} {r.get('brand', '')}"
            if r["url"] in by or not band_ok(title_words) or NOT_GARMENT.search(r["title"]):
                continue
            if r.get("_web") and not garment(r["title"]):
                continue                    # web hits: only ones whose title says long sleeve / hoodie / sweat
            g = garment(r["title"]) or (garment(words) if not r.get("_web") else None)
            if r.get("_shop") and not g:
                continue                    # shop search is fuzzy: keep only garments that match
            try:
                level, notes = A.notes_for(r["title"], r.get("brand", ""))
            except StopIteration:
                level, notes = "", []
            level = "" if level == "modern" else level
            notes = [n for n in notes if n not in ("tee", "long sleeve")]
            notes = [g.split(" /")[0].lower() if g else "no sleeve word in title"] + notes + r.pop("_notes", [])
            r.pop("_shop", None), r.pop("_web", None)
            by[r["url"]] = {**r, "usd": int(r["usd"] or 0), "level": level, "notes": notes, "_g": g,
                            "_w": title_words}
    out = []
    for x in by.values():
        g, w = x.pop("_g"), x.pop("_w")
        grunge_only = not NIRV.search(w) and not re.search(r"sub ?pop|nevermind|in utero|incesticide|vestibule", w, re.I)
        kinds = ["Grunge only (no band named)"] if grunge_only else [g or CHECK]
        if g and not grunge_only:
            kinds += [n for n, p in THEMES if p and re.search(p, w, re.I) and (NIRV.search(w) or n.startswith("Bleach"))]
            kinds.append(OVER if x["usd"] >= 50 else UNDER)
        if x["src"].startswith("Shop: ") and not x["url"].startswith("https://www.etsy"):
            kinds.append(WEB if "found by web search, may have sold" in x["notes"] else SHOPS)
        elif "found by web search, may have sold" in x["notes"]:
            kinds.append(WEB)
        out += [{**x, "kind": k} for k in kinds]
    out.sort(key=lambda r: -r["usd"])
    return out


SUB = ("Every Nirvana, Kurt Cobain, Sub Pop and grunge long sleeve, hoodie and sweatshirt found on Dec 24, any colour "
       "and any price, fresh search (nothing hidden for being on earlier pages): __N__ listings. Read from Vinted (all 9 "
       "country sites, 3 pages deep for the main searches, plus German, French, Spanish, Italian, Dutch, Czech, Polish, "
       "Danish, Swedish and Finnish words), Depop, Poshmark US and Canada, Mercari US, Kleinanzeigen, Subito, "
       "Marktplaats, 2dehands, Kijiji Canada, an Etsy search page, about 28 vintage shops found by web search "
       "(Zeros Revival, Justin Reed, Black Shirts World, WyCo, Mills Vintage, Nostalgic DK, Lovebubble AU, Unified Goods "
       "and more), and web-search hits for eBay, Grailed, Etsy, Carousell, Facebook Marketplace and OfferUp. eBay, "
       "Grailed, Carousell and Facebook block reading their pages, so those come as links without photos in the "
       "\u201cWeb search finds\u201d tab. Items whose title does not say long sleeve, hoodie or sweatshirt are in "
       "\u201cNot labelled as long sleeve (check photo)\u201d. Nothing taken out for looking modern or fake. Prices "
       "are the seller's price in USD before fees. Tap a photo or title to open the listing.")


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "Nirvana long sleeves, all sources", "Nirvana · Kurt Cobain · Sub Pop · grunge: long sleeves, "
           "hoodies, sweatshirts", SUB.replace("__N__", f"{n:,}"), prefix="ls")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", LS_K, HOOD_K, SW_K, SHOPS, WEB] + [t for t, _ in THEMES] + [OVER, UNDER, CHECK]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    page = page.replace('<div class="price">$${r.usd}', '<div class="price">${r.usd?"$"+r.usd:"?"}')
    if 'name="claude:search"' not in page:
        page = re.sub(r"(</title>)", r'\1<meta name="claude:search" content="Nirvana Kurt Cobain Sub Pop grunge '
                      r'vintage long sleeve hoodie sweatshirt listings">', page, count=1)
    (OUT / "index.html").write_text(collapse(patch_page(page)))
    return d


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}
    print("TOTAL", len(u))
    print(Counter(r["kind"] for r in d).most_common())
    print(Counter(r["src"] if not r["src"].startswith("Shop") else "Shops" for r in u.values()).most_common())
