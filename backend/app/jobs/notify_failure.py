"""Telegram alert for a failed systemd unit. Wired via `OnFailure=quant-dashboard-notify@%n.service`.

Reads the bot credentials from the Phoenix `.env` (TELEGRAM_BOTS = "NAME|chat_id:token,...") and
sends only to the profile named in QD_ALERT_PROFILE, never to every recipient. One alert per unit
per QD_ALERT_COOLDOWN_H hours so a timer that fails every 30 minutes does not flood the chat.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from ..config import settings
from ..util import KST

STATE = Path(os.getenv("QD_ALERT_STATE", str(settings.briefing_path.parent / "alert_state.json")))
COOLDOWN_S = float(os.getenv("QD_ALERT_COOLDOWN_H", "6")) * 3600
LOG_LINES = 12
MAX_CHARS = 3500


def read_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        out[k.strip().removeprefix("export ").strip()] = v.strip().strip('"').strip("'")
    return out


def pick_profile(bots: str, name: str) -> tuple[str, str] | None:
    """(chat_id, token) of the named entry in a TELEGRAM_BOTS string."""
    for item in bots.replace("\n", ",").replace(";", ",").split(","):
        item = item.strip()
        if "|" not in item:
            continue
        n, rest = item.split("|", 1)
        if n.strip() == name and ":" in rest:
            chat_id, token = rest.split(":", 1)
            return chat_id.strip(), token.strip()
    return None


def should_send(unit: str, now: float, state: dict[str, float]) -> bool:
    return now - state.get(unit, 0.0) >= COOLDOWN_S


def build_text(unit: str, logs: str) -> str:
    when = datetime.now(KST).strftime("%m-%d %H:%M")
    tail = "\n".join(logs.strip().splitlines()[-LOG_LINES:])
    text = f"⚠️ 작업 실패: {unit}\n{when} KST · automation01\n\n{tail}\n\n대시보드 시스템 탭에서 확인하세요."
    return text[:MAX_CHARS]


def _journal(unit: str) -> str:
    try:
        return subprocess.run(
            ["journalctl", "--user", "-u", unit, "-n", str(LOG_LINES * 2), "--no-pager", "-o", "cat"],
            capture_output=True, text=True, timeout=10,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return "(로그를 읽지 못함)"


def send(token: str, chat_id: str, text: str) -> None:
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text, "disable_web_page_preview": "true"}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data)
    with urllib.request.urlopen(req, timeout=15) as r:
        if r.status != 200:
            raise RuntimeError(f"telegram HTTP {r.status}")


def main(argv: list[str]) -> int:
    unit = argv[1] if len(argv) > 1 else "unknown"
    test = "--test" in argv
    env = read_env(Path(os.getenv("QD_ALERT_ENV", str(settings.phoenix_root / ".env"))))
    name = os.getenv("QD_ALERT_PROFILE") or env.get("QD_ALERT_PROFILE", "")
    prof = pick_profile(env.get("TELEGRAM_BOTS", ""), name) if name else None
    if not prof:
        print(json.dumps({"status": "NO_RECIPIENT", "profile": name or None}))
        return 0
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = time.time()
    if not test and not should_send(unit, now, state):
        print(json.dumps({"status": "COOLDOWN", "unit": unit}))
        return 0
    text = "✅ 실패 알림 테스트입니다. 이 메시지가 보이면 설정 완료." if test else build_text(unit, _journal(unit))
    send(prof[1], prof[0], text)
    if not test:
        state[unit] = now
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state))
    print(json.dumps({"status": "SENT", "unit": unit, "profile": name}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
