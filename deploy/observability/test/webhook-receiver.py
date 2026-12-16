"""Local stand-in for ntfy.sh used by the alert smoke test (test profile only).

Accepts Grafana webhook POSTs on any path, checks the Authorization header against
EXPECTED_AUTHORIZATION (the same environment-supplied token Grafana sends to ntfy), and
records each notification. ``GET /notifications`` returns the recorded list as JSON:
``[{"path", "authorized", "status", "alerts": [{"status", "labels"}]}]``. Only alert
status and labels are kept.
"""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EXPECTED_AUTHORIZATION = os.environ.get("EXPECTED_AUTHORIZATION", "")
_lock = threading.Lock()
_notifications: list[dict] = []


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 - http.server API
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            payload = {}
        authorized = bool(EXPECTED_AUTHORIZATION) and (
            self.headers.get("Authorization") == EXPECTED_AUTHORIZATION
        )
        record = {
            "path": self.path.split("?", 1)[0],
            "authorized": authorized,
            "status": payload.get("status"),
            "alerts": [
                {"status": alert.get("status"), "labels": alert.get("labels", {})}
                for alert in payload.get("alerts", [])
            ],
        }
        with _lock:
            _notifications.append(record)
        self._reply(200 if authorized else 401, b'{"ok":true}')

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        if self.path != "/notifications":
            self._reply(404, b"{}")
            return
        with _lock:
            body = json.dumps(_notifications).encode()
        self._reply(200, body)

    def _reply(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args) -> None:
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
