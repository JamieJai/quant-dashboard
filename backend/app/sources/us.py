"""US app (phoenix_ai_core_mvp): champion forward test, shadow portfolio, H10, collector, ranking."""
from __future__ import annotations

import re
from typing import Any

from ..config import settings
from ..util import file_info, read_json, to_float


def _stat(block: dict | None) -> dict[str, Any] | None:
    if not block:
        return None
    return {k: to_float(block.get(k)) for k in ("mean", "hit_rate", "n", "std", "t_stat")}


def champion_forward() -> dict[str, Any]:
    d = read_json(settings.champion_forward) or {}
    dates = sorted(d.get("dates") or [], key=lambda r: r["signal_date"])

    # Every signal date opens an overlapping 7-day window. For a curve that is honest about
    # compounding, keep only windows that start after the previous chosen window closed.
    curve, port, spy, last_end = [], 1.0, 1.0, ""
    for r in dates:
        if r["signal_date"] <= last_end:
            continue
        port *= 1 + (to_float(r.get("portfolio_net")) or 0.0)
        spy *= 1 + (to_float(r.get("spy_net")) or 0.0)
        last_end = r.get("window_end") or r["signal_date"]
        curve.append(
            {
                "date": r["signal_date"],
                "window_end": r.get("window_end"),
                "strategy": round(port - 1, 6),
                "spy": round(spy - 1, 6),
                "window_strategy": to_float(r.get("portfolio_net")),
                "window_spy": to_float(r.get("spy_net")),
                "cash_slots": r.get("cash_slots"),
                "slots": r.get("slots"),
            }
        )

    windows = [
        {
            "date": r["signal_date"],
            "portfolio_net": to_float(r.get("portfolio_net")),
            "spy_net": to_float(r.get("spy_net")),
            "excess_vs_spy": to_float(r.get("excess_vs_spy")),
            "excess_vs_universe": to_float(r.get("excess_vs_universe")),
            "cash_slots": r.get("cash_slots"),
            "slots": r.get("slots"),
        }
        for r in dates
    ]
    no = d.get("date_level_non_overlapping_7d") or {}
    tl = d.get("trade_level") or {}
    return {
        "status": d.get("status"),
        "generated_at_utc": d.get("generated_at_utc"),
        "rule": (d.get("rule") or {}).get("exit"),
        "cost_model": d.get("cost_model"),
        "counts": d.get("counts"),
        "pending": d.get("pending") or [],
        "non_overlapping": {
            "portfolio_net": _stat(no.get("portfolio_net")),
            "excess_vs_spy": _stat(no.get("excess_vs_spy")),
            "excess_vs_universe": _stat(no.get("excess_vs_universe")),
            "active_excess_vs_universe": _stat(no.get("active_excess_vs_universe")),
        },
        "all_dates": {
            "portfolio_net": _stat((d.get("date_level_all") or {}).get("portfolio_net")),
            "excess_vs_spy": _stat((d.get("date_level_all") or {}).get("excess_vs_spy")),
        },
        "trade_level": {k: _stat(tl.get(k)) for k in ("net_return", "gross_return", "excess_vs_spy")},
        "curve": curve,
        "windows": windows,
        "file": file_info(settings.champion_forward),
    }


def alignment() -> dict[str, Any]:
    d = read_json(settings.champion_alignment) or {}
    checks = d.get("checks") or {}
    return {
        "status": d.get("status"),
        "champion_id": d.get("champion_id"),
        "blocking_mismatches": d.get("blocking_mismatches") or [],
        "checks": {
            k: {"passed": v.get("passed"), "actual": v.get("actual"), "required": v.get("required")}
            for k, v in checks.items()
        },
        "file": file_info(settings.champion_alignment),
    }


def shadow_portfolio() -> dict[str, Any]:
    d = read_json(settings.shadow_portfolio) or {}
    return {
        "status": d.get("status"),
        "prospective_start": d.get("prospective_start"),
        "ledger": d.get("ledger"),
        "market_data_source": d.get("market_data_source"),
        "file": file_info(settings.shadow_portfolio),
    }


