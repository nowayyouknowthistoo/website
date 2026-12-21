"""Local web page: http://localhost:<PORT>/

  GET  /api/hello                    which copy of the app this is
  POST /api/search {"q", "depth", "sites"}   start a search on every site -> {"id"}
  GET  /api/job?id=..&from=n         a running search: rows found since row n, each site's progress, done
  GET  /api/results?q=..             everything that search has ever found (all time)
  GET  /api/searches                 your past searches
  GET  /api/everything               every listing saved
  POST /api/forget {"q"}             remove a past search
  POST /api/test                     try one small search on every site, saving what each sent (data/debug)
  POST /api/quit                     stop the app
"""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import VERSION, config, search_now
from .sources import FLAG, LABELS

PAGE = (Path(__file__).parent / "page.html").read_text()


def make_server(store, port):
    """Binds the page's server (raises OSError if the port is taken)."""
    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, ctype="application/json", code=200):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._safe(self._get)

        def do_POST(self):
            self._safe(self._post)

        def _safe(self, fn):
            try:
                fn()
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:  # never let one bad request take the page down
                try:
                    self.send_error(500, str(e)[:200])
                except Exception:
                    pass

        def _get(self):
            u = urlparse(self.path)
            qs = {k: v[0] for k, v in parse_qs(u.query).items()}
            if u.path in ("/", "/index.html"):
                self.reply(PAGE.encode(), "text/html; charset=utf-8")
            elif u.path == "/api/hello":
                self.reply({"app": "vintage_finder", "version": VERSION, "home": os.getcwd(),
                            "code": str(Path(__file__).resolve().parent), "sites": search_now.sites_for(),
                            "labels": LABELS, "flags": FLAG, "counts": store.counts(),
                            "suggest": list(dict.fromkeys(getattr(config, "IDEAS", []) or list(config.SEARCHES)))})
            elif u.path == "/api/job":
                job = search_now.JOBS.get(qs.get("id", ""))
                if not job:
                    self.reply({"error": "no such search"}, code=404)
                    return
                try:
                    start = max(0, int(qs.get("from") or 0))
                except ValueError:
                    start = 0
                self.reply(job.snapshot(start))
            elif u.path == "/api/results":
                self.reply(store.results(qs.get("q", "")))
            elif u.path == "/api/searches":
                self.reply({"searches": store.searches()})
            elif u.path == "/api/everything":
                self.reply({"listings": store.everything()})
            else:
                self.send_error(404)

        def _post(self):
            path = urlparse(self.path).path
            if path not in ("/api/search", "/api/forget", "/api/test", "/api/quit"):
                self.send_error(404)
                return
            try:
                req = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 20000)) or b"{}")
                if not isinstance(req, dict):
                    raise ValueError
            except ValueError:
                self.send_error(400)
                return
            if path == "/api/quit":
                self.reply({"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            elif path == "/api/test":
                job = search_now.start(str(req.get("q") or "nirvana shirt"), store, test=True)
                self.reply({"id": job.id})
            elif path == "/api/forget":
                store.forget(str(req.get("q") or ""))
                self.reply({"ok": True})
            else:
                q = " ".join(str(req.get("q") or "").split())
                if not q:
                    self.send_error(400)
                    return
                sites = req.get("sites") if isinstance(req.get("sites"), list) else None
                job = search_now.start(q, store, [str(s) for s in sites] if sites else None,
                                       str(req.get("depth") or "quick"))
                self.reply({"id": job.id})

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.daemon_threads = True
    return srv
