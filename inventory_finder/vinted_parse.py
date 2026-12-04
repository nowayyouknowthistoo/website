"""Parse saved Vinted search pages (TinyFish fetch results) into listings.

Each result card carries an <img alt="TITLE, brand: B, condition: C, size: S, PRICE CUR, PRICE_WITH_FEE CUR">,
the item id and the /items/ link. Usage: python -m inventory_finder.vinted_parse FILE... -> prints a summary and
merges listings into data/vinted/listings.json (keyed by item id, keeping every site it was seen on).
"""
import html
import json
import re
import sys
from pathlib import Path

OUT = Path("data/vinted/listings.json")
CARD = re.compile(r'data-testid="product-item-id-(\d+)--image--img" src="([^"]+)"', re.S)
ALT = re.compile(r'<img alt="([^"]+)" class="web_ui__Image__content" data-testid="product-item-id-(\d+)--image--img" src="([^"]+)"')
HREF = re.compile(r'data-testid="product-item-id-(\d+)--overlay-link" href="([^"]+)"')
PRICE = re.compile(r"([\d\s.,]+)\s*(€|A\$|Kč|kr\.?|Ft|zł|Lei|lei|RON|SEK|DKK|\$)")


def num(s):
    s = s.replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if len(s.split(",")[-1]) == 2 else s.replace(",", "")
    return float(s)


def parse(text, site):
    hrefs = dict(HREF.findall(text))
    out = {}
    for alt, iid, src in ALT.findall(text):
        alt = html.unescape(alt)
        m = re.search(r"([\d.]+)\s*([^\d\s,][^,]*?),\s*[\d.]+\s*[^,]*$", alt)
        head = alt[:m.start()].rstrip(", ") if m else alt
        fields = dict((k.lower(), v.strip()) for k, v in re.findall(r"(?:^|, )([^\W\d_][\w\u00c0-\u017f]*): ([^,]+)", head))
        get = lambda *ks: next((fields[k] for k in ks if k in fields), "")
        cut = re.search(r", (?:brand|marke|condition|zustand|size|gr\u00f6\u00dfe): ", head)
        title = head[:cut.start()] if cut else head
        out[iid] = {"id": iid, "title": title, "brand": get("brand", "marke"), "condition": get("condition", "zustand"),
                    "size": get("size", "gr\u00f6\u00dfe"), "price": float(m.group(1)) if m else None,
                    "currency": m.group(2).strip() if m else "", "image": src,
                    "path": hrefs.get(iid, f"/items/{iid}").split("?")[0], "site": site}
    return out


def main(files):
    allx = json.load(open(OUT)) if OUT.exists() else {}
    for f in files:
        for r in json.load(open(f))["results"]:
            site = re.search(r"vinted\.([a-z.]+)/", r["url"]).group(1)
            got = parse(r["text"], site)
            for iid, it in got.items():
                if iid in allx:
                    allx[iid].setdefault("sites", [])
                    if site not in allx[iid]["sites"]:
                        allx[iid]["sites"].append(site)
                else:
                    it["sites"] = [site]
                    allx[iid] = it
            print(site, len(got), "cards")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    json.dump(allx, open(OUT, "w"))
    print("total unique", len(allx))


if __name__ == "__main__":
    main(sys.argv[1:])
