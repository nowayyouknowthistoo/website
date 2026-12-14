"""Vintage Finder: searches Depop, eBay, Poshmark and every Vinted country non-stop and shows new vintage band
shirts on a local web page within seconds of finding them.

  python -m vintage_finder              # search forever + open http://localhost:8765
  python -m vintage_finder --once       # one search pass, then exit
  python -m vintage_finder --sites ebay vinted
"""

import argparse
import json
import os
import sys
import threading
import time
import webbrowser

from . import VERSION, config
from .net import CHROME
from .poller import forever, loops, run_once
from .seed import import_saved
from .server import make_server
from .sources.ebay import keys
from .store import Store


def _ask(port, path, method="GET", timeout=3):
    # http.client rather than urllib: urllib asks macOS for proxy settings, which can crash the copy that
    # carries on in the background (macOS dislikes that lookup happening before a fork)
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request(method, path, body=b"{}" if method == "POST" else None)
        return json.loads(c.getresponse().read())
    finally:
        c.close()


def running_copy(port):
    """What Vintage Finder already answers on this port: {"version", "home"}, or None."""
    try:
        j = _ask(port, "/api/listings?after=9e12")
        return {"version": j.get("version"), "home": j.get("home"), "code": j.get("code")} if "listings" in j else None
    except Exception:
        return None


def already_running(port):
    return running_copy(port) is not None


def is_current(info):
    """The running copy is this version and its folder still exists (replacing the VintageFinder folder in
    Finder deletes it from under a running copy, which then keeps going with nowhere to save)."""
    return (info.get("version") == VERSION and os.path.isdir(info.get("home") or "/nonexistent")
            and os.path.isfile(os.path.join(info.get("code") or "/nonexistent", "__main__.py")))


def take_over(port, store, log=print):
    """An older or orphaned copy is running: copy what it found into this one's database, then stop it."""
    try:
        rows = _ask(port, "/api/listings?old=1", timeout=60).get("listings") or []
        by_site = {}
        for r in rows:
            site, _, lid = str(r.get("key", "")).partition(":")
            if lid:
                by_site.setdefault(site, []).append({**r, "id": lid, "desc": r.get("descr", "")})
        for site, items in by_site.items():
            store.save(items, site=site, old=True)
        log(f"  Took over from an older copy: kept {len(rows)} listings it had found")
    except Exception as e:
        log(f"  Couldn't copy listings from the older copy ({type(e).__name__})")
    try:
        _ask(port, "/api/quit", "POST")
    except Exception:
        pass
    for _ in range(50):
        if not already_running(port):
            return True
        time.sleep(0.2)
    return False


def open_window(url):
    """An app-style window (Chrome or Edge without the address bar) when one is installed, else the browser."""
    import subprocess
    if sys.platform == "darwin":
        for app in ("Google Chrome", "Microsoft Edge", "Brave Browser"):
            if os.path.isdir(f"/Applications/{app}.app") or os.path.isdir(os.path.expanduser(f"~/Applications/{app}.app")):
                try:
                    subprocess.run(["open", "-na", app, "--args", f"--app={url}", "--window-size=1300,900"],
                                   check=True, timeout=20)
                    return
                except Exception:
                    pass
    webbrowser.open(url)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--once", action="store_true", help="run one search pass and exit")
    ap.add_argument("--sites", nargs="+", choices=config.SITES, help="only search these sites")
    ap.add_argument("--no-browser", action="store_true", help="don't open the page automatically")
    ap.add_argument("--port", type=int, default=config.PORT)
    ap.add_argument("--background", action="store_true",
                    help="once started, carry on in the background (what the Mac app uses)")
    args = ap.parse_args(argv)
    if args.sites:
        config.SITES = args.sites

    running = None if args.once else running_copy(args.port)
    if running and is_current(running):
        url = f"http://localhost:{args.port}/"
        print(f"Vintage Finder is already running: opening {url}")
        if not args.no_browser:
            open_window(url)
        return

    print("Vintage Finder")
    print("  Sites: " + ", ".join(loops()))
    if not CHROME:
        print("  Note: the curl_cffi add-on isn't installed, so Vinted and Depop will probably block searches.")
    print("  eBay: " + ("official API (your keys)" if keys() else "public search page (add ebay_keys.txt to use the official API)"))
    store = Store(config.DB_PATH)
    import_saved(store)
    if running:
        print(f"  An older copy is running (from {running.get('home') or '?'}): replacing it")
        take_over(args.port, store)
    if args.once:
        print(f"{run_once(store)} new listings")
        return

    srv = None
    for port in range(args.port, args.port + 10):  # another program on the port: use the next free one
        try:
            srv = make_server(store, port)
            break
        except OSError:
            if already_running(port):
                print(f"Already running at http://localhost:{port}/")
                if not args.no_browser:
                    open_window(f"http://localhost:{port}/")
                return
    if not srv:
        raise SystemExit(f"Ports {args.port}-{args.port + 9} are all in use. Close some programs and start again.")
    if args.background and hasattr(os, "fork"):
        # Started fine: hand over to a detached copy so the app's launcher can finish
        sys.stdout.flush()
        if os.fork() > 0:
            os._exit(0)
        os.setsid()
        if os.fork() > 0:
            os._exit(0)
        # let go of the starter's window/pipes: from here on everything goes to log.txt
        log = os.open("log.txt", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        null = os.open(os.devnull, os.O_RDONLY)
        os.dup2(null, 0)
        os.dup2(log, 1)
        os.dup2(log, 2)
    threading.Thread(target=forever, args=(store,), daemon=True).start()
    url = f"http://localhost:{srv.server_address[1]}/"
    print(f"\nRunning at {url}  (leave this window open; close it or press Ctrl+C to stop)\n")
    if not args.no_browser:
        open_window(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    print("\nStopped.")


if __name__ == "__main__":
    main()
