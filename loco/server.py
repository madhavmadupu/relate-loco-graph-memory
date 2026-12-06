"""Local HTTP server: JSON API backed by Relate queries plus the static UI. Standard library only."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import queries as q
from . import store
from .seed_data import PRESETS, SAMPLES
from .store import LocoError, NotFound

STATIC = Path(__file__).parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
ADD_FIELDS = ("id", "summary", "status", "confidence", "source", "due")


def make_handler(path, as_of):
    lock = threading.Lock()  # Relate takes an exclusive file lock, so requests open the store one at a time

    def op(fn, write=False):
        with lock, store.open_store(path, read_only=not write) as conn:
            return fn(conn)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def guard(self, fn):
            try:
                self.send(200, fn())
            except NotFound as e:
                self.send(404, {"error": str(e)})
            except LocoError as e:
                self.send(400, {"error": str(e)})
            except (ValueError, KeyError, TypeError) as e:
                self.send(400, {"error": f"Invalid request: {e}"})

        def do_GET(self):
            u = urlparse(self.path)
            a = {k: v[0] for k, v in parse_qs(u.query).items()}
            depth = lambda d: int(a.get("depth", d))
            routes = {
                "/api/stats": lambda: op(lambda c: q.stats(c, as_of)),
                "/api/health": lambda: op(lambda c: q.health(c, as_of)),
                "/api/search": lambda: op(lambda c: q.find(c, a.get("q"))),
                "/api/recall": lambda: op(lambda c: q.recall(c, a.get("q"), depth(2), 6, as_of)),
                "/api/impact": lambda: op(lambda c: q.impact(c, a.get("q"), depth(4), as_of)),
                "/api/compare": lambda: op(lambda c: q.compare(c, a.get("q"), as_of=as_of)),
                "/api/samples": lambda: [{"question": s[0], "mode": s[1], "query": s[2]} for s in SAMPLES],
                "/api/presets": lambda: [dict(zip(("label", "mode", "query", "trace", "blurb"), p)) for p in PRESETS],
                "/api/schema": lambda: {"kinds": store.KINDS, "relationships": {k: v for k, v in store.RULES.items()}},
            }
            if u.path in routes:
                return self.guard(routes[u.path])
            name = "index.html" if u.path == "/" else u.path.lstrip("/")
            f = STATIC / name
            if name in {p.name for p in STATIC.iterdir()} and f.is_file():
                return self.send(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"))
            self.send(404, {"error": "Not found"})

        def do_POST(self):
            u = urlparse(self.path)
            # JSON content type forces a CORS preflight, so other websites cannot write to a local store.
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.send(415, {"error": "Content-Type must be application/json"})

            def body():
                n = int(self.headers.get("Content-Length", 0))
                if n > 100_000:
                    raise LocoError("Request too large.")
                d = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(d, dict):
                    raise LocoError("Body must be a JSON object.")
                return d

            def add():
                d = body()
                return {"id": op(lambda c: store.add_memory(
                    c, d.get("kind"), d.get("name"), by=d.get("by"), about=d.get("about") or [],
                    links=d.get("links") or [], **{k: d[k] for k in ADD_FIELDS if d.get(k) is not None}), write=True)}

            def link():
                d = body()

                def go(c):
                    with store.transaction(c):
                        store.add_link(c, d.get("src"), d.get("rel"), d.get("dst"), note=d.get("note"))
                    return {"linked": [d["src"], d["rel"].upper(), d["dst"]]}
                return op(go, write=True)
            if u.path == "/api/add":
                return self.guard(add)
            if u.path == "/api/link":
                return self.guard(link)
            self.send(404, {"error": "Not found"})

    return Handler


def serve(path, host="127.0.0.1", port=8765, as_of=None):
    try:
        httpd = ThreadingHTTPServer((host, port), make_handler(path, as_of))
    except OSError as e:
        raise LocoError(f"Cannot listen on {host}:{port}: {e}") from e
    print(f"LOCO Graph Memory on http://{host}:{port}  (store: {path}, Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
