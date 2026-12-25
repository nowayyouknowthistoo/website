"""Sub Pop band merchandise list: every 1988-99 band x item types, plus the rare pieces, from Poshmark's public search.
Run by .github/workflows/merch_search.yml. No keys, no login. Saves one compact record per listing (not the raw pages)
to data/merch/posh.jsonl. Usage: python tools/gh_search/merch.py [--limit N]
"""
import argparse
import json
import os
import sys
from urllib.parse import urlencode

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run import Client, ROOT, ROSTER, q, pause

KINDS = ["shirt", "long sleeve", "hoodie", "jacket", "hat", "poster", "promo"]
RARE = ["nirvana vestibule shirt", "nirvana fudge packin", "nirvana lame fest", "nirvana sliver shirt vintage",
        "nirvana bleach long sleeve", "nirvana in utero black brockum", "nirvana heart shaped box giant",
        "nirvana sonic youth tour 91", "nirvana stockholm 1992", "nirvana red hot chili peppers pearl jam 1991 tour",
        "nirvana flower sniffin", "nirvana cow palace bosnia", "sub pop loser shirt", "sub pop jacket", "sub pop poster",
        "sub pop promo", "sub pop hat", "lame fest shirt", "soundgarden louder than shirt",
        "soundgarden badmotorfinger sweatshirt", "soundgarden total godhead", "mudhoney wrestler shirt",
        "tad 8 way santa shirt", "coffin break shirt", "mother love bone shirt", "who the fuck is alice shirt",
        "pearl jam mookie blaylock", "pearl jam rock candy shirt", "kill rock stars shirt vintage",
        "charles peterson print nirvana", "frank kozik poster nirvana", "art chantry poster"]


def terms():
    bands = list(dict.fromkeys(ROSTER["Sub Pop"]))
    return RARE + [f"{q(b)} {k}" for k in KINDS for b in bands]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10 ** 6)
    a = ap.parse_args()
    out = os.path.join(ROOT, "data/merch")
    os.makedirs(out, exist_ok=True)
    c, seen, status, bad = Client(), set(), {}, 0
    with open(os.path.join(out, "posh.jsonl"), "w") as fh:
        for n, term in enumerate(terms()[:a.limit]):
            req = {"filters": {"department": "All", "inventory_status": ["all"]}, "query": term, "count": 48}
            url = f"https://poshmark.com/vm-rest/posts?{urlencode({'request': json.dumps(req), 'summarize': 'true'})}"
            st, body = c.get(url, referer="https://poshmark.com/")
            status[st] = status.get(st, 0) + 1
            try:
                items = json.loads(body).get("data", []) if st == 200 else []
            except ValueError:
                items = []
            for it in items:
                if not it.get("id") or it["id"] in seen:
                    continue
                seen.add(it["id"])
                fh.write(json.dumps({
                    "id": it["id"], "query": term, "title": it.get("title", ""), "brand": it.get("brand", ""),
                    "size": it.get("size", ""), "price": (it.get("price_amount") or {}).get("val") or it.get("price"),
                    "photo": it.get("picture_url", ""), "status": (it.get("inventory") or {}).get("status", ""),
                    "condition": it.get("condition", "")}, ensure_ascii=False) + "\n")
            fh.flush()
            print(f"{n + 1} {st} {len(items):>3} {term}", flush=True)
            bad = bad + 1 if st != 200 else 0
            if bad >= 8:                        # the site is refusing: stop instead of pushing on
                print("stopping: repeated refusals", flush=True)
                break
            pause()
    json.dump({"searches": sum(status.values()), "status_counts": status, "listings": len(seen)},
              open(os.path.join(out, "summary.json"), "w"), indent=1)
    print(status, len(seen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
