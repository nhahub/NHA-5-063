"""Lightweight structured (JSON-line) logging. No monitoring stack.
Privacy rule: never log seller text, image refs/paths, payloads or credentials. Only ids, codes, modes, durations."""
from __future__ import annotations

import json
import logging
import os

logger = logging.getLogger("smartlisting")
FORBIDDEN_KEYS = frozenset({"seller_title", "seller_description", "title", "description", "image_path_or_upload_ref",
                            "image", "path", "payload", "body", "password", "token", "secret", "api_key"})


def configure_logging(level: int = logging.INFO) -> None:
    if os.environ.get("SMARTLISTING_LOG", "").lower() == "off":   # e.g. scripts that print their own output
        return
    if not logger.handlers:
        h = logging.StreamHandler()
        h.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(h)
    logger.setLevel(level)


def log_event(event: str, level: int = logging.INFO, **fields) -> None:
    safe = {k: v for k, v in fields.items() if k not in FORBIDDEN_KEYS}
    logger.log(level, json.dumps({"event": event, **safe}, default=str, sort_keys=True))
