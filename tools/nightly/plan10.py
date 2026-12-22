"""crawl29: Ralph Steadman / Fear and Loathing / Hunter S. Thompson / Gonzo, all time, every app."""
import glob, json, sys
from urllib.parse import quote_plus, quote
sys.path.insert(0, "/home/user/website/tools/nightly"); sys.path.insert(0, "/home/user/website")
import plan_gr as G
from plan8 import eu_url
from inventory_finder.vinted_parse import parse
D = "/home/user/website/data/crawl29"
SITES = list(G.SITES)
FIVE = ["de", "pt", "co.uk", "com", "com.au"]
CORE = ["ralph steadman", "fear and loathing", "hunter s thompson", "gonzo"]
EXTRA = ["fear and loathing in las vegas", "hunter thompson", "steadman", "raoul duke", "flying dog brewery",
         "gonzo fist", "fear and loathing long sleeve", "fear and loathing 1998", "gonzo journalism"]
LOCAL = [("de", "las vegas parano"), ("de", "paura e delirio a las vegas"), ("de", "angst und schrecken in las vegas"),
         ("de", "miedo y asco en las vegas")]
APPS = CORE + ["fear and loathing in las vegas", "steadman", "flying dog", "gonzo fist", "hunter thompson shirt",
               "fear and loathing long sleeve", "fear and loathing vintage"]
EU_TERMS = ["steadman", "fear and loathing", "hunter s thompson", "las vegas parano", "paura e delirio",
            "angst und schrecken las vegas", "gonzo thompson"]

def load():
    got = {}
    for f in glob.glob(D + "/*.txt"):
        try: d = json.load(open(f))
        except Exception: continue
        for r in d.get("results", []): got[r["url"]] = r.get("text") or ""
        for e in d.get("errors", []):
            if e.get("error") != "timeout": got.setdefault(e["url"], None)
    return got

def vnext(got, pairs, maxp):
    out = []
    for s, t in pairs:
        for p in range(1, maxp + 1):
            u = G.vurl(s, t, p)
            if u not in got: out.append(u); break
            if len(parse(got[u] or "", s)) < 80: break
    return out

def plan():
    got = load(); gs = []
    gs.append(("v", vnext(got, [(s, t) for t in CORE for s in SITES], 10)))
    m = []
    for t in APPS:
        m += [f"https://www.depop.com/search/?q={quote_plus(t)}&sort=newlyListed", f"https://www.depop.com/search/?q={quote_plus(t)}",
              f"https://poshmark.com/search?query={quote(t)}&type=listings&sort_by=added_desc",
              f"https://poshmark.com/search?query={quote(t)}&type=listings",
              f"https://www.mercari.com/search/?keyword={quote(t)}&sortBy=2", f"https://www.mercari.com/search/?keyword={quote(t)}"]
    for t in EU_TERMS:
        m += [eu_url(s, t, 1) for s in ("lbc", "ka", "sub", "mp", "2dh")]
    gs.append(("main", [u for u in m if u not in got]))
    gs.append(("v", vnext(got, [(s, t) for t in EXTRA for s in FIVE] + LOCAL, 3)))
    return gs

if __name__ == "__main__":
    n = int(sys.argv[1]); gs = plan()
    print(" | ".join(f"{s}:{len(u)}" for s, u in gs), file=sys.stderr)
    for s, urls in gs:
        for k in range(0, len(urls), 10):
            if n <= 0: break
            print(json.dumps({"sel": s, "urls": urls[k:k + 10]})); n -= 1
