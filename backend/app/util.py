"""Small read-only helpers shared by the source readers."""
from __future__ import annotations

import csv
import json
import math
import sqlite3
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")


def read_json(path: Path) -> Any | None:
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def read_csv(path: Path) -> list[dict[str, str]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def sqlite_ro(path: Path) -> sqlite3.Connection:
    """Open a database strictly read-only so the dashboard can never write to an app's ledger."""
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)
    conn.row_factory = sqlite3.Row
    return conn


def _public_path(path: Path) -> str:
    """Path without the home directory, so the API does not reveal the server's user name."""
    try:
        return str(path.relative_to(Path.home()))
    except ValueError:
        return path.name


def scrub_home(obj: Any, home: str | None = None) -> Any:
    """Recursively drop the home-directory prefix from strings (source files embed absolute paths)."""
    home = home or str(Path.home())
    if isinstance(obj, str):
        return obj.replace(home + "/", "").replace(home, "~") if home in obj else obj
    if isinstance(obj, dict):
        return {k: scrub_home(v, home) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub_home(v, home) for v in obj]
    return obj


def file_info(path: Path) -> dict[str, Any]:
    try:
        st = path.stat()
    except OSError:
        return {"path": _public_path(path), "exists": False, "modified_at": None, "age_hours": None}
    mtime = datetime.fromtimestamp(st.st_mtime, tz=UTC)
    return {
        "path": _public_path(path),
        "exists": True,
        "modified_at": mtime.astimezone(KST).isoformat(timespec="seconds"),
        "age_hours": round((datetime.now(UTC) - mtime).total_seconds() / 3600, 2),
    }


def to_float(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else f


def ymd(s: str | None) -> str | None:
    """20261221 -> 2026-12-21; passes ISO dates through."""
    if not s:
        return None
    s = str(s)
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return s[:10]


def now_kst() -> datetime:
    return datetime.now(KST)


def ttl_cache(seconds: int) -> Callable:
    """Per-function cache: the source files change at most every few minutes."""

    def deco(fn: Callable) -> Callable:
        lock = threading.Lock()
        state: dict[str, Any] = {}

        @wraps(fn)
        def wrapper() -> Any:
            with lock:
                if "v" in state and time.monotonic() - state["t"] < seconds:
                    return state["v"]
                value = fn()
                state.update(v=value, t=time.monotonic())
                return value

        wrapper.cache_clear = state.clear  # type: ignore[attr-defined]
        return wrapper

    return deco
