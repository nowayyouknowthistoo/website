"""Red Hot Chili Peppers, Nirvana / Kurt Cobain and everything around them (Flea, Sub Pop, Seattle bands,
memorial shirts): every listing any crawl read, short and long sleeves, nothing left out for looking modern.

Sources: the Dec 16 RHCP/Nirvana crawl (data/crawl27: Vinted all 9 country sites, Depop, Poshmark, Mercari US,
Leboncoin, Kleinanzeigen, Subito, Marktplaats, 2dehands) plus every earlier crawl kept in data/crawl19-26
(Vinted, Depop, Poshmark, Mercari). Listings only seen in an earlier crawl are marked so, since they may have sold.

Usage: python -m inventory_finder.rhcp_nirvana_all
Output: output/rhcp_nirvana_all/index.html + photos/.
"""
import glob
import json
import re
from collections import Counter
from pathlib import Path

from . import bands_all_page as A
from . import full_hunt as F
from .allapps_90s import NOT_CLOTHES, mercari
from .eu_markets import eu

OUT = Path("output/rhcp_nirvana_all")
NEW = sorted(glob.glob("data/crawl27/*.txt"))
OLD = sorted(f for n in range(19, 27) for f in glob.glob(f"data/crawl{n}/*.txt"))

LS, SP, OVER, UNDER = "Long sleeves", "Sleeve prints", "$50+", "Under $50"
BANDS = [
    ("Nirvana", r"nirvana|nevermind|in utero|bleach\b.*(sub ?pop|nirvana)|incesticide|smells like teen|smiley.*(nirvana|cobain)"),
    ("Kurt Cobain", r"cobain|kobain|\bkurt\b.*(1967|1994|memorial|rip|r\.i\.p)"),
    ("Red Hot Chili Peppers", r"red hot chil+i|chil+i peppers?|\brhcp\b|blood ?sugar sex|californication|mother'?s milk|"
                              r"one hot minute|uplift mofo|freaky styley|stadium arcadium|by the way.*(chili|rhcp)"),
    ("Flea / Kiedis / Frusciante", r"\bflea\b(?! ?mar[kc])|kiedis|frusciante|chad smith|hillel slovak"),
    ("Sub Pop", r"sub ?pop"),
    ("Seattle / grunge", r"mudhoney|screaming trees|melvins|green river|mother love bone|temple of the dog|foo fighters.*(199[4-7]|grohl)|"
                         r"dave grohl|courtney love|\bhole\b.*(courtney|live through)|"
                         r"lollapalooza|seattle|\btad\b.*sub ?pop|mark lanegan"),
]
BAND_RE = [(n, re.compile(p, re.I)) for n, p in BANDS]
NOT_NIRVANA = A.NOT_BAND["Nirvana"]
SLEEVE = re.compile(r"sleeve (print|hit|graphic|logo|design)|printed sleeves?|print on (the )?sleeves?|arm print|"
                    r"(back|both) ?(and|&|\+) ?sleeves?|sleeves? printed|ärmel ?(print|druck)|stampa (sulle )?manich|"
                    r"imprimé (sur les )?manches|print op (de )?mouw", re.I)
CLOTHES = re.compile(r"shirt|\btee\b|t-shirt|tshirt|sweat|hoodie|pull\b|pullover|long ?sleeve|longsleeve|maglia|maglietta|"
                     r"felpa|camiseta|camisa|trui|hemd|\btop\b|jacke|veste|giacca|jas\b|jacket|crewneck|jumper|tank|"
                     r"débardeur|canotta|hoody|kapuz|capuche|manches|langarm|maniche|mouw|\bl/?s\b", re.I)
OTHER_STUFF = re.compile(r"vinyle?|vinile|schallplatte|disque|33 ?tours|45 ?tours|\blivre\b|\bbuch\b|\blibro\b|\bboek\b|"
                         r"affiche|plakat|tasse|\bdvd\b|\bcd\b|\blp\b|biglietto|billet|eintrittskarte|ticket|vinyl|poster",
                         re.I)


def bands(title, brand=""):
    out = [n for n, p in BAND_RE if p.search(title)]
    if "Nirvana" in out and NOT_NIRVANA.search(f"{title} {brand}") and not re.search(r"cobain|kurt", title, re.I):
        out.remove("Nirvana")
    return out


