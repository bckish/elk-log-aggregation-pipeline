"""Memory-only synthetic alert receiver; no external destinations."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

alerts = []
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        if self.path != "/alerts" or not 0 < size <= 65536:
            self.send_error(400)
            return
        data = json.loads(self.rfile.read(size))
        with lock:
            alerts.append(data)
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.path != "/alerts":
            self.send_error(404)
            return
        with lock:
            body = json.dumps(alerts).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
