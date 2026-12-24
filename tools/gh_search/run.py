"""Free band search, run by GitHub Actions (.github/workflows/band_search.yml), with no keys or paid services.

Asks each site's own public search (the same requests its web page makes) and saves the raw answers to
data/ghsearch/<date>/<source>.jsonl, one line per search: {"source", "query", "url", "status", "body"}.
The page builders read those files; photos are downloaded later from the sites' image servers.

Sources: Vinted (9 country sites), Depop, Poshmark US. Python standard library only.
Usage: python tools/gh_search/run.py [--only vinted,depop,poshmark] [--limit N]
"""
import argparse
import datetime
import gzip
import http.cookiejar
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import quote, urlencode

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROSTER = json.load(open(os.path.join(ROOT, "data/labels/rosters_89_99.json")))
BANDS = list(dict.fromkeys(b for k, v in ROSTER.items() if not k.startswith("_") for b in v))
UKISH = set(ROSTER["Sarah Records"] + ROSTER["K Records"])
VINTED = {"de": "EUR", "cz": "CZK", "dk": "DKK", "pt": "EUR", "ie": "EUR", "gr": "EUR", "com.au": "AUD",
          "co.uk": "GBP", "com": "USD"}
SP = ["smashing pumpkins long sleeve", "smashing pumpkins longsleeve", "smashing pumpkins hoodie",
      "smashing pumpkins sweatshirt", "smashing pumpkins crewneck", "smashing pumpkins zero",
      "smashing pumpkins siamese dream long sleeve", "smashing pumpkins mellon collie long sleeve",
      "billy corgan long sleeve"]
SP_EU = ["smashing pumpkins langarm", "smashing pumpkins pullover", "smashing pumpkins manches longues",
         "smashing pumpkins sudadera", "smashing pumpkins felpa"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")


def q(b):
    return (b[:-1] + " band") if b.endswith("*") else b


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def get(self, url, accept="application/json, text/plain, */*", referer=None, tries=3):
        h = {"User-Agent": UA, "Accept": accept, "Accept-Language": "en-US,en;q=0.9", "Accept-Encoding": "gzip"}
        if referer:
            h["Referer"] = referer
        for n in range(tries):
            try:
                with self.op.open(urllib.request.Request(url, headers=h), timeout=40) as r:
                    data = r.read()
                    if r.headers.get("Content-Encoding") == "gzip":
                        data = gzip.decompress(data)
                    return r.status, data.decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                body = e.read()[:2000].decode("utf-8", "replace")
                if e.code in (429, 500, 502, 503) and n < tries - 1:
                    time.sleep(20 * (n + 1))
                    continue
                return e.code, body
            except Exception as e:                      # network error: retry, then report
                if n < tries - 1:
                    time.sleep(10)
                    continue
                return 0, repr(e)
        return 0, "gave up"


def vinted_jobs():
    jobs = [(s, t) for t in SP for s in VINTED] + [("de", t) for t in SP_EU]
    jobs += [(s, q(b)) for b in BANDS for s in ("de", "com") + (("co.uk",) if b in UKISH else ())]
    return list(dict.fromkeys(jobs))


def vinted(out, limit):
    clients = {}
    for n, (site, term) in enumerate(vinted_jobs()[:limit]):
        c = clients.get(site)
        if c is None:                                   # the home page sets the anonymous session cookie
            c = clients[site] = Client()
            st, _ = c.get(f"https://www.vinted.{site}/", accept="text/html,application/xhtml+xml")
            print(f"vinted {site} home {st}", flush=True)
        params = {"search_text": term, "catalog_ids": "5,1904", "currency": VINTED[site], "order": "newest_first",
                  "per_page": 96, "page": 1}
        url = f"https://www.vinted.{site}/api/v2/catalog/items?{urlencode(params)}"
        st, body = c.get(url, referer=f"https://www.vinted.{site}/catalog")
        if st == 401:                                   # session expired: get a new cookie once
            clients[site] = c = Client()
            c.get(f"https://www.vinted.{site}/", accept="text/html,application/xhtml+xml")
            st, body = c.get(url, referer=f"https://www.vinted.{site}/catalog")
        save(out, "vinted", term, url, st, body, site=site)
        pause()


def depop(out, limit):
    c = Client()
    terms = [*SP[:6], *[q(b) + " shirt" for b in BANDS]]
    for term in terms[:limit]:
        st = 0
        for url in (f"https://webapi.depop.com/api/v3/search/products/?"
                    f"{urlencode({'what': term, 'items_per_page': 24, 'country': 'us', 'currency': 'USD', 'sort': 'relevance'})}",
                    f"https://www.depop.com/search/?q={quote(term)}"):
            st, body = c.get(url, referer="https://www.depop.com/",
                             accept="text/html" if "/search/?q=" in url else "application/json")
            save(out, "depop", term, url, st, body)
            pause()
            if st == 200:
                break


def poshmark(out, limit):
    c = Client()
    terms = [*SP[:6], *[q(b) + " shirt" for b in BANDS]]
    for term in terms[:limit]:
        req = {"filters": {"department": "All", "inventory_status": ["all"]}, "query": term, "count": 48}
        url = f"https://poshmark.com/vm-rest/posts?{urlencode({'request': json.dumps(req), 'summarize': 'true'})}"
        st, body = c.get(url, referer="https://poshmark.com/")
        if st != 200:
            url = f"https://poshmark.com/search?query={quote(term)}&type=listings&sort_by=added_desc"
            st, body = c.get(url, accept="text/html")
        save(out, "poshmark", term, url, st, body)
        pause()


STATS = {}


def save(out, source, term, url, st, body, **extra):
    STATS.setdefault(source, {}).setdefault(st, 0)
    STATS[source][st] += 1
    with open(os.path.join(out, f"{source}.jsonl"), "a") as fh:
        fh.write(json.dumps({"source": source, "query": term, "url": url, "status": st, "body": body, **extra},
                            ensure_ascii=False) + "\n")
    print(f"{source} {st} {len(body):>7} {term}", flush=True)


def pause():
    time.sleep(1.2 + random.random())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="vinted,depop,poshmark")
    ap.add_argument("--limit", type=int, default=10 ** 6)
    a = ap.parse_args()
    out = os.path.join(ROOT, "data/ghsearch", datetime.datetime.utcnow().strftime("%Y-%m-%d_%H%M"))
    os.makedirs(out, exist_ok=True)
    for name in a.only.split(","):
        try:
            {"vinted": vinted, "depop": depop, "poshmark": poshmark}[name](out, a.limit)
        except Exception as e:                          # one site failing must not stop the others
            print(f"{name} stopped: {e!r}", flush=True)
    summary = {"bands": len(BANDS), "status_counts": STATS}
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1)
    print(json.dumps(summary), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
