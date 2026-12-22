"""Run a Cloudflare quick tunnel to the dashboard and announce each new public URL on Telegram.

Quick tunnels (trycloudflare.com) need no account or domain, but the URL changes whenever the
tunnel restarts, so every new URL is sent to the recipients in QD_TUNNEL_NOTIFY:
a comma-separated list of TELEGRAM_BOTS profile names, or "all".
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from ..config import settings
from ..util import KST
from .notify_failure import read_env, send

URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
STATE = settings.briefing_path.parent / "tunnel.json"
CLOUDFLARED = os.getenv("QD_CLOUDFLARED", str(Path.home() / ".local/bin/cloudflared"))
ORIGIN = os.getenv("QD_TUNNEL_ORIGIN", "http://127.0.0.1:8080")


def profiles(bots: str) -> list[tuple[str, str, str]]:
    """(name, chat_id, token) for every NAME|chat_id:token entry."""
    out = []
    for item in bots.replace("\n", ",").replace(";", ",").split(","):
        item = item.strip()
        if "|" not in item:
            continue
        name, rest = item.split("|", 1)
        if ":" in rest:
            chat_id, token = rest.split(":", 1)
            out.append((name.strip(), chat_id.strip(), token.strip()))
    return out


def recipients(bots: str, spec: str) -> list[tuple[str, str, str]]:
    wanted = {s.strip() for s in spec.split(",") if s.strip()}
    if not wanted:
        return []
    return [p for p in profiles(bots) if "all" in wanted or p[0] in wanted]


def message(url: str) -> str:
    return (
        "📈 투자 대시보드 바로가기\n"
        f"{url}\n\n"
        "오늘의 시황 브리핑과 AI 해설, 미국·한국 모델 신호와 검증 성적을 한 화면에서 볼 수 있어요.\n"
        "· 휴대폰·PC 브라우저에서 바로 열립니다 (로그인 없음)\n"
        "· 서버가 재시작되면 주소가 바뀌는데, 바뀔 때마다 여기로 새 주소를 보내드려요\n\n"
        "※ 참고용 분석이며 매수·매도 추천이 아닙니다. 최종 판단은 직접 해주세요."
    )


def announce(url: str) -> list[str]:
    env = read_env(settings.phoenix_root / ".env")
    spec = os.getenv("QD_TUNNEL_NOTIFY") or env.get("QD_TUNNEL_NOTIFY", "")
    sent = []
    for name, chat_id, token in recipients(env.get("TELEGRAM_BOTS", ""), spec):
        try:
            send(token, chat_id, message(url))
            sent.append(name)
        except Exception as e:  # one bad recipient must not stop the others
            print(f"telegram send to {name} failed: {type(e).__name__}", flush=True)
    return sent


def main() -> int:
    proc = subprocess.Popen(
        [CLOUDFLARED, "tunnel", "--no-autoupdate", "--url", ORIGIN],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
    )
    announced = False
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
        m = URL_RE.search(line)
        if m and not announced:
            announced = True
            url = m.group(0)
            sent = announce(url)
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps({
                "url": url, "since": datetime.now(KST).isoformat(timespec="seconds"), "sent_to": sent,
            }, ensure_ascii=False))
            print(json.dumps({"status": "TUNNEL_UP", "url": url, "sent_to": sent}), flush=True)
    return proc.wait()


if __name__ == "__main__":
    sys.exit(main())
