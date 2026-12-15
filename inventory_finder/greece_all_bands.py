"""Every band listing on Vinted Greece (vinted.gr), all time, any era, like the $50+ / under-$50 lists: every band
searched in this project, $50+ and under $50 tabs, a tab per band, and the 90s label on each listing (the era menu
narrows it). Only listings that may not be band merch at all go to their own Dropped tab.

vinted.gr shows every listing that can ship to a Greek address (sellers in Greece, Romania, Croatia and the other
countries on its shared catalog). Searches: plain band names, deeper pages for the big ones, and Nirvana / Kurt
Cobain split into price bands to get past Vinted's 960-listing cap (data/crawl24).

Usage: python -m inventory_finder.greece_all_bands "<when>"
Output: output/greece_all_bands/index.html + photos/.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import fresh24_90s as N
from . import full_hunt as F
from . import greece_alltime_90s as G
from .vinted_bands import NOT_APPAREL
from .vinted_nirvana import BAD_BRAND, BAD_WORD

OUT = Path("output/greece_all_bands")
# Romanian / Greek / Bulgarian words for non-clothing and dresses (vinted.gr carries Romanian and other sellers)
NOT_WEAR = re.compile(r"\b(colier|cercei|inel|bratara|rochie|rochi[ae]|fusta|pantofi|ghete|cizme|sandale|geanta|rucsac|"
                      r"blugi|pantaloni|colanti|costum de baie|mireasa|φόρεμα|φορεμα|κολιέ|σκουλαρίκια|τσάντα|παπούτσια|"
                      r"παντελόνι|φούστα|рокля|колие|rochia|ceas|parfem|parfum|perfume|μποτες|μπότες|γόβες|στέφανα|τζιν|jakna|"
                      r"heels?|tocuri|pantofi|sandals?|bratara)\b", re.I)
# Pantera and Madonna are also fashion brands (and "pantera" is panther in Romanian / Italian): count them only with
# band words in the title
NEED_CTX = {"Pantera", "Madonna"}
CTX = re.compile(r"\b(tee|t-?shirt|shirt|tricou|μπλούζα|μπλουζα|κοντομάνικο|hoodie|hanorac|sweat\w*|band|tour|concert|"
                 r"merch|metal|rock|bootleg|single stitch|cowboys from hell|vulgar|far beyond|dimebag|anselmo|"
                 r"blond ambition|like a virgin|girlie show|true blue|who'?s that girl|confessions|drowned world|"
                 r"re-?invention|sticky|mdna|ray of light|erotica|bedtime)\b", re.I)
OVER, UNDER, NOTBAND = "$50+ (all bands)", "Under $50 (all bands)", "Dropped: maybe not band merch"
LABEL = {"no 90s sign": "no 90s sign in title or tag", "modern": "looks modern",
         "printed tag / modern blank / reprint": "printed tag / modern blank / reprint"}

SUB = ("Every listing on Vinted Greece (vinted.gr) for every band searched in this project, any era, no time limit, read "
       "__WHEN__: __N__ listings. vinted.gr shows every listing that can ship to a Greek address, so sellers in "
       "Romania, Croatia and other countries are here as well as Greek ones; ship to your forwarder's Greek address "
       "to bundle with your orders there. Tabs: $50+ and under $50 across all bands, then each band. Nothing is left "
       "out for looking modern: use the era menu to narrow it to 90s signs. The line under each listing gives the "
       "garment and the 90s sign (<b style=\"color:var(--strong)\">strong</b> or <b style=\"color:var(--maybe)\">"
       "possible</b>) or why it has none, read from the title and tag brand only, so check the tag photo. Listings "
       "that may not be band merch at all (__NB__) are in their own Dropped tab. Prices are the seller's price in USD "
       "before fees and shipping; older listings may have sold. Tap a photo to open the listing.")


def split(s):
    """'Nirvana / Wu-Tang / Wu Wear' -> ['Nirvana', 'Wu-Tang / Wu Wear'] (band names can hold ' / ')."""
    names = sorted({n for n, _ in N.MAIN + N.OTHER + N.EXTRA} | {N.PEERS}, key=len, reverse=True)
    out, s = [], " / " + s + " / "
    for n in names:
        if f" / {n} / " in s:
            out.append(n)
            s = s.replace(f" / {n} / ", " / ", 1)
    return out


def rows():
    G.setup()
    N.OUT = OUT
    by = {}
    for r in N.rows(Counter()):
        u = r["url"]
        x = by.setdefault(u, {**r, "bands": [], "why": None})
        if r["kind"].startswith(N.DROP):
            x["why"] = r["kind"][len(N.DROP):]
            x["bands"] += [b for b in split(r["notes"][-1]) if b not in x["bands"]]
            x["notes"] = r["notes"][:-1]
        elif r["kind"] not in (N.LS, N.PEERS) and r["kind"] not in x["bands"]:
            x["bands"].append(r["kind"])
        elif r["kind"] == N.PEERS and not x["bands"]:
            x["bands"].append(N.PEERS)
    out = []
    for x in by.values():
        bands, why = x.pop("bands"), x.pop("why")
        base = {k: v for k, v in x.items() if k != "kind"}
        if [b for b in bands if b in NEED_CTX] and not CTX.search(x["title"]):
            bands = [b for b in bands if b not in NEED_CTX] or ["(brand, not the band)"]
            if bands == ["(brand, not the band)"]:
                why = "not band merch"
        if why != "not band merch" and (NOT_WEAR.search(x["title"]) or NOT_APPAREL.search(x["title"]) or
                        (bands == ["Nirvana"] and (BAD_WORD.search(x["title"]) or BAD_BRAND.search(x["brand"] or "")))):
            why = "not band merch"
        if why == "not band merch":
            out.append({**base, "kind": NOTBAND, "notes": base["notes"] + [" / ".join(bands)]})
            continue
        if why:
            base["notes"] = [n for n in base["notes"] if not n.startswith("dropped for")] + [LABEL[why]]
            if why != "no 90s sign":
                base["level"] = "modern"
        base["notes"] = base["notes"] + [" / ".join(bands)]
        out.append({**base, "kind": OVER if x["usd"] >= 50 else UNDER})
        out += [{**base, "kind": b} for b in bands]
    out.sort(key=lambda r: -r["usd"])
    return out


def main(when):
    d = rows()
    n = len({r["url"] for r in d if r["kind"] != NOTBAND})
    nb = sum(r["kind"] == NOTBAND for r in d)
    sub = SUB.replace("__WHEN__", when).replace("__N__", f"{n:,}").replace("__NB__", f"{nb:,}")
    F.main(d, OUT, "Greece every band", "Vinted Greece, every band, all time: $50+ and under $50", sub, prefix="g")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    kinds = json.loads(m.group(1))
    page = page.replace("FIRST=DATA.map(r=>!SEEN.has(r.url)",
                        'FIRST=DATA.map(r=>!r.kind.startsWith("Dropped")&&!SEEN.has(r.url)', 1)
    cnt = Counter(r["kind"] for r in d)
    bands = sorted((k for k in kinds if k not in ("all", OVER, UNDER, NOTBAND, N.LS)), key=lambda k: -cnt[k])
    new = ["all", OVER, UNDER] + bands + [NOTBAND]
    page = page[:m.start(1)] + json.dumps(new) + page[m.end(1):]
    (OUT / "index.html").write_text(page)
    return d


if __name__ == "__main__":
    d = main(sys.argv[-1])
    print(len({r["url"] for r in d}), Counter(r["kind"] for r in d).most_common())
