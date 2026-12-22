"""'오늘의 액션': what the strategies say to do now, plus positions still inside their hold window.

Read-only. Exit tracking mirrors the champion forward scorer's rule (entry = signal-day
open; stop first on a same-day double touch; a gap through TP/SL fills at the open;
otherwise the close of trading day N), so the page and the official scoring agree.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from ..config import settings
from ..sources import kr, us
from ..util import file_info, read_csv, read_json, to_float

# NYSE full-day closures; future exit dates are estimates outside this list.
NYSE_HOLIDAYS = {
    date.fromisoformat(d)
    for d in (
        "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19",
        "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
        "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18",
        "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
    )
}
LOOKBACK_SIGNAL_DATES = 12


def nyse_trading_days(start: date, n: int) -> list[date]:
    """First n NYSE sessions starting at start (inclusive)."""
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5 and d not in NYSE_HOLIDAYS:
            out.append(d)
        d += timedelta(days=1)
    return out


def load_bars(ticker: str) -> list[dict[str, Any]]:
    path: Path = settings.phoenix_root / "data" / f"{ticker.replace('^', 'IDX_').replace('/', '_')}.csv"
    bars = []
    for r in read_csv(path):
        o, h, lo, c = (to_float(r.get(k)) for k in ("Open", "High", "Low", "Close"))
        if None in (o, h, lo, c) or not r.get("Date"):
            continue
        bars.append({"date": r["Date"][:10], "open": o, "high": h, "low": lo, "close": c})
    return bars


def track(bars: list[dict[str, Any]], entry_date: str, tp: float, sl: float, hold: int) -> dict[str, Any]:
    """Follow one position from the signal-day open with the bars that exist so far."""
    prior = [b for b in bars if b["date"] < entry_date]
    window = [b for b in bars if b["date"] >= entry_date][:hold]
    ref = prior[-1]["close"] if prior else None
    if not window or window[0]["date"] != entry_date:
        return {"state": "PENDING_ENTRY", "ref_close": ref, "ref_date": prior[-1]["date"] if prior else None}
    entry = window[0]["open"]
    tp_px, sl_px = entry * (1 + tp), entry * (1 - sl)
    for i, b in enumerate(window, start=1):
        hit = None
        if i > 1 and b["open"] <= sl_px:
            hit = ("SL_GAP", b["open"])
        elif i > 1 and b["open"] >= tp_px:
            hit = ("TP_GAP", b["open"])
        elif b["low"] <= sl_px:
            hit = ("SL", sl_px)
        elif b["high"] >= tp_px:
            hit = ("TP", tp_px)
        if hit:
            return {"state": "EXITED", "reason": hit[0], "entry": entry, "exit": hit[1], "exit_date": b["date"],
                    "return": hit[1] / entry - 1, "days_held": i, "tp_price": tp_px, "sl_price": sl_px}
    last = window[-1]
    if len(window) >= hold:
        return {"state": "EXITED", "reason": "TIME", "entry": entry, "exit": last["close"], "exit_date": last["date"],
                "return": last["close"] / entry - 1, "days_held": hold, "tp_price": tp_px, "sl_price": sl_px}
    return {"state": "OPEN", "entry": entry, "last_close": last["close"], "last_date": last["date"],
            "return": last["close"] / entry - 1, "days_held": len(window), "tp_price": tp_px, "sl_price": sl_px}


def us_actions(verdicts: dict[str, str]) -> dict[str, Any]:
    root = settings.phoenix_root
    sig_dir, uni_dir = root / "data/research/champion_forward_signals", root / "data/research/phoenix_champion_paper_universe"
    files = sorted(uni_dir.glob("????-??-??.json"))[-LOOKBACK_SIGNAL_DATES:]
    spy = load_bars("SPY")
    latest_bar = spy[-1]["date"] if spy else None
    bar_cache: dict[str, list[dict[str, Any]]] = {}
    today_picks: list[dict[str, Any]] = []
    positions: list[dict[str, Any]] = []
    latest_date = files[-1].stem if files else None
    contract: dict[str, Any] = {}
    for f in files:
        uni = read_json(f) or {}
        sig = read_json(sig_dir / f.name) or {}
        contract = sig.get("execution_contract") or contract
        tp, sl = float(contract.get("take_profit", 0.08)), float(contract.get("stop_loss", 0.04))
        hold = int(contract.get("hold_days", 7))
        sessions = nyse_trading_days(date.fromisoformat(f.stem), hold)
        for t in [str(x).upper() for x in uni.get("tickers") or []]:
            bars = bar_cache.setdefault(t, load_bars(t))
            st = track(bars, f.stem, tp, sl, hold)
            row = {"signal_date": f.stem, "ticker": t, "exit_due": sessions[-1].isoformat(), **st}
            if f.stem == latest_date:
                today_picks.append(row)
            elif st["state"] in ("OPEN", "PENDING_ENTRY") or (
                st["state"] == "EXITED" and latest_bar and st["exit_date"] >= _recent(spy, 3)
            ):
                positions.append(row)
    picks = us.champion_picks()
    return {
        "market_date": latest_date,
        "known_at": (read_json(sig_dir / f"{latest_date}.json") or {}).get("known_at_utc") if latest_date else None,
        "latest_bar": latest_bar,
        "rule": {"take_profit": contract.get("take_profit", 0.08), "stop_loss": contract.get("stop_loss", 0.04),
                 "hold_days": contract.get("hold_days", 7), "max_gap_open": contract.get("max_gap_open", 0.08)},
        "slots": picks.get("intended_slots") or 5,
        "picks": today_picks,
        "cash": [s for s in picks.get("slots", []) if not s["selected"]],
        "positions": sorted(positions, key=lambda r: (r["state"] != "OPEN", r["signal_date"]), reverse=False),
        "verdict": verdicts.get("us_champion_7d"),
        "file": file_info(files[-1]) if files else None,
    }


def _recent(bars: list[dict[str, Any]], n: int) -> str:
    return bars[-n]["date"] if len(bars) >= n else (bars[0]["date"] if bars else "")


def kr_actions(verdicts: dict[str, str]) -> dict[str, Any]:
    etf = kr.etf_shadow()
    positions = etf.get("positions") or {}
    due = etf.get("next_check_date")
    last = etf.get("last_run") or {}
    if etf.get("pending_intents") or (last.get("decision") == "REBALANCE" and last.get("session_date") == etf.get("as_of")):
        action = "REBALANCE"
    elif etf.get("band_breached_now"):
        action = "BAND_BREACHED"  # beyond the band, but only acted on at the next monthly check
    else:
        action = "HOLD"
    screening = kr.screening()
    return {
        "etf": {
            "action": action,
            "next_check_date": due,
            "band_pp": etf.get("band_pp"),
            "max_abs_drift_pp": etf.get("max_abs_drift_pp"),
            "nav_date": etf.get("nav_date"),
            "legs": [
                {"code": code, "name": p.get("name"), "close": p.get("close"), "target_weight": p.get("target_weight"),
                 "weight": p.get("weight"), "drift_pp": p.get("drift_pp")}
                for code, p in positions.items()
            ],
            "last_action": etf.get("last_action"),
            "verdict": verdicts.get("kr_etf_5050"),
            "return_since_start_pct": etf.get("return_since_start_pct"),
        },
        "screening": [
            {"investor": s["investor"], "date": s["date"], "matches": s["matches"], "data_ok": s.get("data_ok", True),
             "top": [{"code": t["code"], "name": t["name"], "streak_days": t["streak_days"]} for t in s["top"][:5]]}
            for s in screening.get("investors", [])
        ],
        "pre_breakout_verdict": verdicts.get("kr_pre_breakout"),
    }


def build(board: list[dict[str, Any]]) -> dict[str, Any]:
    verdicts = {b["id"]: b["verdict"] for b in board}
    return {"us": us_actions(verdicts), "kr": kr_actions(verdicts)}
