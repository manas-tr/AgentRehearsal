"""Vercel HTTP function. Accept case data, never uploaded Python code."""

from http.server import BaseHTTPRequestHandler
import json
from urllib.parse import urlparse

from agent_rehearsal.web import MAX_BODY_BYTES, catalog, execute_request


class handler(BaseHTTPRequestHandler):
    def respond(self, status: int, payload: dict) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        self.respond(200, catalog())

    def do_POST(self):
        origin = self.headers.get("Origin")
        host = self.headers.get("Host")
        if origin and urlparse(origin).netloc != host:
            self.respond(403, {"error": "Requests must come from this site"})
            return
        if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
            self.respond(415, {"error": "Send application/json"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.respond(400, {"error": "Invalid content length"})
            return
        if not 0 < length <= MAX_BODY_BYTES:
            self.respond(413, {"error": "Request must be between 1 byte and 32 KB"})
            return
        try:
            self.respond(200, execute_request(self.rfile.read(length)))
        except ValueError as error:
            self.respond(400, {"error": str(error)})
        except Exception:
            self.respond(500, {"error": "The run could not finish. Try again or run this case locally."})

    def do_OPTIONS(self):
        self.respond(405, {"error": "Use GET or POST"})

    def log_message(self, format, *args):
        # Do not log case data or request bodies.
        pass
