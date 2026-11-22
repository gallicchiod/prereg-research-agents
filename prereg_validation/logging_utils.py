"""Structured logging helpers (key=value records on the standard ``logging`` machinery)."""
from __future__ import annotations

import logging
from typing import Any

ROOT = "prereg_validation"


def get_logger(name: str) -> logging.Logger:
    """Return a child logger of the package logger."""
    return logging.getLogger(f"{ROOT}.{name}")


def kv(**fields: Any) -> str:
    """Format fields as a sorted ``key=value`` string for structured log messages."""
    return " ".join(f"{k}={fields[k]!r}" for k in sorted(fields))


def configure(level: int = logging.INFO) -> None:
    """Configure console logging for command-line use (libraries should not call this)."""
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