def h10() -> dict[str, Any]:
    d = read_json(settings.h10_status) or {}
    return {
        "status": d.get("status"),
        "hypothesis_id": d.get("hypothesis_id"),
        "arms": d.get("arms"),
        "progress": d.get("progress"),
        "preregistered_at_utc": (d.get("preregistration") or {}).get("preregistered_at_utc"),
        "file": file_info(settings.h10_status),
    }


def collector() -> dict[str, Any]:
    d = read_json(settings.us_collector_status) or {}
    m = d.get("metrics") or {}
    keep = (
        "runs_by_status",
        "distinct_market_dates",
        "latest_observed_at_utc",
        "latest_run_age_seconds",
        "quote_coverage_fraction",
        "candle_request_coverage_fraction",
        "errors_by_component",
        "bar_conflicts",
        "minute_bars",
    )
    return {
        "status": d.get("status"),
        "metrics": {k: m.get(k) for k in keep},
        "file": file_info(settings.us_collector_status),
    }


_RANK_ROW = re.compile(r"^\s*(\d+)\s*\|")


def latest_ranking() -> dict[str, Any]:
    """The ranking text the 21:00 Telegram alert is built from."""
    files = sorted(settings.phoenix_reports.glob("ranking_*.txt"))
    if not files:
        return {"date": None, "rows": []}
    path = files[-1]
    header: list[str] = []
    rows: list[dict[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("Rank |"):
            header = [h.strip() for h in line.split("|")]
        elif header and _RANK_ROW.match(line):
            cells = [c.strip() for c in line.split("|")]
            rows.append(dict(zip(header, cells, strict=False)))
    return {
        "date": path.stem.removeprefix("ranking_"),
        "rows": rows,
        "file": file_info(path),
    }


def progress() -> dict[str, Any]:
    return read_json(settings.progress) or {}


def kill_switch() -> dict[str, Any]:
    d = read_json(settings.kill_switch) or {}
    return {"status": d.get("status"), "validated_at_utc": d.get("validated_at_utc")}


def champion_picks() -> dict[str, Any]:
    """Latest frozen-champion pre-open picks: what the forward test scores and Telegram sends."""
    sig_dir = settings.phoenix_root / "data/research/champion_forward_signals"
    uni_dir = settings.phoenix_root / "data/research/phoenix_champion_paper_universe"
    files = sorted(uni_dir.glob("????-??-??.json"))
    if not files:
        return {"market_date": None, "slots": []}
    universe = read_json(files[-1]) or {}
    signal = read_json(sig_dir / files[-1].name) or {}
    picks = {str(t).upper() for t in universe.get("tickers") or []}
    slots = []
    for s in signal.get("selected_slots") or []:
        pf = s.get("preopen_filter") or {}
        slots.append(
            {
                "rank": s.get("rank"),
                "ticker": s.get("ticker"),
                "selected": str(s.get("ticker", "")).upper() in picks,
                "score": to_float(s.get("final_rank_score")),
                "confidence": to_float(s.get("confidence_score")),
                "risk": to_float(s.get("risk_score")),
                "sector_etf": s.get("sector_etf"),
                "regime": s.get("regime"),
                "filter_reason": pf.get("filter_reason"),
            }
        )
    telegram = read_json(settings.phoenix_root / "reports/operations/champion_telegram/status_latest.json")
    return {
        "market_date": universe.get("market_date"),
        "source_market_date": signal.get("source_market_date"),
        "champion_id": signal.get("champion_id"),
        "cash_slots": universe.get("cash_slots"),
        "intended_slots": universe.get("intended_slots"),
        "execution_contract": signal.get("execution_contract"),
        "slots": slots,
        "telegram": telegram,
        "file": file_info(files[-1]),
    }


def challengers() -> dict[str, Any]:
    d = read_json(settings.phoenix_root / "reports/research/challengers_v1/status_latest.json") or {}
    return {
        "first_prospective_date": d.get("first_prospective_date"),
        "t_critical": d.get("t_critical"),
        "arms": d.get("arms") or {},
        "generated_at_utc": d.get("generated_at_utc"),
    }
