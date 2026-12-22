"""Builds a tiny fake phoenix/python-stock tree so the API can be tested without real data.
Environment variables must be set before `app` is imported (settings read them at import)."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(tempfile.mkdtemp(prefix="qd-fixture-"))
PHX = ROOT / "phoenix"
STK = ROOT / "stock"
os.environ["QD_PHOENIX_ROOT"] = str(PHX)
os.environ["QD_STOCK_ROOT"] = str(STK)
os.environ["QD_FRONTEND_DIST"] = str(ROOT / "dist")
os.environ["QD_CACHE_TTL"] = "0"


def _w(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def stat(mean, n=10, t=0.5, hit=0.5):
    return {"mean": mean, "n": n, "t_stat": t, "hit_rate": hit, "std": 0.03}


# --- phoenix ---
_w(PHX / "reports/paper_trading/champion_forward_7d/champion_forward_7d_latest.json", {
    "status": "SCORED",
    "counts": {"cash_weight": 0.4, "trades": 3, "exit_reasons": {"TP": 1, "SL": 2}, "signal_dates_scored": 3},
    "pending": [],
    "rule": {"exit": "TP/SL"},
    "dates": [
        {"signal_date": "2026-08-03", "window_end": "2026-08-11", "portfolio_net": 0.02, "spy_net": 0.01, "excess_vs_spy": 0.01, "cash_slots": 1, "slots": 5},
        {"signal_date": "2026-08-04", "window_end": "2026-08-12", "portfolio_net": -0.05, "spy_net": 0.0, "excess_vs_spy": -0.05, "cash_slots": 0, "slots": 5},
        {"signal_date": "2026-08-12", "window_end": "2026-08-20", "portfolio_net": -0.01, "spy_net": -0.03, "excess_vs_spy": 0.02, "cash_slots": 2, "slots": 5},
    ],
    "date_level_non_overlapping_7d": {"portfolio_net": stat(-0.004, 2), "excess_vs_spy": stat(0.015, 2, t=0.8)},
    "date_level_all": {},
    "trade_level": {"net_return": stat(-0.007, 3, t=-2.3)},
})
_w(PHX / "reports/operations/champion_runtime_alignment_latest.json", {
    "status": "FAIL", "champion_id": "x", "blocking_mismatches": ["xgb_blend_weight"],
    "checks": {"xgb_blend_weight": {"passed": False, "actual": 0.3, "required": 0.0}},
})
_w(PHX / "reports/paper_trading/shadow_ledger_v2/shadow_portfolio_latest.json", {
    "status": "WAITING", "prospective_start": "2026-08-03",
    "ledger": {"closed_positions": 8, "mean_net_return": 0.003, "observed_days": 137, "signals": {"REJECTED": 5}, "execution_quote_rejection_rate": 0.2},
})
_w(PHX / "reports/research/h10_premarket_gap/status_latest.json", {
    "status": "ACCUMULATING", "arms": {},
    "progress": {"eligible_sessions": 55, "eligible_sessions_required": 60, "projected_minimum_date_if_no_outages": "2026-12-30"},
})
_w(PHX / "reports/paper_trading/toss_prospective_market_data/status_latest.json", {"status": "DEGRADED", "metrics": {"bar_conflicts": 3}})
_w(PHX / "reports/research/progress_latest.json", {"krx_r2_collection": {"ready_sessions": 96, "missing_session_dates": 0}})
_w(PHX / "reports/ranking_2026-12-18.txt",
   "Rank | Ticker | Final | Reason\n 1 | ACMR   |  80.8 | test\n 2 | STX    |  74.4 | test\n")

_w(PHX / "data/research/champion_forward_signals/2026-12-18.json", {
    "champion_id": "C1", "source_market_date": "2026-12-17", "execution_contract": {"take_profit": 0.08},
    "selected_slots": [
        {"rank": 1, "ticker": "COHR", "final_rank_score": 73.9, "preopen_filter": {"filter_reason": "filtered_by_adverse_numeric"}},
        {"rank": 4, "ticker": "UUUU", "final_rank_score": 71.3, "preopen_filter": {"filter_reason": None}},
    ],
})
_w(PHX / "data/research/phoenix_champion_paper_universe/2026-12-18.json",
   {"market_date": "2026-12-18", "tickers": ["UUUU"], "cash_slots": 4, "intended_slots": 5})

_w(PHX / "reports/research/challengers_v1/status_latest.json", {
    "first_prospective_date": "2026-12-22", "t_critical": 2.13,
    "arms": {"C1_HEDGED_SPY": {"label": "SPY 헤지", "status": "ACCUMULATING", "required": 60,
             "prospective": {"n": 0}, "seen_period_descriptive": {"n": 82, "mean": -0.0038}}},
})

# --- python-stock ---
reb = STK / "results/rebalancer"
_w(STK / "results/stage3/h11_h12_development_result.json", {
    "generated_kst": "2026-12-21T22:41:49+09:00",
    "panel": {"first": "20140102", "last": "20221229"},
    "H11": {"metrics": {"annualized_excess_arith": -0.018, "nw_t_monthly_excess": -0.34}},
    "H11_ablation_value_only": {"metrics": {"annualized_excess_arith": -0.005}},
    "H12": {"addition": {"mean_net_excess_per_event": 0.017, "t_rebalance_clustered": 0.03}},
    "decision": {"H11": "DEVELOPMENT_REJECTED", "H12": "DEVELOPMENT_REJECTED"},
})
_w(reb / "status_latest.json", {"inception_date": "2026-09-28", "return_since_start_pct": -5.0, "nav_krw": 9.5e6, "positions": {}})
reb.mkdir(parents=True, exist_ok=True)
with sqlite3.connect(reb / "ledger.sqlite3") as c:
    c.execute("create table meta(key text, value text)")
    c.execute("insert into meta values('initial_capital_krw','10000000')")
    c.execute("create table nav(date text, cash real, positions_json text, closes_json text, nav real, weights_json text)")
    c.execute("insert into nav values('2026-09-28',0,'{}','{\"069500\":100,\"360750\":50}',1e7,'{}')")
    c.execute("insert into nav values('2026-09-29',0,'{}','{\"069500\":90,\"360750\":55}',9.5e6,'{}')")
    c.execute("create table fills(session_date text, symbol text, side text, quantity int, price real, cost_krw real, realized_gain_krw real)")

_w(STK / "results/toss_pre_breakout_paper_state.json", {
    "updated_at": "2026-12-21",
    "closed_positions": [
        {"code": "000001", "name": "A", "entry_date": "20260801", "exit_date": "20260808", "exit_reason": "target", "net_return_pct": 7.5, "pnl_krw": 75000},
        {"code": "000002", "name": "B", "entry_date": "20260901", "exit_date": "20260908", "exit_reason": "stop", "net_return_pct": -5.5, "pnl_krw": -55000},
    ],
    "positions": [],
})
_w(STK / "results/toss_pre_breakout_paper_feedback_gate_summary.csv",
   "scenario,sample_size,win_rate,avg_net_return_pct,profit_factor,max_drawdown_pct,positive_month_rate,total_pnl_krw,gate_pass,gate_fail_reasons\n"
   "s,2,0.5,1.0,1.36,-5.5,0.5,20000,False,win_rate<0.55\n")
_w(STK / "models/current/recommendation_gate.json", {"status": "REJECTED", "passed": False, "created_at_kst": "2026-08-17T09:00:00+09:00", "checks": {"lookahead_audit": False}, "metrics": {"win_rate": 0.06}})
_w(STK / "results/intraday_research/h7_small_capital_pilot/program/status_latest.json", {"data_progress": {"active_complete_sessions": 56, "required_sessions": 60, "remaining_sessions": 4, "first_active_session": "20260929"}})
_w(STK / "results/screening_result_외국인_20261218_220127_1.csv",
   "code,name,market,market_cap_eok,alert_bucket_days,consecutive_pension_net_buy_days,pension_net_buy_amount_sum_eok,pension_net_buy_amount_market_cap_ratio\n")
_w(STK / "results/screening_result_금융투자_20261218_220110_1.csv",
   "code,name,market,market_cap_eok,alert_bucket_days,consecutive_pension_net_buy_days,pension_net_buy_amount_sum_eok,pension_net_buy_amount_market_cap_ratio\n")
_w(STK / "cache/krx_investor_flow/금융투자/KOSPI_20261218.csv.gz", "x")
_w(STK / "results/screening_result_연기금_20261218_220038_1.csv",
   "code,name,market,market_cap_eok,alert_bucket_days,consecutive_pension_net_buy_days,pension_net_buy_amount_sum_eok,pension_net_buy_amount_market_cap_ratio\n"
   "064400,LG씨엔에스,KOSPI,94173,10,14,1199,1.27\n")
