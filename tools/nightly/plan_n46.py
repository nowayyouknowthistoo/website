"""Dec 25 rerun: newest listings for Nirvana, Kurt Cobain, RHCP, Smashing Pumpkins, Soundgarden (data/crawl46)."""
import sys, json
from urllib.parse import quote_plus, quote
sys.path.insert(0, "/home/user/website/tools/nightly"); sys.path.insert(0, "/home/user/website")
import plan_gr as G, plan10
plan10.D = "/home/user/website/data/crawl46"
CORE = ["nirvana", "kurt cobain", "red hot chili peppers", "smashing pumpkins", "soundgarden"]
def plan():
    got = plan10.load()
    a = []
    for q in CORE:
        a += [f"https://www.depop.com/search/?q={quote_plus(q + ' shirt')}&sort=newlyListed",
              f"https://www.mercari.com/search/?keyword={quote(q + ' shirt')}&sortBy=2",
              f"https://poshmark.com/search?query={quote(q + ' shirt')}&type=listings&sort_by=added_desc",
              f"https://poshmark.ca/search?query={quote(q + ' shirt')}&type=listings&sort_by=added_desc"]
    v = [G.vurl(s, t, 1) for t in CORE for s in G.SITES] + \
        [G.vurl(s, t, 2) for t in ["nirvana", "red hot chili peppers"] for s in G.SITES]
    return [u for u in a if u not in got], [u for u in v if u not in got]
a, v = plan()
print(f"apps:{len(a)} | v:{len(v)}", file=sys.stderr)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
for lst, k in ((a, "a"), (v, "v")):
    while lst and n:
        print(k, json.dumps(lst[:10])); lst = lst[10:]; n -= 1
