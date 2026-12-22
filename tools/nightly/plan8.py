"""crawl27: Nirvana / Kurt Cobain / RHCP + related (Flea, Sub Pop, Seattle, memorial), all time, every app.
Usage: python3 plan8.py N  -> prints the next N batches (10 URLs each, one site family per batch) as JSON lines
with a selector tag: {"sel": "...", "urls": [...]}"""
import glob, json, sys
from urllib.parse import quote_plus, quote
sys.path.insert(0, "/home/user/website/tools/nightly"); sys.path.insert(0, "/home/user/website")
import plan_gr as G
from inventory_finder.vinted_parse import parse
D = "/home/user/website/data/crawl27"
SITES = list(G.SITES)
FIVE = ["de", "pt", "co.uk", "com", "com.au"]
LS = ["nirvana long sleeve", "kurt cobain long sleeve", "red hot chili peppers long sleeve", "nirvana longsleeve",
      "rhcp long sleeve", "nirvana sleeve print", "chili peppers longsleeve"]
CORE = ["nirvana", "kurt cobain", "red hot chili peppers"]
REL = ["nirvana 1993", "nirvana 1994", "nirvana 1992", "nirvana 1991", "nirvana in utero", "nirvana nevermind",
       "nirvana incesticide", "nirvana bleach", "nirvana heart shaped box", "nirvana lithium", "nirvana tour",
       "nirvana smiley vintage", "nirvana sweatshirt", "nirvana hoodie", "kurt cobain memorial", "kurt cobain 1994",
       "kurt cobain 1967", "kurt cobain vintage", "rhcp", "red hot chili peppers vintage", "red hot chili peppers 1992",
       "red hot chili peppers tour", "blood sugar sex magik", "one hot minute", "californication", "mothers milk",
       "uplift mofo", "flea", "anthony kiedis", "john frusciante", "sub pop", "sub pop records", "sub pop loser",
       "seattle grunge", "grunge long sleeve", "mudhoney", "tad sub pop", "screaming trees", "melvins",
       "green river band", "mother love bone", "lollapalooza 1992", "foo fighters 1995", "hole courtney love"]
EU_TERMS = ["nirvana", "kurt cobain", "red hot chili peppers", "chili peppers", "sub pop", "nirvana vintage", "rhcp"]


def eu_url(site, term, p):
    q = quote_plus(term)
    return {"lbc": f"https://www.leboncoin.fr/recherche?text={quote(term)}" + (f"&page={p}" if p > 1 else ""),
            "ka": f"https://www.kleinanzeigen.de/s-{'seite:%d/' % p if p > 1 else ''}{term.replace(' ', '-')}/k0",
            "sub": f"https://www.subito.it/annunci-italia/vendita/usato/?q={q}" + (f"&o={p}" if p > 1 else ""),
            "mp": f"https://www.marktplaats.nl/q/{q}/" + (f"p/{p}/" if p > 1 else ""),
            "2dh": f"https://www.2dehands.be/q/{q}/" + (f"p/{p}/" if p > 1 else "")}[site]


def load():
    got = {}
    for f in glob.glob(D + "/*.txt"):
        try: d = json.load(open(f))
        except Exception: continue
        for r in d.get("results", []): got[r["url"]] = r.get("text") or ""
        for e in d.get("errors", []):
            if e.get("error") != "timeout": got.setdefault(e["url"], None)
    return got


def vinted_next(got, terms, sites, maxp):
    out = []
    for t in terms:
        for s in sites:
            for p in range(1, maxp + 1):
                u = G.vurl(s, t, p)
                if u not in got: out.append(u); break
                if len(parse(got[u] or "", s)) < 80: break
    return out


def plan():
    got = load()
    groups = []      # (selector, urls) in priority order
    groups.append(("v", vinted_next(got, LS, SITES, 5)))
    dep = [f"https://www.depop.com/search/?q={quote_plus(t)}" + s for t in LS + CORE for s in ("&sort=newlyListed", "")]
    posh = [f"https://poshmark.com/search?query={quote(t)}&type=listings" + s for t in LS + CORE for s in ("&sort_by=added_desc", "")]
    merc = [f"https://www.mercari.com/search/?keyword={quote(t)}" + s for t in LS + CORE for s in ("&sortBy=2", "")]
    vc = [f"https://www.vestiairecollective.com/search/?q={quote(t)}" for t in CORE + ["nirvana vintage", "red hot chili peppers vintage", "kurt cobain vintage", "sub pop"]]
    groups.append(("main", [u for u in vc + dep + posh + merc if u not in got]))
    eu = []
    for t in EU_TERMS:
        for site in ("lbc", "ka", "sub", "mp", "2dh"):
            for p in range(1, (4 if t == "nirvana" else 3)):
                u = eu_url(site, t, p)
                if u not in got: eu.append(u); break
    groups.append(("main", eu))
    groups.append(("v", vinted_next(got, CORE, SITES, 10)))
    groups.append(("v", vinted_next(got, REL, FIVE + ["cz", "gr"], 3)))
    groups.append(("main", [f"https://www.depop.com/search/?q={quote_plus(t)}&sort=newlyListed" for t in REL
                            if f"https://www.depop.com/search/?q={quote_plus(t)}&sort=newlyListed" not in got]))
    groups.append(("main", [f"https://poshmark.com/search?query={quote(t)}&type=listings&sort_by=added_desc" for t in REL
                            if f"https://poshmark.com/search?query={quote(t)}&type=listings&sort_by=added_desc" not in got]))
    return groups


if __name__ == "__main__":
    n = int(sys.argv[1]); out = []
    gs = plan()
    print(" | ".join(f"{s}:{len(u)}" for s, u in gs), file=sys.stderr)
    flat = [u for s, urls in gs for u in urls]
    for k in range(0, min(len(flat), 10 * n), 10): print(json.dumps(flat[k:k + 10]))
