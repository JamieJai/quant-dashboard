"""Check the public quick-tunnel URL; restart the tunnel (=> new URL announced) if it stopped answering.

Quick tunnels can go stale while cloudflared keeps running, so process liveness is not enough.
Restarts only after FAILS_BEFORE_RESTART consecutive failed checks, to ride out short blips.
"""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request

from ..config import settings

STATE = settings.briefing_path.parent / "tunnel.json"
FAILS = settings.briefing_path.parent / "tunnel_watchdog.json"
FAILS_BEFORE_RESTART = 3


def healthy(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/health", timeout=15) as r:
            return r.status == 200 and json.loads(r.read()).get("ok") is True
    except Exception:
        return False


def decide(ok: bool, fails: int) -> tuple[int, bool]:
    """(new consecutive-failure count, restart?)"""
    if ok:
        return 0, False
    fails += 1
    return (0, True) if fails >= FAILS_BEFORE_RESTART else (fails, False)


def main() -> int:
    try:
        url = json.loads(STATE.read_text())["url"]
    except (OSError, ValueError, KeyError):
        print(json.dumps({"status": "NO_URL"}))
        return 0
    fails = json.loads(FAILS.read_text()).get("fails", 0) if FAILS.exists() else 0
    ok = healthy(url)
    fails, restart = decide(ok, fails)
    FAILS.write_text(json.dumps({"fails": fails}))
    if restart:
        subprocess.run(["systemctl", "--user", "restart", "quant-dashboard-tunnel.service"], check=False)
    print(json.dumps({"status": "OK" if ok else "FAIL", "url": url, "fails": fails, "restarted": restart}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
