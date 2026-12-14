"""Local web page: http://localhost:<PORT>/ shows the listings.

  GET  /api/listings[?after=<unix time>][&old=1]   newly posted listings (only newer ones with after;
                                                   old=1: everything kept, including what was already up),
                                                   status, watches, and which copy of the app this is
  POST /api/watch    {"add": "..."} or {"remove": "..."}   change the Watch list
  POST /api/search   {"q": "..."}   search every site right now, return everything found
  POST /api/quit     stop the app
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import os

from . import VERSION, config, search_now
from .poller import load_watches, save_watches

PAGE = (Path(__file__).parent / "page.html").read_text()


def make_server(store, port):
    """Binds the page's server (raises OSError if the port is taken)."""
    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, ctype="application/json"):
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            try:
                self._get()
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:  # never let one bad request take the page down
                self.send_error(500, str(e)[:200])

        def _get(self):
            u = urlparse(self.path)
            if u.path == "/api/listings":
                qs = parse_qs(u.query)
                try:
                    after = float((qs.get("after") or ["0"])[0] or 0)
                except ValueError:
                    after = 0.0
                old = (qs.get("old") or ["0"])[0] == "1"
                rows = (store.listings(since_days=config.EVERYTHING_DAYS, limit=config.EVERYTHING_LIMIT, after=after,
                                       include_old=True) if old else store.listings(after=after))
                self.reply(json.dumps({"listings": rows, "status": store.status(), "counts": store.counts(),
                                       "watches": load_watches(), "now": time.time(),
                                       "version": VERSION, "home": os.getcwd(),
                                       "code": str(Path(__file__).resolve().parent)}).encode())
            elif u.path in ("/", "/index.html"):
                self.reply(PAGE.encode(), "text/html; charset=utf-8")
            else:
                self.send_error(404)

        def do_POST(self):
            try:
                self._post()
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:
                self.send_error(500, str(e)[:200])

        def _post(self):
            path = urlparse(self.path).path
            if path not in ("/api/watch", "/api/search", "/api/quit"):
                self.send_error(404)
                return
            try:
                req = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 10000)) or b"{}")
                if not isinstance(req, dict):
                    raise ValueError
            except ValueError:
                self.send_error(400)
                return
            if path == "/api/quit":
                self.reply(b'{"ok": true}')
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            if path == "/api/search":
                q = " ".join(str(req.get("q") or "").split())
                if not q:
                    self.send_error(400)
                    return
                self.reply(json.dumps(search_now.search(q, store)).encode())
                return
            watches = load_watches()
            add, remove = str(req.get("add") or "").strip()[:80], str(req.get("remove") or "").strip()
            if add and add.lower() not in (w.lower() for w in watches):
                watches.insert(0, add)
            if remove:
                watches = [w for w in watches if w.lower() != remove.lower()]
            save_watches(watches)
            self.reply(json.dumps({"watches": watches}).encode())

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.daemon_threads = True
    return srv


def serve(store, port):
    make_server(store, port).serve_forever()
