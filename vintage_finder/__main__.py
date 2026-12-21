"""Vintage Finder: one search box for Depop, eBay, Poshmark, Mercari and every Vinted country, on a local web page.
Nothing runs in the background: it only goes to the sites when you press Search.

  python -m vintage_finder                       # open http://localhost:8765
  python -m vintage_finder --search "nirvana"    # one search from the command line
  python -m vintage_finder --test                # try every site once and say what each one sent back
"""

import argparse
import json
import os
import re
import sys
import time
import webbrowser

from . import VERSION, config
from . import search_now
from .net import CHROME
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
    """What Vintage Finder already answers on this port: {"version", "home", "code"}, or None."""
    try:
        j = _ask(port, "/api/hello")
        if j.get("app") == "vintage_finder":
            return {"version": j.get("version"), "home": j.get("home"), "code": j.get("code")}
    except Exception:
        pass
    try:  # copies from before Dec 22 2026 (always searching in the background)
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


def take_over(port, log=print):
    """An older or orphaned copy is running: stop it so this one can take its place."""
    try:
        _ask(port, "/api/quit", "POST")
    except Exception:
        pass
    for _ in range(50):
        if not already_running(port):
            return True
        time.sleep(0.2)
    return False


def report(snap, out=print):
    for site, st in snap["sites"].items():
        line = f"  {st['label']:22} {st['found']:5} found  {st['new']:4} new"
        if st.get("error"):
            line += f"   problem: {st['error']}"
        if st.get("debug"):
            line += f"   (saved: {st['debug']})"
        out(line)
    out(f"  {snap['total']} different listings, {snap['new']} newly posted, in {snap['seconds']}s")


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
    ap.add_argument("--search", metavar="WORDS", help="run one search from the command line and exit")
    ap.add_argument("--depth", choices=list(config.PAGES), default="quick")
    ap.add_argument("--test", action="store_true", help="try every site once, show what happened, and exit")
    ap.add_argument("--chrome-check", action="store_true", help="open Chrome the way the app does and load Vinted")
    ap.add_argument("--sites", nargs="+", help="only these sites (depop ebay poshmark mercari vinted vinted-de ...)")
    ap.add_argument("--no-browser", action="store_true", help="don't open the page automatically")
    ap.add_argument("--port", type=int, default=config.PORT)
    ap.add_argument("--background", action="store_true",
                    help="once started, carry on in the background (what the Mac app uses)")
    args = ap.parse_args(argv)

    if args.chrome_check:
        from . import browser
        if not browser.available():
            print("The Chrome helper (playwright) isn't installed: run the installer again.")
            return
        urls = os.environ.get("VF_CHECK_URLS", "https://www.vinted.com/ https://www.depop.com/search/?q=nirvana").split()
        for url in urls:
            t = time.time()
            try:
                r = browser.BrowserSession().get(url)
                title = re.search(r"<title>([^<]*)", r.text or "")
                print(f"  {url}  ->  {r.status_code}  '{title.group(1).strip() if title else ''}'  ({time.time() - t:.1f}s)")
            except Exception as e:
                print(f"  {url}  ->  FAILED after {time.time() - t:.1f}s: {e}")
        browser.CHROME.close()
        return

    if args.test or args.search:
        store = Store(config.DB_PATH)
        q = args.search or "nirvana shirt"
        print(f"{'Testing every site with' if args.test else 'Searching'} '{q}' ...")
        if not CHROME:
            print("  Note: the curl_cffi add-on isn't installed, so Vinted, Depop and Mercari will probably block it.")
        print("  eBay: " + ("official API (your keys)" if keys() else "public search page (free keys in ebay_keys.txt work better)"))
        job = search_now.start(q, store, args.sites, args.depth, test=args.test)
        while not job.done:
            time.sleep(0.2)
        report(job.snapshot())
        return

    running = running_copy(args.port)
    if running and is_current(running):
        url = f"http://localhost:{args.port}/"
        print(f"Vintage Finder is already running: opening {url}")
        if not args.no_browser:
            open_window(url)
        return

    print("Vintage Finder (searches only when you press Search)")
    print("  Sites: " + ", ".join(search_now.sites_for()))
    if not CHROME:
        print("  Note: the curl_cffi add-on isn't installed, so Vinted, Depop and Mercari will probably block searches.")
    print("  eBay: " + ("official API (your keys)" if keys() else "public search page (add ebay_keys.txt to use the official API)"))
    store = Store(config.DB_PATH)
    if running:
        print(f"  An older copy is running (from {running.get('home') or '?'}): replacing it")
        take_over(args.port)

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
        log = os.open("log.txt", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        null = os.open(os.devnull, os.O_RDONLY)
        os.dup2(null, 0)
        os.dup2(log, 1)
        os.dup2(log, 2)
    url = f"http://localhost:{srv.server_address[1]}/"
    print(f"\nOpen at {url}  (it only searches when you press Search; Quit on the page stops it)\n")
    if not args.no_browser:
        open_window(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    print("\nStopped.")


if __name__ == "__main__":
    main()
