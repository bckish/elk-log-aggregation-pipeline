"""Synthetic HTTP workload emitting only fixed JSON log messages."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status = 200
        elif self.path == "/ok":
            status = 200
            print(json.dumps({"level":"info","message":"synthetic checkout accepted"}),flush=True)
        elif self.path == "/error":
            status = 503
            print(json.dumps({"level":"error","message":"synthetic checkout unavailable"}),flush=True)
        else:
            status = 404
        self.send_response(status)
        self.end_headers()
        self.wfile.write(b"synthetic")

    def log_message(self, *args):
        pass


HTTPServer(("0.0.0.0",8080),Handler).serve_forever()
