"""Dec 28 rerun: nine regulars + Alice in Chains, Dr Dre, Butthole Surfers (data/crawl50)."""
import sys, json
from urllib.parse import quote_plus, quote
sys.path.insert(0, "/home/user/website/tools/nightly"); sys.path.insert(0, "/home/user/website")
import plan_gr as G, plan10
plan10.D = "/home/user/website/data/crawl50"
CORE = ["nirvana", "red hot chili peppers", "smashing pumpkins", "soundgarden", "sade", "patti smith", "radiohead",
        "sub pop", "dinosaur jr", "alice in chains", "dr dre", "butthole surfers"]
def plan():
    got = plan10.load()
    a = []
    for t in CORE:
        q = t if t == "sub pop" else t + " shirt"
        a += [f"https://www.depop.com/search/?q={quote_plus(q)}&sort=newlyListed",
              f"https://www.mercari.com/search/?keyword={quote(q)}&sortBy=2",
              f"https://poshmark.com/search?query={quote(q)}&type=listings&sort_by=added_desc",
              f"https://poshmark.ca/search?query={quote(q)}&type=listings&sort_by=added_desc"]
    v = [G.vurl(s, t, 1) for t in CORE if t != "sub pop" for s in G.SITES]
    v += [f"https://www.vinted.{s}/catalog?search_text=sub+pop&currency={c}&order=newest_first&page=1" for s, c in G.SITES.items()]
    v += [G.vurl(s, "nirvana", 2) for s in G.SITES]
    return [u for u in a if u not in got], [u for u in v if u not in got]
a, v = plan()
print(f"apps:{len(a)} | v:{len(v)}", file=sys.stderr)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 0
for lst, k in ((a, "a"), (v, "v")):
    while lst and n:
        print(k, json.dumps(lst[:10])); lst = lst[10:]; n -= 1
