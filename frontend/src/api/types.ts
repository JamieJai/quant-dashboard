// Shapes returned by the FastAPI backend (backend/app). Keep in sync with the readers there.

export type Severity = "critical" | "serious" | "warning" | "info";
export type Verdict = "passed" | "accumulating" | "failed" | "rejected" | "no_edge";
export type Market = "us" | "kr" | "ops";

export interface Finding {
  id: string;
  severity: Severity;
  market: Market;
  title: string;
  detail: string;
  action: string | null;
}

export interface ValidationRow {
  id: string;
  market: Market;
  name: string;
  since: string | null;
  evidence: string;
  progress: { n: number | null; of?: number | null; unit: string };
  headline: string;
  abs: string | null;
  verdict: Verdict;
  note: string | null;
}

export interface Overview {
  generated_at: string;
  findings: Finding[];
  finding_counts: Record<Severity, number>;
  validation: ValidationRow[];
  unit_health: Record<"ok" | "degraded" | "failed" | "disabled", number>;
  r2_collection?: { ready_sessions: number; missing_session_dates: number; last_ready_session: string; status: string };
}

export interface Stat {
  mean: number | null;
  hit_rate: number | null;
  n: number | null;
  std: number | null;
  t_stat: number | null;
}

export interface FileInfo {
  path: string;
  exists: boolean;
  modified_at: string | null;
  age_hours: number | null;
}

export interface UsData {
  champion: {
    status: string;
    rule: string;
    counts: { cash_weight: number; trades: number; exit_reasons: Record<string, number>; signal_dates_scored: number };
    pending: { signal_date: string; bars_available: number; bars_required: number }[];
    non_overlapping: Record<"portfolio_net" | "excess_vs_spy" | "excess_vs_universe" | "active_excess_vs_universe", Stat | null>;
    trade_level: Record<"net_return" | "gross_return" | "excess_vs_spy", Stat | null>;
    curve: { date: string; window_end: string; strategy: number; spy: number; window_strategy: number; window_spy: number; cash_slots: number; slots: number }[];
    windows: { date: string; portfolio_net: number; spy_net: number; excess_vs_spy: number; cash_slots: number; slots: number }[];
    file: FileInfo;
  };
  alignment: {
    status: string;
    champion_id: string;
    blocking_mismatches: string[];
    checks: Record<string, { passed: boolean; actual: unknown; required: unknown }>;
  };
  ranking: { date: string | null; rows: Record<string, string>[]; file?: FileInfo };
  picks: {
    market_date: string | null;
    source_market_date: string | null;
    champion_id: string | null;
    cash_slots: number | null;
    intended_slots: number | null;
    execution_contract: { take_profit: number; stop_loss: number; hold_days: number; max_gap_open: number } | null;
    slots: { rank: number; ticker: string; selected: boolean; score: number | null; confidence: number | null; risk: number | null; sector_etf: string | null; regime: string | null; filter_reason: string | null }[];
    telegram: { status: string; sent_at_kst: string; recipients: number; market_date: string } | null;
    telegram_enabled: boolean;
  };
  shadow: {
    status: string;
    prospective_start: string;
    ledger: { closed_positions: number; mean_net_return: number; win_rate: number; observed_days: number; signals: Record<string, number>; execution_quote_rejection_rate: number } | null;
  };
  h10: {
    status: string;
    arms: Record<string, { event_sessions: number; event_sessions_required: number; events: number; status: string }>;
    progress: { eligible_sessions: number; eligible_sessions_required: number; projected_minimum_date_if_no_outages: string; last_eligible_session: string };
  };
  collector: { status: string; metrics: Record<string, unknown>; file: FileInfo };
  challengers: {
    first_prospective_date: string | null;
    t_critical: number | null;
    arms: Record<string, ChallengerArm>;
  };
  kill_switch: { status: string; validated_at_utc: string };
}

export interface EtfPosition {
  name: string;
  quantity: number;
  close: number;
  market_value_krw: number;
  weight: number;
  target_weight: number;
  drift_pp: number;
  cost_basis_krw: number;
}

export interface Trade {
  code: string;
  name: string;
  sector: string | null;
  entry_date: string;
  exit_date: string;
  exit_reason: string;
  net_return_pct: number;
  pnl_krw: number;
  cum_pnl_krw: number;
}

export interface KrData {
  etf: {
    inception_date: string;
    nav_date: string;
    nav_krw: number;
    cash_krw: number;
    initial_capital_krw: number;
    return_since_start_pct: number;
    positions: Record<string, EtfPosition>;
    max_abs_drift_pp: number;
    band_pp: number;
    next_check_date: string;
    last_action: { session_date: string; decision: string; reason: string };
    total_costs_krw: number;
    nav_series: ({ date: string; nav: number; return: number } & Record<string, number | string>)[];
  };
  paper: {
    updated_at: string;
    gate: {
      passed: boolean;
      fail_reasons: string[];
      sample_size: number;
      win_rate: number;
      avg_net_return_pct: number;
      median_net_return_pct: number;
      profit_factor: number;
      max_drawdown_pct: number;
      worst_loss_streak_trades: number;
      positive_month_rate: number;
      total_pnl_krw: number;
    } | null;
    trades: Trade[];
    monthly: { month: string; pnl_krw: number; trades: number; wins: number }[];
    open_positions: { code: string; name: string; entry_date: string; entry_price: number; target_pct: number; stop_pct: number; hold_days: number; notional_krw: number }[];
  };
  screening: {
    investors: {
      investor: string;
      date: string;
      matches: number;
      data_ok?: boolean;
      top: { code: string; name: string; market: string; market_cap_eok: number; streak_days: number; bucket: number; net_buy_sum_eok: number; net_buy_cap_ratio: number }[];
    }[];
  };
  surge: { status: string; created_at_kst: string; failed_checks: string[]; metrics: Record<string, number> };
  h7: { data_progress: Record<string, number | string | boolean> | null };
  research: {
    generated_kst?: string;
    items: {
      id: string;
      name: string;
      verdict: string | null;
      period: string;
      metrics: Record<string, number | null>;
      ablations: Record<string, number | null>;
    }[];
  };
}

