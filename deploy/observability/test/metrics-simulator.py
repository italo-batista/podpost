"""Synthetic PodPost metrics exporter for the alert smoke test (test profile only).

Emits the production metric names and bounded labels from specs/003 contracts/metrics.md,
without the Prometheus client library so the container needs no package install. Every
5 seconds it advances counters for:

* threshold-crossing signals, one per alert scope: an API route returning 5xx, a failing
  PostgreSQL query operation, a failing speech-provider operation, and failing conversions;
* a below-threshold signal (object_storage/object_read): about 3 failures per 5 minutes
  out of ~180 attempts, under both the 10% rate and the 5-failure absolute thresholds.

All series are exposed at zero from start-up so Prometheus `increase()` sees every
increment. It never contacts a provider.
"""

from __future__ import annotations

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TICK_SECONDS = 5
_lock = threading.Lock()
_counters: dict[tuple[str, tuple[tuple[str, str], ...]], float] = {}


def _key(name: str, **labels: str) -> tuple[str, tuple[tuple[str, str], ...]]:
    return name, tuple(sorted(labels.items()))


def _add(name: str, value: float = 1.0, **labels: str) -> None:
    with _lock:
        key = _key(name, **labels)
        _counters[key] = _counters.get(key, 0.0) + value


API = dict(service="api", provider="none", operation="/api/v1/conversions", method="POST")
SIGNALS = {
    # name: (request labels, failure labels)
    "postgresql": (
        dict(service="api", integration="postgresql", provider="none", operation="query"),
        dict(error_type="connection", status_class="none"),
    ),
    "speech": (
        dict(
            service="worker",
            integration="speech_provider",
            provider="openai-compatible",
            operation="speech_synthesis",
        ),
        dict(error_type="server_error", status_class="5xx"),
    ),
    "storage_below": (
        dict(service="worker", integration="object_storage", provider="none", operation="object_read"),
        dict(error_type="timeout", status_class="none"),
    ),
}
CONVERSION_FAILURE = dict(
    service="api",
    provider="openai-compatible",
    operation="pdf_to_mp3",
    outcome="failure",
    error_type="provider_unavailable",
)


def _integration(signal: str, successes: int, failures: int) -> None:
    base, failure = SIGNALS[signal]
    failure_outcome = "timeout" if failure["error_type"] == "timeout" else (
        "server_error" if failure["status_class"] == "5xx" else "transport_error"
    )
    status = failure["status_class"]
    _add("podpost_integration_requests_total", successes, **base, outcome="success", status_class="none")
    _add("podpost_integration_requests_total", failures, **base, outcome=failure_outcome, status_class=status)
    _add("podpost_integration_failures_total", failures, **base, **failure)


def _initialize() -> None:
    for status in ("2xx", "5xx"):
        _add("podpost_http_requests_total", 0, **API, status_class=status)
    _add("podpost_http_failures_total", 0, **API, status_class="5xx")
    for signal in SIGNALS:
        _integration(signal, 0, 0)
    _add("podpost_conversions_total", 0, **CONVERSION_FAILURE)


def _tick(tick: int) -> None:
    _add("podpost_http_requests_total", 2, **API, status_class="2xx")
    _add("podpost_http_requests_total", 2, **API, status_class="5xx")
    _add("podpost_http_failures_total", 2, **API, status_class="5xx")
    _integration("postgresql", successes=2, failures=2)
    _integration("speech", successes=1, failures=1)
    _integration("storage_below", successes=3, failures=1 if tick % 20 == 0 else 0)
    if tick % 2 == 0:
        _add("podpost_conversions_total", 1, **CONVERSION_FAILURE)


def _render() -> bytes:
    lines: list[str] = []
    seen: set[str] = set()
    with _lock:
        items = sorted(_counters.items())
    for (name, labels), value in items:
        if name not in seen:
            seen.add(name)
            lines.append(f"# TYPE {name} counter")
        rendered = ",".join(f'{key}="{val}"' for key, val in labels)
        lines.append(f"{name}{{{rendered}}} {value}")
    return ("\n".join(lines) + "\n").encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - http.server API
        body = _render() if self.path == "/metrics" else b"not found\n"
        self.send_response(200 if self.path == "/metrics" else 404)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args) -> None:
        return


def _run_ticks() -> None:
    tick = 1
    while True:
        time.sleep(TICK_SECONDS)
        _tick(tick)
        tick += 1


if __name__ == "__main__":
    _initialize()
    threading.Thread(target=_run_ticks, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 9100), Handler).serve_forever()