def clothing(r):
    t = r["title"]
    if r["src"] in ("Vinted", "Depop"):
        return True                       # searched in clothing categories / clothing-only app
    if r["src"].startswith(("Poshmark", "Mercari")):
        return not NOT_CLOTHES.search(t) or bool(re.search(r"\b(tee|shirt|t-shirt|hoodie|sweatshirt)\b", t, re.I))
    return bool(CLOTHES.search(t)) and not OTHER_STUFF.search(t)


def gather(files):
    yield from A.vinted(files)
    yield from A.depop(files)
    yield from A.poshmark(files)
    yield from mercari(files)
    yield from eu(files)


def rows():
    by = {}
    for fresh, files in ((True, NEW), (False, OLD)):
        for r in gather(files):
            if r["url"] in by or not r.get("image"):
                continue
            words = f"{r['title']} {r.get('alt', '')}"
            b = bands(words, r.get("brand", ""))
            if not b or not clothing(r):
                continue
            try:
                level, notes = A.notes_for(r["title"], r.get("brand", ""))
            except StopIteration:
                level, notes = "", []
            if level == "modern":
                level = ""          # the user judges era from the photos; no "looks modern" labels
            if LS_RE.search(words) and "long sleeve" not in notes:
                notes = ["long sleeve"] + [n for n in notes if n != "tee"]
            if SLEEVE.search(words):
                notes.append("sleeve print")
            if not fresh:
                notes.append("from an earlier crawl (Dec 12-16), may have sold")
            r = {k: v for k, v in r.items() if k != "alt"}
            by[r["url"]] = {**r, "level": level, "notes": notes + [" / ".join(b)], "_b": b,
                            "_ls": bool(LS_RE.search(words)), "_sp": bool(SLEEVE.search(words))}
    out = []
    for x in by.values():
        b, ls, sp = x.pop("_b"), x.pop("_ls"), x.pop("_sp")
        kinds = [OVER if x["usd"] >= 50 else UNDER] + b + ([LS] if ls else []) + ([SP] if sp else [])
        out += [{**x, "kind": k} for k in kinds]
    out.sort(key=lambda r: -r["usd"])
    return out


LS_RE = F.LONG

SUB = ("Red Hot Chili Peppers, Nirvana and Kurt Cobain, plus Flea / Kiedis / Frusciante, Sub Pop and the Seattle bands "
       "around them (Mudhoney, Melvins, Screaming Trees, Mother Love Bone, Hole, early Foo Fighters, Lollapalooza, anything saying Seattle): "
       "__N__ listings, short and long sleeves, any price, nothing taken out for looking modern. Read Dec 16 from "
       "Vinted (all 9 country sites: Germany/EU, Czechia, Denmark, Portugal, Ireland, Greece, UK, US, Australia), "
       "Depop, Poshmark, Mercari US, Leboncoin (France), Kleinanzeigen (Germany), Subito (Italy), Marktplaats "
       "(Netherlands) and 2dehands (Belgium), plus everything the crawls of the last few days kept (marked, may have "
       "sold). The 90s label only comes from title words, so trust your eyes over it. Prices are the seller's price "
       "in USD before fees. Tap a photo to open the listing.")


def main():
    d = rows()
    n = len({r["url"] for r in d})
    F.main(d, OUT, "RHCP + Nirvana hunt", "Red Hot Chili Peppers + Nirvana / Kurt Cobain + Seattle: every listing found",
           SUB.replace("__N__", f"{n:,}"), prefix="r")
    page = (OUT / "index.html").read_text()
    m = re.search(r",KINDS=(\[[^\]]*\]),DATA=", page)
    order = ["all", LS, SP, OVER, UNDER] + [b for b, _ in BANDS]
    have = set(json.loads(m.group(1)))
    page = page[:m.start(1)] + json.dumps([k for k in order if k in have]) + page[m.end(1):]
    (OUT / "index.html").write_text(page)
    return d


if __name__ == "__main__":
    import sys
    d = rows() if "--dry" in sys.argv else main()
    u = {r["url"]: r for r in d}
    print(len(u), Counter(r["src"] for r in u.values()).most_common())
    print(Counter(r["kind"] for r in d).most_common())