export interface UnitRow {
  unit: string;
  scope: "user" | "system";
  app: "phoenix" | "python-stock" | "quant-dashboard";
  description: string;
  health: "ok" | "degraded" | "failed" | "disabled";
  kind: "daemon" | "timer" | "service";
  result: string;
  exit_status: string;
  last_exit: string | null;
  last_trigger: string | null;
  next_run: string | null;
  note: string | null;
}

export interface ChallengerStats {
  n: number;
  mean: number | null;
  hac_t: number | null;
  hit_rate: number | null;
  own_mean_portfolio_net: number | null;
  baseline_mean_portfolio_net: number | null;
}

export interface ChallengerArm {
  label: string;
  hold: number;
  status: "ACCUMULATING" | "PASSED" | "REJECTED" | "UNDERPOWERED";
  required: number;
  prospective: ChallengerStats;
  seen_period_descriptive: ChallengerStats;
}

export type PositionState = "PENDING_ENTRY" | "OPEN" | "EXITED";

export interface UsPosition {
  signal_date: string;
  ticker: string;
  exit_due: string;
  state: PositionState;
  reason?: "TP" | "SL" | "TP_GAP" | "SL_GAP" | "TIME";
  ref_close?: number | null;
  ref_date?: string | null;
  entry?: number;
  exit?: number;
  exit_date?: string;
  last_close?: number;
  last_date?: string;
  return?: number;
  days_held?: number;
  tp_price?: number;
  sl_price?: number;
}

export interface TodayData {
  us: {
    market_date: string | null;
    known_at: string | null;
    latest_bar: string | null;
    rule: { take_profit: number; stop_loss: number; hold_days: number; max_gap_open: number };
    slots: number;
    picks: UsPosition[];
    cash: { rank: number; ticker: string; filter_reason: string | null }[];
    positions: UsPosition[];
    verdict: Verdict | undefined;
  };
  kr: {
    etf: {
      action: "REBALANCE" | "BAND_BREACHED" | "HOLD";
      next_check_date: string | null;
      band_pp: number | null;
      max_abs_drift_pp: number | null;
      nav_date: string | null;
      legs: { code: string; name: string; close: number; target_weight: number; weight: number; drift_pp: number }[];
      last_action: { session_date: string; decision: string; reason: string } | null;
      verdict: Verdict | undefined;
      return_since_start_pct: number | null;
    };
    screening: { investor: string; date: string; matches: number; data_ok?: boolean; top: { code: string; name: string; streak_days: number }[] }[];
    pre_breakout_verdict: Verdict | undefined;
  };
}

export interface NewsItem { title: string; link: string; source: string; published: string | null }
export interface IndexRow { name: string; last: number | null; date: string | null; r1: number | null; r5: number | null; r20: number | null }
export interface SectorRow { symbol: string; name: string; r1: number | null; r5: number | null; r20: number; tier: "strong" | "mid" | "weak" }
export interface Channel {
  window: number; trend_20d: number; r2: number; z: number;
  mid: number; lower1: number; upper1: number; lower2: number; upper2: number;
  zone: { key: string; label: string };
  series: { date: string; close: number; mid: number; lo: number; hi: number }[];
}
export interface BriefCandidate {
  ticker?: string; code?: string; name?: string; rank?: number; flows?: string[]; streak?: number;
  model_score: number; sector_etf: string | null; sector_name: string | null; sector?: string | null;
  selected?: boolean; filter_reason?: string | null;
  last: number | null; r5: number | null; r20: number | null;
  checks: { sector_strong: boolean; relative_strength: boolean; in_trade_zone: boolean };
  composite: number; channel: Channel | null; news: NewsItem[];
  plan?: BuyPlan;
}
export interface BuyPlan {
  kind: "champion" | "channel" | "none";
  reason?: string; status?: "now" | "wait";
  buy1?: number; buy2?: number | null; stop?: number; target?: number;
  stop_pct?: number; target_pct?: number; rr?: number | null; hold_days?: number | null;
}
export interface ChampionTrack { n: number; net_mean: number; win_rate: number; excess_spy_mean: number; since: string | null }
export interface MarketBrief {
  price_date: string | null; market_date?: string | null; regime?: string | null;
  indices: IndexRow[]; sectors: SectorRow[]; story: string[]; candidates: BriefCandidate[]; market_news: NewsItem[];
  track?: ChampionTrack | null;
}
export interface AiMarket {
  headline: string; flow: string[]; news_read: string[]; signal_fit: string[]; risks: string[];
  watch: { name: string; why: string; caution: string }[];
}
export interface AiBrief { generated_at: string; model: string; us: AiMarket | null; kr: AiMarket | null }
export interface Briefing { generated_at: string; errors: string[]; us: MarketBrief | null; kr: MarketBrief | null; ai: AiBrief | null }
