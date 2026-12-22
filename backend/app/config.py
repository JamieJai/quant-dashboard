"""Paths and settings. Everything the dashboard reads is configured here so the
source apps can move without touching the readers."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _path(env: str, default: str) -> Path:
    return Path(os.environ.get(env, default)).expanduser()


@dataclass(frozen=True)
class Settings:
    phoenix_root: Path = _path("QD_PHOENIX_ROOT", "~/phoenix_ai_core_mvp")
    stock_root: Path = _path("QD_STOCK_ROOT", "~/python-stock")
    frontend_dist: Path = _path(
        "QD_FRONTEND_DIST", str(Path(__file__).resolve().parents[2] / "frontend" / "dist")
    )
    cache_ttl_seconds: int = int(os.environ.get("QD_CACHE_TTL", "60"))
    briefing_path: Path = _path("QD_BRIEFING", str(Path(__file__).resolve().parents[2] / "var" / "briefing.json"))
    # unit name prefixes that belong to the two quant apps
    unit_prefixes: tuple[str, ...] = ("phoenix-", "python-stock-", "quant-dashboard")

    # --- python-stock (KR) ---
    @property
    def rebalancer_dir(self) -> Path:
        return self.stock_root / "results" / "rebalancer"

    @property
    def kr_paper_state(self) -> Path:
        return self.stock_root / "results" / "toss_pre_breakout_paper_state.json"

    @property
    def kr_paper_gate_csv(self) -> Path:
        return self.stock_root / "results" / "toss_pre_breakout_paper_feedback_gate_summary.csv"

    @property
    def surge_gate(self) -> Path:
        return self.stock_root / "models" / "current" / "recommendation_gate.json"

    @property
    def h7_status(self) -> Path:
        return (
            self.stock_root
            / "results/intraday_research/h7_small_capital_pilot/program/status_latest.json"
        )

    @property
    def h11_h12_result(self) -> Path:
        return self.stock_root / "results/stage3/h11_h12_development_result.json"

    # --- phoenix (US) ---
    @property
    def progress(self) -> Path:
        return self.phoenix_root / "reports" / "research" / "progress_latest.json"

    @property
    def champion_forward(self) -> Path:
        return (
            self.phoenix_root
            / "reports/paper_trading/champion_forward_7d/champion_forward_7d_latest.json"
        )

    @property
    def champion_alignment(self) -> Path:
        return self.phoenix_root / "reports/operations/champion_runtime_alignment_latest.json"

    @property
    def shadow_portfolio(self) -> Path:
        return self.phoenix_root / "reports/paper_trading/shadow_ledger_v2/shadow_portfolio_latest.json"

    @property
    def h10_status(self) -> Path:
        return self.phoenix_root / "reports/research/h10_premarket_gap/status_latest.json"

    @property
    def us_collector_status(self) -> Path:
        return self.phoenix_root / "reports/paper_trading/toss_prospective_market_data/status_latest.json"

    @property
    def kill_switch(self) -> Path:
        return self.phoenix_root / "reports/paper_trading/kill_switch/kill_switch_validation_latest.json"

    @property
    def phoenix_reports(self) -> Path:
        return self.phoenix_root / "reports"


settings = Settings()
