"""Stands in for Twilio inside a disposable stack, and remembers every text it was asked to send.

A body containing "refuse", "break" or "hang" gets that outcome. Nothing leaves this container.
"""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

SENT: list[dict[str, str]] = []


class Double(BaseHTTPRequestHandler):
    def answer(self, status: int, body: object) -> None:
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        self.answer(200, SENT)

    def do_POST(self) -> None:
        raw = self.rfile.read(int(self.headers["content-length"])).decode()
        form = {k: v[0] for k, v in parse_qs(raw).items()}
        SENT.append(form)
        if "hang" in form["Body"]:
            time.sleep(8)
        if "refuse" in form["Body"]:
            self.answer(400, {"code": 21610})
        elif "break" in form["Body"]:
            self.answer(503, {})
        else:
            self.answer(201, {"sid": f"SM{len(SENT):032x}", "status": "queued"})

    def log_message(self, format: str, *args: object) -> None:
        pass


ThreadingHTTPServer(("0.0.0.0", 8000), Double).serve_forever()
