"""Runtime configuration: environment variable first, then ``.streamlit/secrets.toml``."""
from __future__ import annotations

import os
from dataclasses import dataclass

import streamlit as st

DEFAULT_API_URL = "http://127.0.0.1:8000"


@dataclass(frozen=True)
class Settings:
    api_url: str = DEFAULT_API_URL
    connect_timeout: float = 3.0
    request_timeout: float = 90.0
    health_ttl_seconds: int = 15
    queue_page_size: int = 10


def _secret(name: str) -> str | None:
    try:
        value = st.secrets.get(name)
    except Exception:  # no secrets file, or unreadable
        return None
    return str(value) if value else None


def load_settings() -> Settings:
    url = os.environ.get("SMARTLISTING_API_URL") or _secret("api_url") or DEFAULT_API_URL
    timeout = os.environ.get("SMARTLISTING_API_TIMEOUT")
    return Settings(
        api_url=url.rstrip("/"),
        request_timeout=float(timeout) if timeout else Settings.request_timeout,
    )
