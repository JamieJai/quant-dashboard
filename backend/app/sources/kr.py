"""KR app (python-stock): ETF 50/50 shadow, pre-breakout paper trading, screening, surge gate, H7."""
from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from ..config import settings
from ..util import file_info, read_csv, read_json, sqlite_ro, to_float, ymd


def etf_shadow() -> dict[str, Any]:
    status = read_json(settings.rebalancer_dir / "status_latest.json") or {}
    db = settings.rebalancer_dir / "ledger.sqlite3"
    nav: list[dict[str, Any]] = []
    fills: list[dict[str, Any]] = []
    try:
        with sqlite_ro(db) as conn:
            initial = float(
                (conn.execute("select value from meta where key='initial_capital_krw'").fetchone() or [1e7])[0]
            )
            first_closes: dict[str, float] | None = None
            for r in conn.execute("select date, nav, closes_json from nav order by date"):
                closes = json.loads(r["closes_json"])
                first_closes = first_closes or closes
                # each ETF on its own, rebased to inception, so the 50/50 mix can be read against its parts
                legs = {
                    sym: round(closes[sym] / first_closes[sym] - 1, 6)
                    for sym in closes
                    if first_closes.get(sym)
                }
                nav.append(
                    {"date": r["date"], "nav": r["nav"], "return": round(r["nav"] / initial - 1, 6), **legs}
                )
            fills = [dict(r) for r in conn.execute(
                "select session_date, symbol, side, quantity, price, cost_krw, realized_gain_krw from fills order by session_date"
            )]
    except Exception as exc:  # noqa: BLE001 - surface any ledger problem to the UI
        return {"error": f"ledger unreadable: {exc}", "status": status}

    keep = (
        "strategy_id", "mode", "inception_date", "nav_date", "nav_krw", "cash_krw",
        "initial_capital_krw", "return_since_start_pct", "target_weights", "band_pp",
        "positions", "max_abs_drift_pp", "band_breached_now", "next_check_date",
        "last_run", "last_action", "total_costs_krw", "estimated_tax", "as_of", "pending_intents",
    )
    return {
        **{k: status.get(k) for k in keep},
        "nav_series": nav,
        "fills": fills,
        "file": file_info(settings.rebalancer_dir / "status_latest.json"),
    }


def _gate() -> dict[str, Any] | None:
    rows = read_csv(settings.kr_paper_gate_csv)
    if not rows:
        return None
    r = rows[0]
    return {
        "scenario": r.get("scenario"),
        "passed": r.get("gate_pass") == "True",
        "fail_reasons": [x for x in (r.get("gate_fail_reasons") or "").split(";") if x],
        "sample_size": int(r.get("sample_size") or 0),
        "win_rate": to_float(r.get("win_rate")),
        "avg_net_return_pct": to_float(r.get("avg_net_return_pct")),
        "median_net_return_pct": to_float(r.get("median_net_return_pct")),
        "profit_factor": to_float(r.get("profit_factor")),
        "max_drawdown_pct": to_float(r.get("max_drawdown_pct")),
        "worst_loss_streak_trades": to_float(r.get("worst_loss_streak_trades")),
        "positive_month_rate": to_float(r.get("positive_month_rate")),
        "total_pnl_krw": to_float(r.get("total_pnl_krw")),
    }


def pre_breakout_paper() -> dict[str, Any]:
    state = read_json(settings.kr_paper_state) or {}
    closed = sorted(state.get("closed_positions") or [], key=lambda p: (p.get("exit_date") or "", p.get("code") or ""))
    trades, cum = [], 0.0
    monthly: dict[str, dict[str, float]] = defaultdict(lambda: {"pnl_krw": 0.0, "trades": 0, "wins": 0})
    for p in closed:
        pnl = to_float(p.get("pnl_krw")) or 0.0
        cum += pnl
        month = ymd(p.get("exit_date"))[:7] if p.get("exit_date") else "?"
        monthly[month]["pnl_krw"] += pnl
        monthly[month]["trades"] += 1
        monthly[month]["wins"] += 1 if pnl > 0 else 0
        trades.append(
            {
                "code": p.get("code"),
                "name": p.get("name"),
                "sector": p.get("sector"),
                "entry_date": ymd(p.get("entry_date")),
                "exit_date": ymd(p.get("exit_date")),
                "exit_reason": p.get("exit_reason"),
                "net_return_pct": to_float(p.get("net_return_pct")),
                "pnl_krw": pnl,
                "cum_pnl_krw": round(cum, 0),
            }
        )
    open_positions = [
        {
            "code": p.get("code"),
            "name": p.get("name"),
            "entry_date": ymd(p.get("entry_date")),
            "entry_price": p.get("entry_price"),
            "target_pct": p.get("target_pct"),
            "stop_pct": p.get("stop_pct"),
            "hold_days": p.get("hold_days"),
            "notional_krw": p.get("notional_krw"),
        }
        for p in state.get("positions") or []
    ]
    return {
        "updated_at": state.get("updated_at"),
        "gate": _gate(),
        "trades": trades,
        "monthly": [{"month": m, **v} for m, v in sorted(monthly.items())],
        "open_positions": open_positions,
        "file": file_info(settings.kr_paper_state),
    }


