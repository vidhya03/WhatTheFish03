"""Tiny web server for the WhatTheFish demo. Standard library only."""

import io
import json
import os
import traceback
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import segno

from . import agent, graph, vision

JSON = "application/json; charset=utf-8"
DB = ThreadPoolExecutor(max_workers=1, thread_name_prefix="relatedb")


def _r(code, body, ctype=JSON):
    return code, body, ctype


STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def _read_static(name):
    with open(os.path.join(STATIC, name), "rb") as f:
        return f.read()


class Handler(BaseHTTPRequestHandler):
    server_version = "WhatTheFish/1.0"

    def log_message(self, fmt, *args):  # quieter console
        if os.environ.get("WTF_VERBOSE"):
            super().log_message(fmt, *args)

    # ------------------------------------------------------------ helpers
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, default=str).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        return json.loads(self.rfile.read(n) or b"{}")

    def _base_url(self):
        host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "localhost:8000"
        proto = self.headers.get("X-Forwarded-Proto") or "http"
        return f"{proto}://{host}"

    # ------------------------------------------------------------ routes
    def do_GET(self):
        url = urlparse(self.path)
        self._reply(self._get, url.path, parse_qs(url.query), self._base_url())

    def do_POST(self):
        try:
            b = self._body()
        except Exception as e:
            return self._send(400, {"error": f"Bad request body: {e}"})
        self._reply(self._post, urlparse(self.path).path, b)

    def _reply(self, route, *args):
        # Sockets are served on many threads; all graph work runs on one thread,
        # because a RelateDB connection belongs to the thread that opened it.
        try:
            code, body, ctype = DB.submit(route, *args).result()
        except Exception as e:
            traceback.print_exc()
            code, body, ctype = 500, {"error": str(e)}, JSON
        self._send(code, body, ctype)

    @staticmethod
    def _get(path, qs, base_url):
        try:
            if path in ("/", "/index.html"):
                return _r(200, _read_static("index.html"), "text/html; charset=utf-8")
            if path.startswith("/trace/"):
                return _r(200, _read_static("trace.html"), "text/html; charset=utf-8")
            if path == "/brand.css":
                return _r(200, _read_static("brand.css"), "text/css; charset=utf-8")
            if path == "/graph.js":
                return _r(200, _read_static("graph.js"), "text/javascript; charset=utf-8")
            if path == "/api/state":
                return _r(200, {
                    "boats": agent.boats(),
                    "species": agent.species_list(),
                    "customers": graph.q1("MATCH (c:Customer) RETURN count(c) AS n")["n"],
                    "latest_catch": agent.latest_catch(),
                    "ai_scan": vision.ai_available(),
                })
            if path == "/api/graph":
                cid = (qs.get("catch") or [None])[0]
                return _r(200, agent.graph_view(cid))
            if path.startswith("/api/trace/"):
                t = agent.trace(path.rsplit("/", 1)[1])
                return _r(200 if t else 404, t or {"error": "Pack not found"})
            if path.startswith("/api/recall/"):
                return _r(200, agent.recall(path.rsplit("/", 1)[1]))
            if path.startswith("/api/catch/"):
                cid = path.rsplit("/", 1)[1]
                packs = graph.q("MATCH (p:Pack)-[:CUT_FROM]->(c:Catch {id: $id}), (p)-[:FOR]->(cu:Customer) "
                                "RETURN p.id AS pack_id, cu.name AS customer, p.qty_kg AS qty_kg ORDER BY p.id", {"id": cid})
                return _r(200, {"catch_id": cid, "packs": packs})
            if path.startswith("/qr/") and path.endswith(".svg"):
                pack_id = path[len("/qr/"):-len(".svg")]
                buf = io.BytesIO()
                segno.make(f"{base_url}/trace/{pack_id}", error="m").save(
                    buf, kind="svg", scale=6, dark="#0B2530", light="#FFFFFF", border=2)
                svg = buf.getvalue()
                return _r(200, svg, "image/svg+xml")
            return _r(404, {"error": "Not found"})
        except Exception as e:  # keep the demo alive and say what broke
            traceback.print_exc()
            return _r(500, {"error": str(e)})

    @staticmethod
    def _post(path, b):
        try:
            if path == "/api/reset":
                graph.reset()
                return _r(200, {"ok": True})
            if path == "/api/trip":
                return _r(200, agent.trip(b.get("boat_id", "B1"), b.get("scenario", "ok"), b.get("gps", "phone")))
            if path == "/api/land":
                return _r(200, agent.land(b.get("boat_id", "B1"), b.get("species", "grouper"), b.get("raw_kg", 10),
                                          b.get("trip_id")))
            if path == "/api/scan":
                return _r(200, agent.scan(b["catch_id"], b.get("image_b64"), b.get("media_type", "image/jpeg")))
            if path == "/api/match":
                return _r(200, agent.match(b["catch_id"]))
            if path == "/api/yield":
                return _r(200, agent.compute_yield(b["catch_id"]))
            if path == "/api/allocate":
                return _r(200, agent.allocate(b["catch_id"]))
            if path == "/api/pack":
                return _r(200, agent.pack(b["catch_id"]))
            return _r(404, {"error": "Not found"})
        except Exception as e:
            traceback.print_exc()
            return _r(500, {"error": str(e)})


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    def _open():
        graph.connect()
        if not graph.is_seeded():
            graph.reset()

    DB.submit(_open).result()
    print(f"WhatTheFish running on http://localhost:{port}  (graph: {graph._db_path})")
    print("Photo scan:", "vision model on" if vision.ai_available() else "demo mode (set ANTHROPIC_API_KEY and WTF_VISION_MODEL for real photos)")
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.serve_forever()
