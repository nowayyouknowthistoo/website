"""The page's search box: search every site at once, right now, and return everything found (not just new posts).

Each site runs in its own thread with its own kept-open connection, so one slow or blocked site doesn't hold up
the others. Results are also saved, so the new-posts inbox knows about them.
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait

from . import config
from .net import SiteError, session
from .vintage import analyse

_sessions, _locks, _blocked_until = {}, {}, {}
_guard = threading.Lock()
POOL = ThreadPoolExecutor(max_workers=16)


def _one(site, q, deadline):
    """All result pages of one site, as many as config.SEARCH_PAGES allows before the deadline.
    Returns (listings, problem): a problem on a later page keeps what the earlier pages found."""
    from .poller import SOURCES
    with _guard:
        lock = _locks.setdefault(site, threading.Lock())
    with lock:  # one search at a time per site
        if time.time() < _blocked_until.get(site, 0):
            mins = int((_blocked_until[site] - time.time()) // 60) + 1
            return [], f"paused for {mins} more min (it blocked us)"
        pages = config.SEARCH_PAGES.get(site.split("-")[0], 1)
        out, seen, problem = [], set(), ""
        for page in range(1, pages + 1):
            if page > 1:
                if time.time() + config.SEARCH_PAGE_GAP_SECONDS > deadline:
                    problem = f"stopped after page {page - 1} (time limit)"
                    break
                time.sleep(config.SEARCH_PAGE_GAP_SECONDS)
            s = _sessions.get(site) or session()
            _sessions[site] = s
            try:
                got = SOURCES[site](q, s, page=page)
            except SiteError as e:
                if e.blocked:
                    _blocked_until[site] = time.time() + config.BLOCKED_PAUSE_SECONDS
                    _sessions.pop(site, None)
                problem = str(e) if page == 1 else f"stopped at page {page}: {e}"
                break
            except Exception as e:
                _sessions.pop(site, None)
                msg = f"{type(e).__name__}: {str(e)[:150]}"
                problem = msg if page == 1 else f"stopped at page {page}: {msg}"
                break
            fresh = []
            for it in got:
                if it.get("id") not in seen:
                    seen.add(it.get("id"))
                    fresh.append(it)
            out += fresh
            if len(fresh) < 10:  # last page (or the site repeats itself)
                break
        return out, problem


def search(q, store=None, sites=None, timeout=None):
    """Returns {"listings": [...], "sites": {site: {"found": n, "error": "..."}}, "seconds": t}."""
    from .poller import loops
    q = " ".join(str(q).split())[:100]
    started = time.time()
    timeout = timeout or config.SEARCH_SECONDS
    sites = sites or loops()
    futures = {site: POOL.submit(_one, site, q, started + timeout - 3) for site in sites}
    wait(futures.values(), timeout=timeout)
    out, report = [], {}
    for site, f in futures.items():
        if not f.done():
            report[site] = {"found": 0, "error": "too slow, skipped this time"}
            continue
        items, err = f.result()
        report[site] = {"found": len(items), "error": err}
        if store and items:
            try:
                store.save(items, query=q, site=site, old=True)
                store.log_run(site, q, len(items), 0)
            except Exception:
                pass
        elif store and err:
            store.log_run(site, q, 0, 0, err[:300])
        for it in items:
            v = analyse(str(it.get("title") or ""), str(it.get("brand") or ""), str(it.get("desc") or ""),
                        it.get("price") if isinstance(it.get("price"), (int, float)) else None)
            out.append({"key": f'{it["site"]}:{it["id"]}', "site": it["site"], "url": it["url"],
                        "title": it.get("title") or "", "price": it.get("price") if isinstance(it.get("price"), (int, float)) else None,
                        "was": it.get("was"), "size": it.get("size") or "", "brand": it.get("brand") or "",
                        "image": it.get("image") or "", "descr": it.get("desc") or "",
                        "band": v["band"] or "Other band", "score": v["score"], "modern": int(v["modern"]),
                        "flags": v["flags"], "tag": v["tag"], "shirt": v["shirt"], "first_seen": started})
    seen, unique = set(), []
    for r in out:
        if r["key"] not in seen:
            seen.add(r["key"])
            unique.append(r)
    return {"query": q, "listings": unique, "sites": report, "seconds": round(time.time() - started, 1)}
