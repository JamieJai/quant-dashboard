"""Health of the quant apps' systemd units (user and system scope), read via `systemctl show`."""
from __future__ import annotations

import subprocess
from typing import Any

from ..config import settings

PROPS = [
    "Id",
    "Description",
    "ActiveState",
    "SubState",
    "Result",
    "ExecMainStatus",
    "ExecMainExitTimestamp",
    "UnitFileState",
    "NextElapseUSecRealtime",
    "LastTriggerUSec",
]

# Units whose non-zero exit is a known "degraded but still collecting" signal rather than an outage.
KNOWN_DEGRADED = {
    "phoenix-toss-prospective-market-data.service": "수집은 계속됨. 장 시작 전 PIT 유니버스 파일이 아직 없거나 bar conflict가 누적돼 exit 2(DEGRADED)를 냄",
    "phoenix-toss-prospective-market-data-watchdog.service": "수집기 DEGRADED 상태를 그대로 보고(bar conflict 684건이 sticky)",
}


def _run(args: list[str]) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _list_units(scope: list[str], pattern: str) -> list[str]:
    out = _run(["systemctl", *scope, "list-unit-files", "--no-legend", "--plain", pattern])
    return [line.split()[0] for line in out.splitlines() if line.strip()]


def _show(scope: list[str], units: list[str]) -> list[dict[str, str]]:
    if not units:
        return []
    out = _run(["systemctl", *scope, "show", *units, "-p", ",".join(PROPS)])
    blocks, cur = [], {}
    for line in out.splitlines():
        if not line.strip():
            if cur:
                blocks.append(cur)
                cur = {}
            continue
        k, _, v = line.partition("=")
        cur[k] = v
    if cur:
        blocks.append(cur)
    return blocks


def _blank(v: str | None) -> str | None:
    return None if not v or v in ("n/a", "0") else v


def units() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for scope, label in (([ "--user"], "user"), ([], "system")):
        names: list[str] = []
        for prefix in settings.unit_prefixes:
            names += _list_units(scope, f"{prefix}*")
        shown = {b.get("Id"): b for b in _show(scope, sorted(set(names)))}
        services = [n for n in names if n.endswith(".service")]
        for svc in sorted(set(services)):
            b = shown.get(svc, {})
            timer = shown.get(svc.removesuffix(".service") + ".timer", {})
            has_timer = bool(timer)
            timer_enabled = timer.get("UnitFileState") == "enabled"
            is_daemon = b.get("ActiveState") == "active" and b.get("SubState") == "running"
            if not has_timer and not is_daemon and b.get("Result") in (None, "", "success"):
                # manual/one-shot or retired unit with nothing scheduled: hide from health
                continue
            result = b.get("Result", "")
            failed = (
                b.get("ActiveState") == "failed"
                or b.get("SubState") == "auto-restart"  # waiting to retry after a failure
                or result not in ("", "success")
            )
            if is_daemon:
                health = "ok"
            elif has_timer and not timer_enabled:
                health = "disabled"
            elif failed:
                health = "degraded" if svc in KNOWN_DEGRADED else "failed"
            else:
                health = "ok"
            rows.append(
                {
                    "unit": svc,
                    "scope": label,
                    "app": next(
                        (a for a in ("phoenix", "python-stock", "quant-dashboard") if svc.startswith(a)), "python-stock"
                    ),
                    "description": b.get("Description", ""),
                    "health": health,
                    "kind": "daemon" if is_daemon else ("timer" if has_timer else "service"),
                    "result": result,
                    "exit_status": b.get("ExecMainStatus"),
                    "last_exit": _blank(b.get("ExecMainExitTimestamp")),
                    "last_trigger": _blank(timer.get("LastTriggerUSec")),
                    "next_run": _blank(timer.get("NextElapseUSecRealtime")),
                    "note": KNOWN_DEGRADED.get(svc) if health == "degraded" else None,
                }
            )
    order = {"failed": 0, "degraded": 1, "disabled": 3, "ok": 2}
    rows.sort(key=lambda r: (order[r["health"]], r["app"], r["unit"]))
    return rows


def active_cron_lines(needle: str) -> list[str]:
    """Uncommented crontab lines of the current user that mention `needle`."""
    out = _run(["crontab", "-l"])
    return [ln for ln in out.splitlines() if needle in ln and not ln.lstrip().startswith("#")]


def unit_enabled(unit: str) -> bool:
    return _run(["systemctl", "--user", "is-enabled", unit]).strip() == "enabled"
