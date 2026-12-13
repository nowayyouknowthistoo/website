"""Last 15 hours, every app, 90s only: Vinted, Depop, Poshmark (US and Canada) and Mercari, newest first, for
Nirvana / Kurt Cobain, Red Hot Chili Peppers, Soundgarden, Smashing Pumpkins, their 90s peers, the rest of the band
list and the added bands (alltime_90s.setup()). Reads data/crawl19 (Dec 13 2026, 13:27-14:20 UTC).

Dating:
  Vinted: item number past an id interpolated from the Dec 12 / Dec 13 crawls (CUT, about 22:27 UTC Dec 12).
  Poshmark: a listing id starts with its creation time (hex Unix seconds), so it is dated exactly (T0 on).
  Depop and Mercari show no dates: their newest results that no earlier page showed are included and marked.
eBay and Etsy refused the fetcher (bot_blocked), so they are not here.

Same keep / Dropped rules as fresh24_90s.rows().

Usage: python -m inventory_finder.allapps_90s "<when>"
Output: output/allapps15h_90s/index.html + photos/.
"""
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import alltime_90s as T
from . import bands_all_page as A
from . import fresh24_90s as N
from . import full_hunt as F
from .brockum import mercari_cards

OUT = Path("output/allapps15h_90s")
FILES = glob.glob("data/crawl19/*.txt")
T0 = 1797114457                # Dec 12 2026 22:27:37 UTC: 15 hours before the request
CUT = 11192382851              # Vinted item id at T0 (110.5 ids/s between the crawl17 and crawl18 points)
POSH_ID = re.compile(r"poshmark\.(?:com|ca)/listing/.*-([0-9a-f]{24})$")
MERC_ID = re.compile(r"mercari\.com/us/item/(m\d+)")
# Poshmark and Mercari searches cover every category (Vinted's are limited to clothing): leave out what isn't clothing
NOT_CLOTHES = re.compile(r"funko|\bpop!? ?(vinyl|figure)|figure|action figure|handbills?|flyers?|posters?|"
                         r"compact disc|\bcds?\b|\bvinyl\b|\brecords?\b|\blps?\b|cassette|\bbuttons?\b|pinback|"
                         r"\bpins?\b|patch(es)?\b|stickers?|ticket|\bmug\b|keychain|\bbook\b|magazine|\bdvd\b|"
                         r"\bvhs\b|lighter|necklace|earrings?|\bbadge|guitar pick|lunch ?box|\bprint\b|\bphoto\b|"
                         r"\bart ?work\b(?!.*\b(tee|shirt|t-shirt)\b)|\bplush\b|\bcanvas print|tapestry|\bflag\b", re.I)


def mercari(files=None):
    seen = set()
    for r in A.results(files or FILES):
        if "mercari.com/search" not in r.get("url", ""):
            continue
        for c in mercari_cards(r.get("text") or ""):
            if c["url"] in seen or not c["price"]:
                continue
            seen.add(c["url"])
            yield {"title": c["title"], "brand": "", "size": "", "condition": "", "usd": round(c["price"]),
                   "local": f"was ${c['was']:g}" if c.get("was") else "", "image": c["image"], "src": "Mercari",
                   "where": "Mercari US · ships within the US", "url": c["url"]}


def shown_before():
    """Ids of every listing on a page built before this one: Vinted, Depop, Poshmark and Mercari."""
    ids = A.shown_before(skip=OUT)
    for f in glob.glob("output/**/*.html", recursive=True):
        if not f.startswith(str(OUT)):
            t = open(f, errors="ignore").read()
            ids |= set(re.findall(r"poshmark\.(?:com|ca)\\?/listing\\?/[^\"]*?-([0-9a-f]{24})\"", t))
            ids |= set(re.findall(r"mercari\.com\\?/us\\?/item\\?/(m\d+)", t))
    return ids


