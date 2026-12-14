"""Keeps every site searching non-stop: your watches first, then the broad fresh searches, then the band list.

Each site runs in its own thread, one request every REQUEST_GAP_SECONDS, always picking whichever search is
most overdue. New listings are stored the moment they're seen and the page picks them up within seconds.
"""

import json
import threading
import time
import traceback
from pathlib import Path

from . import config
from .net import SiteError, session
from .sources import depop, ebay, poshmark, vinted

# Every source: (query, session, page=1) -> listings
SOURCES = {"depop": depop.search, "ebay": ebay.search, "poshmark": poshmark.search}
for _loop in vinted.COUNTRIES:  # one loop per Vinted country site
    SOURCES[_loop] = (lambda loop: lambda q, s, page=1: vinted.search(q, s, loop, page))(_loop)


def load_watches():
    try:
        got = json.loads(Path(config.WATCHES_PATH).read_text())
    except (OSError, ValueError):
        return []
    return [w for w in got if isinstance(w, str) and w.strip()] if isinstance(got, list) else []


def save_watches(watches):
    Path(config.WATCHES_PATH).parent.mkdir(parents=True, exist_ok=True)
    Path(config.WATCHES_PATH).write_text(json.dumps(watches, indent=1))


def jobs():
    """(query, band hint, re-run interval) for everything that should be searched."""
    out = [(w, w.title(), config.WATCH_SECONDS) for w in load_watches()]
    out += [(q, None, config.FRESH_SECONDS) for q in config.FRESH]
    out += [(q, band, config.MAIN_SECONDS if i == 0 else config.BAND_SECONDS)
            for band, qs in config.SEARCHES.items() for i, q in enumerate(qs)]
    return out


def run_one(store, site, s, q, band, log=print):
    """Run one search. Returns the number of new listings, or -1 when the site blocked us (so slow down)."""
    try:
        items = SOURCES[site](q, s)
        new = store.save(items, query=q, band_hint=band, site=site)
        store.log_run(site, q, len(items), new)
        if new:
            log(f"  {site:9} +{new:3} new  '{q}'")
        return new
    except SiteError as e:
        store.log_run(site, q, 0, 0, str(e)[:300])
        log(f"  {site:9} '{q}': {e}")
        return -1 if e.blocked else 0
    except Exception as e:  # one bad site or search shouldn't stop the rest
        store.log_run(site, q, 0, 0, f"{type(e).__name__}: {e}"[:300])
        log(f"  {site:9} failed '{q}': {type(e).__name__}: {str(e)[:120]}")
        return 0


def gap(site):
    return config.VINTED_GAP_SECONDS if site.startswith("vinted") else config.REQUEST_GAP_SECONDS


def site_loop(store, site, log=print, stop=None):
    s, last_run, pause = session(), {}, 0
    while not (stop and stop.is_set()):
        try:
            now = time.time()
            # Most overdue first; a search never run (e.g. a watch you just added) is the most overdue of all.
            q, band, every = max(jobs(), key=lambda j: (now - last_run.get(j[0], 0)) / j[2])
            if now - last_run.get(q, 0) < every:
                time.sleep(1)
                continue
            last_run[q] = now
            if run_one(store, site, s, q, band, log) == -1:
                # Blocked: wait 2 min, then 4, 8 ... up to 30, with a fresh connection, so the site calms down
                pause = min(max(pause * 2, config.BLOCKED_PAUSE_SECONDS), config.BLOCKED_MAX_PAUSE_SECONDS)
                log(f"  {site:9} pausing {pause // 60} min because it blocked us")
                s = session()
                (stop.wait if stop else time.sleep)(pause)
            else:
                pause = 0
        except Exception:
            traceback.print_exc()
        (stop.wait if stop else time.sleep)(gap(site))


def loops():
    """The site loops to run: config.SITES, with "vinted" meaning every Vinted country in config.VINTED."""
    out = []
    for site in config.SITES:
        out += [f"vinted-{c}" for c in config.VINTED if f"vinted-{c}" in SOURCES] if site == "vinted" else [site]
    return [x for x in out if x in SOURCES]


def forever(store, log=print, stop=None):
    from . import notify
    for site in loops():
        threading.Thread(target=site_loop, args=(store, site, log, stop), daemon=True).start()
    threading.Thread(target=notify.watch, args=(store, stop), daemon=True).start()
    while not (stop and stop.is_set()):  # a one-line health check per site every minute
        (stop.wait if stop else time.sleep)(60)
        for st in store.status():
            note = "  <- nothing coming back, probably blocked" if st["runs"] >= 3 and not st["found"] else ""
            log(f"[last hour] {st['site']:9} {st['runs']} searches, {st['found'] or 0} listings seen, "
                f"{st['new'] or 0} new, {st['errors'] or 0} errors{note}")


def run_once(store, sites=None, log=print):
    total = 0
    for site in sites or loops():
        s = session()
        for q, band, _ in jobs():
            got = run_one(store, site, s, q, band, log)
            if got == -1:
                log(f"  {site:9} blocked, skipping the rest of its searches this time")
                break
            total += got
            time.sleep(gap(site))
    return total
