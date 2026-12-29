"""Serve the local PDF checker on IPv4 loopback only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
import webbrowser

from check_searchability import MAX_BYTES, report

IP = "127.0.0.1"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
FILES = Path(__file__).resolve().parent / "search_ui"
SCAN = threading.BoundedSemaphore(value=1)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, mime, data):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def json(self, code, obj):
        self.send(code, "application/json; charset=utf-8", json.dumps(obj).encode())

    def valid_host(self):
        return self.headers.get("Host") == f"{IP}:{self.server.server_port}"

    def do_GET(self):
        if not self.valid_host():
            self.json(403, {"error": "Open the checker at its local 127.0.0.1 address."})
        elif self.path in STATIC:
            filename, mime = STATIC[self.path]
            self.send(200, mime, (FILES / filename).read_bytes())
        else:
            self.json(404, {"error": "Not found."})

    def do_POST(self):
        if not self.valid_host() or self.headers.get("Origin") != self.server.url:
            self.json(403, {"error": "Only the checker on this local address can submit files."})
            return
        if self.path != "/check":
            self.json(404, {"error": "Not found."})
            return
        count = self.headers.get("Content-Length", "")
        if not count.isascii() or not count.isdecimal() or len(count) > 9:
            self.json(400, {"error": "Missing or invalid file length."})
            return
        if not 1 <= int(count) <= MAX_BYTES:
            self.json(413, {"error": "Select a PDF up to 25 MiB."})
            return
        if self.headers.get_content_type() != "application/pdf":
            self.json(415, {"error": "Select a PDF file."})
            return
        if not SCAN.acquire(blocking=False):
            self.json(429, {"error": "One document is already being checked. Please wait."})
            return
        try:
            self.connection.settimeout(10)
            data = self.rfile.read(int(count))
            if len(data) != int(count):
                self.json(400, {"error": "PDF data ended early."})
                return
            result = report(data)
        except ValueError as err:
            self.json(422, {"error": str(err)})
        except (OSError, RuntimeError):
            self.json(422, {"error": "Could not read the PDF. Try opening it in your regular PDF viewer."})
        else:
            self.json(200, result)
        finally:
            SCAN.release()


def serve():
    server = ThreadingHTTPServer((IP, 0), Handler)
    server.url = f"http://{IP}:{server.server_port}"
    return server


if __name__ == "__main__":
    with serve() as server:
        print(f"Searchability checker: {server.url}", flush=True)
        if "--no-open" not in sys.argv:
            webbrowser.open(server.url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
