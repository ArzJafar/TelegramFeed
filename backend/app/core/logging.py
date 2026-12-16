"""Structured logging configuration."""

import logging
import sys


def setup_logging(level: str = "INFO") -> None:
    """Configure structured JSON-ish logging to stdout."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)
    # Reduce noise from noisy libraries
    for name in ("uvicorn.access", "sqlalchemy.engine", "telethon"):
        logging.getLogger(name).setLevel(logging.WARNING)
