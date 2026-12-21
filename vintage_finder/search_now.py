"""Search every site at once, only when you ask. Results stream to the page as each site's pages arrive.

Each site runs in its own thread with its own kept-open connection, so one slow or blocked site doesn't hold up
the others. Everything found is saved, so each search builds up an all-time list.
"""

import itertools
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config, dates
from .net import SiteError, session
from .sources import LABELS, SOURCES

_sessions, _locks = {}, {}
_guard = threading.Lock()
POOL = ThreadPoolExecutor(max_workers=24)
JOBS = {}
_ids = itertools.count(1)


def sites_for(chosen=None):
    """config.SITES with "vinted" meaning every country in config.VINTED; chosen narrows it down
    ("vinted" or "vinted-de" style names)."""
    out = []
    for site in config.SITES:
        out += [f"vinted-{c}" for c in config.VINTED] if site == "vinted" else [site]
    out = [s for s in out if s in SOURCES]
    if chosen:
        want = set(chosen)
        out = [s for s in out if s in want or (s.startswith("vinted-") and "vinted" in want)]
    return out


class Recorder:
    """Wraps a site connection and keeps the last thing the site sent, to save when something goes wrong."""

    def __init__(self, s):
        self.s, self.last = s, None

    def get(self, url, **kw):
        r = self.s.get(url, **kw)
        self.last = (url, getattr(r, "status_code", "?"), getattr(r, "text", ""))
        return r

    def post(self, url, **kw):
        return self.s.post(url, **kw)

    def __getattr__(self, name):
        return getattr(self.s, name)

    def __setattr__(self, name, value):
        if name in ("s", "last"):
            object.__setattr__(self, name, value)
        else:
            setattr(self.s, name, value)


def save_debug(site, rec, note=""):
    if not rec or not rec.last:
        return ""
    try:
        Path(config.DEBUG_DIR).mkdir(parents=True, exist_ok=True)
        f = Path(config.DEBUG_DIR) / f"{site}.html"
        url, code, text = rec.last
        f.write_text(f"<!-- {url}\nstatus {code}\n{note} -->\n{text or ''}", errors="replace")
        return str(f)
    except OSError:
        return ""


class Job:
    def __init__(self, q, sites, depth, store, test=False):
        self.id = str(next(_ids))
        self.q, self.depth, self.store, self.test = q, depth, store, test
        self.started = time.time()
        self.rows, self.lock, self.done = [], threading.Lock(), False
        self.sites = {s: {"label": LABELS.get(s, s), "state": "waiting", "found": 0, "new": 0, "pages": 0,
                          "error": ""} for s in sites}
        self.ctx = store.start_search(q, depth=depth) if store and not test else {"first": True, "marks": {}}
        self.seen = set()

    def add(self, rows):
        with self.lock:
            for r in rows:
                if r["key"] not in self.seen:
                    self.seen.add(r["key"])
                    self.rows.append(r)

    def snapshot(self, start=0):
        with self.lock:
            return {"id": self.id, "query": self.q, "rows": self.rows[start:], "total": len(self.rows),
                    "new": sum(1 for r in self.rows if r.get("new")), "sites": self.sites, "done": self.done,
                    "seconds": round(time.time() - self.started, 1), "first": self.ctx.get("first")}


def _fetch(site, q, s, page, state):
    """One page, retried once after a short wait when the site says "too many requests"."""
    for attempt in (1, 2):
        try:
            return SOURCES[site](q, s, page=page, state=state)
        except SiteError as e:
            if attempt == 1 and "429" in str(e):
                time.sleep(config.RETRY_AFTER_SECONDS)
                continue
            raise