def when(r, old):
    """Keep r if it was listed in the window (or, for undated apps, is newest and new to us); mark it."""
    u = r["url"]
    if r["src"] in ("Mercari", "Poshmark US", "Poshmark Canada") and NOT_CLOTHES.search(r["title"]) and not re.search(r"\b(t-?shirt|tee|shirt|hoodie|"
                                                                               r"sweatshirt|crewneck|long ?sleeve)\b", r["title"], re.I):
        return False
    if r["src"] == "Vinted":
        lid = A.listing_id(u)
        if int(lid) <= CUT:
            return False
        tag = "Listed in the last 15h"
    elif r["src"].startswith("Poshmark"):
        m = POSH_ID.search(u)
        if not m or int(m.group(1)[:8], 16) < T0:
            return False
        lid = m.group(1)
        tag = "Listed in the last 15h"
    else:
        m = MERC_ID.search(u) if r["src"] == "Mercari" else None
        lid = m.group(1) if m else A.listing_id(u)
        if lid in old:
            return False
        r["where"] = f"Newest on {r['src']}, not on any earlier page ({r['src']} shows no date) · " + r["where"]
        return True
    r["where"] = ("already on an earlier page · " if lid in old else "NOT SEEN BEFORE · ") + tag + " · " + r["where"]
    return True


SUB = ("Every app the fetcher can read, newest first, read __WHEN__: Vinted (all 9 country sites for the five main "
       "bands; Germany, Portugal, UK, US and Australia for the rest, which cover what the other EU sites show), "
       "Poshmark US (and Canada for the five main bands), Mercari US and Depop US. Vinted and Poshmark listings are "
       "from the last 15 hours (Vinted dated by item number, Poshmark by the time in its listing id); Depop and "
       "Mercari show no dates, so their newest results that no earlier page showed are included and marked. eBay "
       "and Etsy block the fetcher, so they aren't here. Bands: the five main ones, their 90s peers (Other 90s "
       "bands tab), the rest of your list and the added bands. <b>Kept:</b> title or tag brand shows a 90s sign. "
       "<b>Moved to the Dropped tabs</b> (not in All): __DROPS__. The tag check reads the title and brand only "
       "(it can't see the tag photo), so check the neck tag before buying. The line under each listing gives the "
       "garment and the 90s sign: <b style=\"color:var(--strong)\">strong</b> or "
       "<b style=\"color:var(--maybe)\">possible</b>. Prices are the seller's price in USD before fees. Tap a photo "
       "to open the listing.")


def main(when_read):
    T.setup()
    N.ALL_TIME, N.FILES, N.OUT = False, FILES, OUT
    N.SOURCES = (A.vinted, A.poshmark, A.depop, mercari)
    old = shown_before()
    N.WHEN = lambda r, _: when(r, old)
    stats = Counter()
    d = N.rows(stats)
    drops = (f"{stats['printed tag / modern blank / reprint']:,} with a printed tag, tagless or modern blank, reprint or "
             f"2000s date; {stats['modern']:,} modern by brand or title; {stats['no 90s sign']:,} with no 90s sign in "
             f"the title or tag; {stats['not band merch']:,} not band merch, of {stats['new for these bands']:,} "
             f"new listings for these bands")
    F.main(d, OUT, "Last 15 Hours, Every App: 90s Only", "Last 15 hours on every app, 90s only: Nirvana, Chili "
           "Peppers, Soundgarden, Smashing Pumpkins and the rest", SUB.replace("__WHEN__", when_read)
           .replace("__DROPS__", drops), prefix="x")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    kinds = json.loads(m.group(1))
    page = page.replace("FIRST=DATA.map(r=>!SEEN.has(r.url)",
                        'FIRST=DATA.map(r=>!r.kind.startsWith("Dropped")&&!SEEN.has(r.url)', 1)
    first = ["all", N.LS] + [n for n, _ in N.MAIN] + [N.PEERS]
    new = [k for k in first if k in kinds] + [k for k in kinds if k not in first and not k.startswith(N.DROP)] + \
        sorted(k for k in kinds if k.startswith(N.DROP))
    page = page[:m.start(1)] + json.dumps(new) + page[m.end(1):]
    (OUT / "index.html").write_text(page)
    return d, stats


if __name__ == "__main__":
    d, st = main(sys.argv[-1])
    print(st)
    keep = [r for r in d if not r["kind"].startswith(N.DROP)]
    print(Counter(r["kind"] for r in d).most_common())
    print("kept by app", Counter(r["src"] for r in {r["url"]: r for r in keep}.values()))
    print(Counter(r["where"].split(" · ")[0] for r in keep))
