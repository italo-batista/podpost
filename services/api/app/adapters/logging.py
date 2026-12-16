"""JSON logging with redaction of secrets and conversion capability identifiers."""

from __future__ import annotations

import json
import logging
import re

_SECRET_PATTERN = re.compile(
    r"(?i)(authorization|api[_-]?key|password|secret|token)([=: ]+)(?:bearer\s+)?([^,\s;&]+)"
)
_CAPABILITY_PATTERN = re.compile(r"\b[a-f0-9]{32,128}\b", re.IGNORECASE)
_URL_CAPABILITY_PATTERN = re.compile(r"(/conversions/)[A-Za-z0-9_-]{32,128}")


class RedactingFilter(logging.Filter):
    """Rewrite each record so credentials and conversion IDs never reach log output."""

    def filter(self, record: logging.LogRecord) -> bool:
        rendered = record.getMessage()
        rendered = _SECRET_PATTERN.sub(r"\1\2[REDACTED]", rendered)
        rendered = _URL_CAPABILITY_PATTERN.sub(r"\1[CONVERSION_ID]", rendered)
        rendered = _CAPABILITY_PATTERN.sub("[CONVERSION_ID]", rendered)
        record.msg = rendered
        record.args = ()
        return True


def configure_logging() -> None:
    """Replace root handlers with a single redacting JSON stream handler."""
    root = logging.getLogger()
    handler = logging.StreamHandler()
    handler.addFilter(RedactingFilter())
    handler.setFormatter(JsonFormatter())
    root.handlers = [handler]
    root.setLevel(logging.INFO)


class JsonFormatter(logging.Formatter):
    """Format records as one JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            },
            ensure_ascii=False,
        )