def _run_site(job, site, deadline):
    st = job.sites[site]
    with _guard:
        lock = _locks.setdefault(site, threading.Lock())
    with lock:  # one search at a time per site
        fam = dates.family(site)
        pages = 1 if job.test else config.PAGES.get(job.depth, config.PAGES["quick"]).get(fam, 1)
        mark = job.ctx["marks"].get(site)
        state, seen_ids, rec = {}, set(), None
        for page in range(1, pages + 1):
            if page > 1:
                if time.time() + config.PAGE_GAP_SECONDS + 20 > deadline:
                    st["error"] = f"stopped after page {page - 1} (time limit)"
                    break
                time.sleep(config.PAGE_GAP_SECONDS)
            st["state"] = f"page {page}"
            s = _sessions.get(site) or session()
            _sessions[site] = s
            rec = Recorder(s)
            try:
                got = _fetch(site, q=job.q, s=rec, page=page, state=state)
            except SiteError as e:
                if e.blocked:
                    _sessions.pop(site, None)  # a fresh connection next time
                st["error"] = str(e) if page == 1 else f"stopped at page {page}: {e}"
                st["debug"] = save_debug(site, rec, str(e))
                break
            except Exception as e:
                _sessions.pop(site, None)
                msg = f"{type(e).__name__}: {str(e)[:160]}"
                st["error"] = msg if page == 1 else f"stopped at page {page}: {msg}"
                st["debug"] = save_debug(site, rec, msg + "\n" + traceback.format_exc()[-1500:])
                break
            fresh = [it for it in got if it.get("id") and it["id"] not in seen_ids]
            seen_ids.update(it["id"] for it in fresh)
            if page == 1 and fresh:
                for it in fresh:
                    dates.stamp(it)
                dates.learn(fam, [it["order"] for it in fresh if fam in ("vinted", "depop") and it.get("order")])
            if job.store and not job.test:
                rows = job.store.save_page(job.q, site, fresh, job.ctx, job.started)
            else:
                rows = [{**dates.stamp(it), "key": f'{fam}:{it["id"]}', "new": 0} for it in fresh]
            job.add(rows)
            st["found"] += len(rows)
            st["new"] += sum(1 for r in rows if r.get("new"))
            st["pages"] = page
            if job.test and page == 1 and not fresh:
                st["debug"] = save_debug(site, rec, "no listings on the page")
            if len(fresh) < 10:  # last page (or the site repeats itself)
                break
            # a repeat search: once a whole page is older than what you saw last time, the rest is known too
            if (config.STOP_AT_KNOWN and job.depth != "max" and mark is not None
                    and all(r.get("ord") is not None and r["ord"] <= mark for r in rows)):
                break
        st["state"] = "error" if st["error"] and not st["found"] else "done"
        if job.store and not job.test:
            job.store.log_run(site, job.q, st["found"], st["new"], st["error"])


def start(q, store=None, sites=None, depth="quick", test=False):
    q = " ".join(str(q).split())[:100]
    depth = depth if depth in config.PAGES else "quick"
    job = Job(q, sites_for(sites), depth, store, test)
    JOBS[job.id] = job
    for old in [k for k, j in JOBS.items() if j.done and time.time() - j.started > 3600]:
        JOBS.pop(old, None)
    deadline = job.started + config.SEARCH_SECONDS

    def run():
        futures = [POOL.submit(_run_site, job, site, deadline) for site in job.sites]
        for f in futures:
            try:
                f.result(timeout=max(1, deadline - time.time()))
            except Exception:
                pass
        for st in job.sites.values():
            if st["state"] not in ("done", "error"):
                st["state"], st["error"] = "error", st["error"] or "too slow, skipped this time"
        if store and not test:
            store.finish_search(q, q, depth, len(job.rows), sum(1 for r in job.rows if r.get("new")), job.started)
        job.done = True

    threading.Thread(target=run, daemon=True).start()
    return job


def search(q, store=None, sites=None, depth="quick", timeout=None):
    """Run a search to the end and return its snapshot (for the command line and tests)."""
    job = start(q, store, sites, depth)
    end = time.time() + (timeout or config.SEARCH_SECONDS + 10)
    while not job.done and time.time() < end:
        time.sleep(0.05)
    return job.snapshot()
