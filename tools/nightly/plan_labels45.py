"""Smashing Pumpkins long sleeves/hoodies + every Sub Pop / K / Sarah band (1989-99) tees and long sleeves (data/crawl45)."""
import sys, json
from urllib.parse import quote_plus, quote
sys.path.insert(0, "/home/user/website/tools/nightly"); sys.path.insert(0, "/home/user/website")
import plan_gr as G, plan10
plan10.D = "/home/user/website/data/crawl45"
R = json.load(open("/home/user/website/data/labels/rosters_89_99.json"))
BANDS = list(dict.fromkeys(b for k, v in R.items() if not k.startswith("_") for b in v))
UKISH = set(R["Sarah Records"] + R["K Records"])
def q(b):
    return (b[:-1] + " band") if b.endswith("*") else b
SP = ["smashing pumpkins long sleeve", "smashing pumpkins longsleeve", "smashing pumpkins hoodie", "smashing pumpkins sweatshirt",
      "smashing pumpkins crewneck", "smashing pumpkins zero", "smashing pumpkins siamese dream long sleeve",
      "smashing pumpkins mellon collie long sleeve", "billy corgan long sleeve"]
SPL = {"de": ["smashing pumpkins langarm", "smashing pumpkins pullover", "smashing pumpkins manches longues",
              "smashing pumpkins sudadera", "smashing pumpkins felpa"]}
SPD = ["smashing pumpkins long sleeve", "smashing pumpkins hoodie"]
SPA = ["smashing pumpkins long sleeve", "vintage smashing pumpkins long sleeve", "smashing pumpkins hoodie",
       "smashing pumpkins sweatshirt", "smashing pumpkins zero shirt", "smashing pumpkins 1996 long sleeve",
       "smashing pumpkins crewneck", "billy corgan zero"]
def apps(t, ca=False):
    out = [f"https://www.depop.com/search/?q={quote_plus(t)}", f"https://www.mercari.com/search/?keyword={quote(t)}&sortBy=2",
           f"https://poshmark.com/search?query={quote(t)}&type=listings&sort_by=added_desc"]
    out = out if ca else out[:2]
    return out + ([f"https://poshmark.ca/search?query={quote(t)}&type=listings&sort_by=added_desc"] if ca else [])
def plan():
    got = plan10.load()
    a = [u for t in SPA for u in apps(t, True)] + [u for b in BANDS for u in apps(q(b) + " shirt")]
    v = [G.vurl(s, t, 1) for t in SP for s in G.SITES] + [G.vurl(s, t, 1) for s, ts in SPL.items() for t in ts] + \
        [G.vurl(s, t, p) for t in SPD for s in G.SITES for p in (2, 3)] + \
        [G.vurl(s, q(b), 1) for b in BANDS for s in ("de", "com") + (("co.uk",) if b in UKISH else ())]
    return [u for u in a if u not in got], [u for u in v if u not in got]
a, v = plan()
print(f"apps:{len(a)} | v:{len(v)} | bands:{len(BANDS)}")
n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
for lst, k in ((a, "a"), (v, "v")):
    while lst and n:
        print(k, json.dumps(lst[:10])); lst = lst[10:]; n -= 1
