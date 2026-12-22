"""Nirvana / Kurt Cobain nightly rerun planner (data/crawl41 by default; NV_CRAWL overrides)."""
import json, sys, re
from urllib.parse import quote_plus, quote
sys.path.insert(0, "/home/user/website/tools/nightly"); sys.path.insert(0, "/home/user/website")
import plan_gr as G, plan10
from plan8 import eu_url
import os
plan10.D = os.environ.get("NV_CRAWL", "/home/user/website/data/crawl41")
SITES = list(G.SITES)
CORE = ["nirvana", "kurt cobain"]
LS = ["nirvana long sleeve", "kurt cobain long sleeve", "nirvana longsleeve"]
REL = ["nirvana nevermind", "nirvana in utero", "nirvana smiley", "nirvana vintage", "nirvana 1993", "nirvana 1992",
       "nirvana bleach", "nirvana incesticide", "nirvana heart shaped box", "nirvana lithium", "nirvana sweatshirt",
       "nirvana hoodie", "kurt cobain memorial", "kurt cobain vintage", "nirvana tour", "nirvana bootleg"]
APPS = CORE + LS + ["nirvana shirt", "kurt cobain shirt", "vintage nirvana", "nirvana nevermind", "nirvana in utero",
                    "nirvana smiley", "nirvana sweatshirt", "nirvana hoodie", "kurt cobain memorial", "nirvana 1993",
                    "nirvana bootleg", "nirvana incesticide", "nirvana bleach", "nirvana sub pop"]
EU = ["nirvana", "kurt cobain", "nirvana vintage", "nirvana t-shirt", "nirvana shirt"]
def vnext(got, terms, maxp):
    out = []
    for t in terms:
        for s in SITES:
            for p in range(1, maxp + 1):
                u = G.vurl(s, t, p)
                if u not in got: out.append(u); break
                if len(set(re.findall(r"/items/(\d+)", got[u] or ""))) < 80: break
    return out
def plan():
    got = plan10.load(); gs = []
    m = []
    for q in APPS:
        m += [f"https://www.depop.com/search/?q={quote_plus(q)}",
              f"https://poshmark.com/search?query={quote(q)}&type=listings&sort_by=added_desc",
              f"https://www.mercari.com/search/?keyword={quote(q)}&sortBy=2"]
    for q in CORE + LS + ["nirvana shirt", "vintage nirvana"]:
        m += [f"https://poshmark.com/search?query={quote(q)}&type=listings", f"https://www.mercari.com/search/?keyword={quote(q)}"]
    # Grailed, Etsy, Vestiaire, Leboncoin and eBay left out: they block automated fetches or return nothing
    m += [eu_url(s, t, p) for t in EU for s in ("ka", "sub", "mp", "2dh") for p in ((1, 2, 3) if t == "nirvana" else (1,))]
    gs.append(("a", [u for u in dict.fromkeys(m) if u not in got]))
    gs.append(("v", vnext(got, CORE, 3) + vnext(got, LS, 2)))
    gs.append(("v", vnext(got, REL, 1)))
    gs.append(("v", vnext(got, CORE, 10)))
    gs.append(("v", vnext(got, REL, 2)))
    return gs
if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    gs = plan(); seen = set(); flat = []
    for s, urls in gs:
        for u in urls:
            if u not in seen: seen.add(u); flat.append((s, u))
    print(" | ".join(f"{s}:{len(u)}" for s, u in gs))
    for s in ("a", "v"):
        lst = [u for k, u in flat if k == s]
        while lst and n: print(s, json.dumps(lst[:10])); lst = lst[10:]; n -= 1
