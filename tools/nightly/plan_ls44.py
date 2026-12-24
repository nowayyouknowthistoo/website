"""Nirvana / Kurt Cobain / Sub Pop / grunge long sleeves + hoodies/sweatshirts, every source, fresh (data/crawl44)."""
import sys, json
from urllib.parse import quote_plus, quote
sys.path.insert(0, "/home/user/website/tools/nightly"); sys.path.insert(0, "/home/user/website")
import plan_gr as G, plan10
plan10.D = "/home/user/website/data/crawl44"
EN = ["nirvana long sleeve", "nirvana longsleeve", "nirvana hoodie", "nirvana sweatshirt", "nirvana crewneck", "nirvana sweater",
      "nirvana thermal", "nirvana tie dye", "nirvana bootleg long sleeve", "nirvana memorial long sleeve",
      "kurt cobain long sleeve", "kurt cobain hoodie", "kurt cobain sweatshirt",
      "sub pop long sleeve", "sub pop hoodie", "sub pop sweatshirt", "grunge long sleeve", "nirvana in utero long sleeve",
      "nirvana nevermind long sleeve", "nirvana smiley long sleeve"]
LANG = {"de": ["nirvana langarm", "nirvana pullover", "nirvana manches longues", "nirvana sweat", "nirvana manga larga",
               "nirvana sudadera", "nirvana felpa", "nirvana manica lunga", "nirvana trui", "kurt cobain pullover"],
        "cz": ["nirvana mikina", "nirvana bluza", "nirvana dlouhy rukav", "nirvana longsleeve vintage"],
        "dk": ["nirvana langærmet", "nirvana långärmad", "nirvana huppari", "nirvana hættetrøje"]}
DEEP = ["nirvana long sleeve", "nirvana hoodie", "nirvana sweatshirt", "kurt cobain long sleeve", "nirvana longsleeve"]
APPQ = ["nirvana long sleeve", "vintage nirvana long sleeve", "nirvana hoodie", "nirvana sweatshirt", "nirvana crewneck",
        "kurt cobain long sleeve", "kurt cobain hoodie", "kurt cobain sweatshirt", "sub pop long sleeve", "sub pop hoodie",
        "nirvana tie dye", "nirvana thermal", "nirvana bootleg long sleeve", "nirvana memorial", "grunge long sleeve vintage",
        "nirvana 1993", "nirvana in utero long sleeve", "nirvana nevermind long sleeve"]
EU = [f"https://www.kleinanzeigen.de/s-{t.replace(' ', '-')}/k0" for t in ["nirvana langarm", "nirvana pullover", "nirvana hoodie",
      "nirvana longsleeve", "nirvana sweatshirt", "kurt cobain pullover"]] + \
     [f"https://www.subito.it/annunci-italia/vendita/usato/?q={quote_plus(t)}" for t in ["nirvana felpa", "nirvana manica lunga",
      "nirvana maglia vintage", "kurt cobain felpa"]] + \
     [f"https://www.{h}/q/{quote(t)}/" for h in ("marktplaats.nl", "2dehands.be") for t in ["nirvana longsleeve", "nirvana hoodie",
      "nirvana trui", "nirvana sweater"]] + \
     [f"https://www.kijiji.ca/b-canada/{t.replace(' ', '-')}/k0l0" for t in ["nirvana long sleeve", "nirvana hoodie",
      "nirvana sweatshirt", "kurt cobain shirt", "nirvana vintage"]]
def plan():
    got = plan10.load()
    a = []
    for q in APPQ:
        a += [f"https://www.depop.com/search/?q={quote_plus(q)}",
              f"https://www.mercari.com/search/?keyword={quote(q)}&sortBy=2",
              f"https://poshmark.com/search?query={quote(q)}&type=listings&sort_by=added_desc",
              f"https://poshmark.ca/search?query={quote(q)}&type=listings&sort_by=added_desc"]
    e = [] and [f"https://www.etsy.com/search?q={quote_plus(q)}" + (f"&page={p}" if p > 1 else "") for q in APPQ
         for p in (1, 2, 3) if p == 1 or q in DEEP[:3] or q == "vintage nirvana long sleeve"]
    v = [G.vurl(s, t, 1) for t in EN for s in G.SITES] + [G.vurl(s, t, 1) for s, ts in LANG.items() for t in ts] + \
        [G.vurl(s, t, p) for t in DEEP for s in G.SITES for p in (2, 3)]
    return [u for u in a + EU if u not in got], [u for u in e if u not in got], [u for u in v if u not in got]
a, e, v = plan()
print(f"apps:{len(a)} | etsy:{len(e)} | v:{len(v)}")
n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
for lst, k in ((a, "a"), (e, "e"), (v, "v")):
    while lst and n:
        print(k, json.dumps(lst[:10])); lst = lst[10:]; n -= 1