def screening() -> dict[str, Any]:
    out = []
    results = settings.stock_root / "results"
    for investor in ("연기금", "금융투자", "외국인"):
        files = sorted(results.glob(f"screening_result_{investor}_*.csv"))
        if not files:
            continue
        rows = read_csv(files[-1])
        stamp = files[-1].name.split("_")[3]
        # The KRX fetch fails silently (empty frame -> 0 matches). Fetched data is cached only
        # when non-empty, so 0 matches with no cache file for that date means "fetch failed".
        cached = (settings.stock_root / "cache/krx_investor_flow" / investor / f"KOSPI_{stamp}.csv.gz").is_file()
        data_ok = bool(rows) or cached
        top = sorted(rows, key=lambda r: -(to_float(r.get("pension_net_buy_amount_sum_eok")) or 0))[:15]
        out.append(
            {
                "investor": investor,
                "date": ymd(stamp),
                "matches": len(rows),
                "data_ok": data_ok,
                "top": [
                    {
                        "code": r.get("code"),
                        "name": r.get("name"),
                        "market": r.get("market"),
                        "market_cap_eok": to_float(r.get("market_cap_eok")),
                        "streak_days": int(r.get("consecutive_pension_net_buy_days") or 0),
                        "bucket": int(r.get("alert_bucket_days") or 0),
                        "net_buy_sum_eok": to_float(r.get("pension_net_buy_amount_sum_eok")),
                        "net_buy_cap_ratio": to_float(r.get("pension_net_buy_amount_market_cap_ratio")),
                    }
                    for r in top
                ],
            }
        )
    return {"investors": latest_only(out)}


def latest_only(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """An investor dropped from the screener (INVESTOR_NAMES) leaves its last file behind: hide stale ones."""
    latest = max((r["date"] or "" for r in rows), default="")
    return [r for r in rows if (r["date"] or "") == latest]


def surge_gate() -> dict[str, Any]:
    d = read_json(settings.surge_gate) or {}
    return {
        "status": d.get("status"),
        "passed": d.get("passed"),
        "created_at_kst": d.get("created_at_kst"),
        "failed_checks": [k for k, v in (d.get("checks") or {}).items() if not v],
        "metrics": d.get("metrics"),
    }


def h7() -> dict[str, Any]:
    d = read_json(settings.h7_status) or {}
    return {
        "data_progress": d.get("data_progress"),
        "status": d.get("status") or d.get("program_status"),
        "file": file_info(settings.h7_status),
    }


def research_verdicts() -> dict[str, Any]:
    """One-shot development verdicts of preregistered KR stock-selection hypotheses."""
    d = read_json(settings.h11_h12_result) or {}
    decision = d.get("decision") or {}
    if not decision:
        return {"items": [], "file": file_info(settings.h11_h12_result)}
    h11 = (d.get("H11") or {}).get("metrics") or {}
    ablations = {
        k.removeprefix("H11_ablation_").removesuffix("_only"): ((d.get(k) or {}).get("metrics") or {}).get(
            "annualized_excess_arith"
        )
        for k in d
        if k.startswith("H11_ablation_")
    }
    add = (d.get("H12") or {}).get("addition") or {}
    panel = d.get("panel") or {}
    years = [y.get("year") for y in h11.get("yearly") or []]
    period = f"{years[0]}–{years[-1]}" if years else f"{str(panel.get('first', ''))[:4]}–{str(panel.get('last', ''))[:4]}"
    reb = sorted(add.get("per_rebalance") or {})
    h12_period = f"{reb[0][:4]}–{reb[-1][:4]}" if reb else period
    items = [
        {
            "id": "H11",
            "name": "다요인 월간 (가치·수익성·모멘텀·저변동)",
            "verdict": decision.get("H11"),
            "period": period,
            "metrics": {
                "annual_excess": h11.get("annualized_excess_arith"),
                "nw_t": h11.get("nw_t_monthly_excess"),
                "mdd": h11.get("mdd_strategy"),
                "mdd_bench": h11.get("mdd_benchmark"),
                "positive_year_share": h11.get("positive_excess_year_share"),
            },
            "ablations": ablations,
        },
        {
            "id": "H12",
            "name": "KOSPI200 신규 편입 이벤트",
            "verdict": decision.get("H12"),
            "period": h12_period,
            "metrics": {
                "mean_per_event": add.get("mean_net_excess_per_event"),
                "t_clustered": add.get("t_rebalance_clustered"),
                "positive_share": add.get("positive_rebalance_share"),
                "n_events": add.get("n_stock_events"),
                "n_rebalances": add.get("n_rebalances"),
            },
            "ablations": {},
        },
    ]
    return {"generated_kst": d.get("generated_kst"), "items": items, "file": file_info(settings.h11_h12_result)}
