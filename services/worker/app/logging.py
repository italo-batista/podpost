from __future__ import annotations

import json
import logging
import re

_SECRET_PATTERN = re.compile(
    r"(?i)(authorization|api[_-]?key|password|secret|token)([=: ]+)(?:bearer\s+)?([^,\s;&]+)"
)
_CAPABILITY_PATTERN = re.compile(r"(/conversions/)[A-Za-z0-9_-]{32,128}")


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        rendered = _SECRET_PATTERN.sub(r"\1\2[REDACTED]", record.getMessage())
        record.msg = _CAPABILITY_PATTERN.sub(r"\1[CONVERSION_ID]", rendered)
        record.args = ()
        return True


class JsonFormatter(logging.Formatter):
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


def configure_logging() -> None:
    root = logging.getLogger()
    handler = logging.StreamHandler()
    handler.addFilter(RedactingFilter())
    handler.setFormatter(JsonFormatter())
    root.handlers = [handler]
    root.setLevel(logging.INFO)
