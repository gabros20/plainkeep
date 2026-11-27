"""Local test server for the Safari web-host checks. python3 -B serve.py <site-dir> <sqlite-jswasm-dir> <log> [port]

Binds 127.0.0.1 only. Serves:
  /coi/...    the site with Cross-Origin-Opener-Policy: same-origin + Cross-Origin-Embedder-Policy: require-corp
              (cross-origin isolation, needed by SQLite's "opfs" VFS: SharedArrayBuffer + Atomics)
  /plain/...  the same files without those headers
  /*/jswasm/  the official sqlite-wasm jswasm/ directory (unmodified)
  POST /log   appends the JSON body (one line) to <log>
  GET /next   returns {"url": ...} once from <log>.next (lets the page steer its own window to the next phase)
"""
import http.server
import json
import os
import sys
import time

SITE, JSWASM, LOG = sys.argv[1], sys.argv[2], sys.argv[3]
PORT = int(sys.argv[4]) if len(sys.argv) > 4 else 8765
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript",
         ".wasm": "application/wasm", ".json": "application/json"}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_file(self, path, coi):
        try:
            with open(path, "rb") as f:
                data = f.read()
        except (FileNotFoundError, IsADirectoryError):
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", TYPES.get(os.path.splitext(path)[1], "application/octet-stream"))
        self.send_header("Cache-Control", "no-store")
        if coi:
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/next":                       # one-shot steering: <log>.next holds the next URL
            nxt = LOG + ".next"
            url = None
            if os.path.exists(nxt):
                with open(nxt) as f:
                    url = f.read().strip() or None
                with open(nxt, "w") as f:
                    f.write("")
            body = json.dumps({"url": url}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        parts = [p for p in path.split("/") if p]
        if not parts or parts[0] not in ("coi", "plain") or ".." in parts:
            self.send_error(404)
            return
        coi = parts[0] == "coi"
        rest = parts[1:] or ["index.html"]
        if rest[0] == "jswasm":
            self.send_file(os.path.join(JSWASM, *rest[1:]), coi)
        else:
            self.send_file(os.path.join(SITE, *rest), coi)

    def do_POST(self):
        if self.path != "/log":
            self.send_error(404)
            return
        n = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(n)
        try:
            obj = json.loads(body)
        except ValueError:
            obj = {"unparsed": body.decode("utf-8", "replace")[:2000]}
        obj["_server_time"] = time.strftime("%H:%M:%S")
        with open(LOG, "a") as f:
            f.write(json.dumps(obj) + "\n")
        self.send_response(204)
        self.end_headers()


http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
