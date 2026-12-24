"""Overnight check, Dec 20: page 1 newest for the 36 bands on every site, into crawl43."""
import sys, json
from urllib.parse import quote_plus, quote
sys.path.insert(0, "/home/user/website/tools/nightly"); sys.path.insert(0, "/home/user/website")
import plan_gr as G, plan10
plan10.D = "/home/user/website/data/crawl43"
CORE = ["nirvana", "kurt cobain", "red hot chili peppers", "smashing pumpkins", "sade", "sinead", "ride band", "soundgarden"]
LIKE = ["mazzy star", "cocteau twins", "my bloody valentine", "lush band", "swervedriver", "teenage fanclub", "the breeders",
        "belly band", "veruca salt", "garbage band", "bjork", "sugarcubes", "portishead", "massive attack",
        "everything but the girl", "elastica", "silverchair", "bush band", "radiohead", "hope sandoval", "jesus and mary chain",
        "chapterhouse", "pale saints", "the verve", "foo fighters", "red house painters"]
VT = CORE + LIKE
APPS = [f"{b} shirt" for b in CORE + LIKE]
def plan():
    got = plan10.load()
    a = []
    for q in APPS:
        a += [f"https://www.depop.com/search/?q={quote_plus(q)}",
              f"https://www.mercari.com/search/?keyword={quote(q)}&sortBy=2",
              f"https://poshmark.com/search?query={quote(q)}&type=listings&sort_by=added_desc"]
    v = [G.vurl(s, t, 1) for t in VT for s in G.SITES] + [G.vurl(s, t, 2) for t in ["nirvana", "kurt cobain", "red hot chili peppers"] for s in G.SITES]
    return [u for u in a if u not in got], [u for u in v if u not in got]
a, v = plan()
print(f"apps:{len(a)} | v:{len(v)}")
n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
for lst, k in ((a, "a"), (v, "v")):
    while lst and n:
        print(k, json.dumps(lst[:10])); lst = lst[10:]; n -= 1
