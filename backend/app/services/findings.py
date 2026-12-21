"""Turns raw source state into (a) findings the owner should act on and (b) one row per
strategy/hypothesis with a validation verdict. Rules live here, not in the UI, so the
same judgement can later feed Telegram or another client."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from ..sources import kr, systemd, us
from ..util import now_kst

SEVERITY_ORDER = {"critical": 0, "serious": 1, "warning": 2, "info": 3}

# Verdicts shown next to every strategy. Only PASSED may ever be acted on with money.
PASSED, ACCUMULATING, FAILED, REJECTED, NO_EDGE = "passed", "accumulating", "failed", "rejected", "no_edge"


def _f(x: float | None, pct: bool = True, digits: int = 2) -> str:
    if x is None:
        return "-"
    return f"{x * 100:+.{digits}f}%" if pct else f"{x:.{digits}f}"


def _days_since(iso: str | None) -> int | None:
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(iso[:10]).date()
    except ValueError:
        return None
    return (now_kst().date() - d).days


def build() -> dict[str, Any]:
    units = systemd.units()
    champ = us.champion_forward()
    align = us.alignment()
    collector = us.collector()
    shadow = us.shadow_portfolio()
    h10 = us.h10()
    etf = kr.etf_shadow()
    paper = kr.pre_breakout_paper()
    surge = kr.surge_gate()
    h7 = kr.h7()
    prog = us.progress()

    findings: list[dict[str, Any]] = []

    def add(severity: str, market: str, title: str, detail: str, action: str | None = None, key: str = "") -> None:
        findings.append(
            {"id": key or title, "severity": severity, "market": market, "title": title, "detail": detail, "action": action}
        )

    # --- operations ---
    for u in units:
        if u["health"] == "failed":
            add("serious", "ops", f"{u['unit']} 실패", f"result={u['result']} exit={u['exit_status']} 마지막 종료 {u['last_exit']}",
                "journalctl --user -u " + u["unit"], key="unit:" + u["unit"])
    if collector.get("status") == "DEGRADED":
        m = collector.get("metrics") or {}
        add("warning", "us", "미국 Toss 수집기 DEGRADED 고정",
            f"bar conflict {m.get('bar_conflicts')}건이 sticky라 상태가 영구 DEGRADED. "
            f"수집 자체는 진행 중(최근 관측 {m.get('latest_run_age_seconds') and round(m['latest_run_age_seconds'])}초 전). "
            "이 상태로는 진짜 장애가 나도 구분이 안 됨.",
            "conflict 원인 정리 후 sticky 플래그 해제 기준 정하기", key="collector")

    # --- US ---
    champion_telegram = systemd.unit_enabled("phoenix-champion-telegram.timer")
    if align.get("status") == "FAIL" and champion_telegram:
        add("info", "us", "미국 데일리 텔레그램 = 챔피언 픽 (레거시 랭킹 대체됨)",
            "매일 장 전(뉴욕 08:15)에 포워드 검증 중인 챔피언의 픽이 그대로 발송됨. "
            "단, 텔레그램 봇의 /top 명령은 여전히 레거시 설정(" + ", ".join(align.get("blocking_mismatches") or []) + ")으로 계산됨.",
            "/top 결과는 검증된 픽이 아님", key="alignment")
    elif align.get("status") == "FAIL":
        add("serious", "us", "텔레그램 21:00 미국 랭킹 ≠ 검증 중인 챔피언",
            "포워드 검증은 고정 챔피언 픽을 채점하지만, 매일 받는 랭킹은 다른 모델 파일·XGB 가중치 0.3·실행 필터 미적용으로 생성됨. "
            "불일치: " + ", ".join(align.get("blocking_mismatches") or []),
            "랭킹을 투자 판단에 쓰지 말 것. 챔피언 설정으로 정렬하거나 랭킹에 '미검증' 표기", key="alignment")
    no = champ["non_overlapping"]
    tl = champ["trade_level"]
    pn, ex = no.get("portfolio_net") or {}, no.get("excess_vs_spy") or {}
    net = tl.get("net_return") or {}
    cash_w = (champ.get("counts") or {}).get("cash_weight")
    if pn.get("mean") is not None and pn["mean"] < 0:
        add("serious", "us", "미국 챔피언: 절대수익은 마이너스",
            f"7일 창(비중첩 {int(pn['n'] or 0)}회) 평균 {_f(pn['mean'])}, 종목 단위 순수익 평균 {_f(net.get('mean'))} "
            f"(t={_f(net.get('t_stat'), pct=False)}, {int(net.get('n') or 0)}건). SPY 대비 +는 슬롯의 {_f(cash_w, digits=0)}가 현금이라 "
            "하락장에서 덜 잃은 효과가 큼 — 종목 선택 능력의 증거가 아님.",
            "현금 비중을 뺀 '투자된 슬롯만'의 초과수익(active excess)으로 판단", key="champ_abs")
    if ex.get("t_stat") is not None and abs(ex["t_stat"]) < 2:
        add("info", "us", "미국 챔피언: SPY 대비 초과수익은 아직 우연과 구분 안 됨",
            f"비중첩 {int(ex['n'] or 0)}회, 평균 {_f(ex['mean'])}, 적중 {_f(ex['hit_rate'], digits=0)}, t={_f(ex['t_stat'], pct=False)}",
            key="champ_t")
    if shadow.get("ledger"):
        lg = shadow["ledger"]
        add("info", "us", "미국 섀도 포트폴리오 V2: 표본 부족",
            f"{round(lg.get('observed_days') or 0)}일 동안 체결 {lg.get('closed_positions')}건(거부 {lg.get('signals', {}).get('REJECTED')}건, "
            f"호가 거부율 {_f(lg.get('execution_quote_rejection_rate'), digits=0)}). 이 속도로는 판단까지 수년.",
            key="shadow")

    # --- KR ---
    if surge.get("status") == "REJECTED":
        days = _days_since(surge.get("created_at_kst"))
        metrics = surge.get("metrics") or {}
        stats = f"검증 적중률 {_f(metrics.get('win_rate'), digits=0)}, 3일 평균 {_f(metrics.get('avg_return_3d'))}."
        if systemd.active_cron_lines("surge_daily.py"):
            add("warning", "kr", f"급등 모델: {days}일째 추천 중단",
                stats + " 그런데 21:00 학습·07:00 '추천 중단' 알림 크론이 아직 돌고 있음.",
                "모델 은퇴 결정 → 21:00 학습·07:00 알림 크론 정리", key="surge")
        else:
            add("info", "kr", "급등 모델: 은퇴(기각)",
                stats + " 학습·알림 크론은 꺼져 있음. 재개하려면 새 사전등록 가설과 OOS 게이트 통과가 필요.", key="surge")
    g = paper.get("gate")
    if g and not g["passed"]:
        add("warning", "kr", "한국 pre-breakout 페이퍼: 승격 게이트 미통과",
            f"{g['sample_size']}건, 승률 {_f(g['win_rate'], digits=0)}, PF {_f(g['profit_factor'], pct=False)}, "
            f"MDD {g['max_drawdown_pct']:.1f}%, 수익 월 비율 {_f(g['positive_month_rate'], digits=0)}. 실패 사유: {', '.join(g['fail_reasons'])}",
            key="paper")

    inception = etf.get("inception_date")
    if inception:
        due = date.fromisoformat(inception) + timedelta(days=91)
        left = (due - now_kst().date()).days
        add("info", "kr", "ETF 50/50 섀도: 3개월 관찰 " + ("완료" if left <= 0 else f"D-{left} ({due})"),
            f"수익률 {etf.get('return_since_start_pct'):+.2f}% (시장 하락: KODEX200·S&P500 동반 약세). "
            "전략 자체는 '시장 노출'이라 수익률보다 리밸런싱이 규칙대로 돌았는지가 검증 대상. 계좌 유형(ISA/연금) 미정.",
            "실전 전환 여부·계좌 유형 결정", key="etf")

    dp = (h7.get("data_progress") or {})
    if dp.get("remaining_sessions") is not None:
        add("info", "kr", f"H7 최소 표본까지 {dp['remaining_sessions']}세션",
            f"{dp.get('active_complete_sessions')}/{dp.get('required_sessions')} 세션. 도달 시 사전등록된 평가를 한 번만 실행해야 함(재채굴 금지).",
            key="h7")
    hp = h10.get("progress") or {}
    if hp:
        add("info", "us", f"H10 최소 표본 예상일 {hp.get('projected_minimum_date_if_no_outages')}",
            f"{hp.get('eligible_sessions')}/{hp.get('eligible_sessions_required')} 세션.", key="h10")

    findings.sort(key=lambda f: SEVERITY_ORDER[f["severity"]])

    # --- validation board ---
    board = [
        {
            "id": "us_champion_7d", "market": "us", "name": "미국 챔피언 7일 포워드",
            "since": "2026-08-03", "evidence": "전향적(prospective)",
            "progress": {"n": int(ex.get("n") or 0), "unit": "비중첩 7일 창"},
            "headline": f"SPY 대비 {_f(ex.get('mean'))} / 창", "abs": f"절대 {_f(pn.get('mean'))} / 창",
            "verdict": NO_EDGE if (ex.get("t_stat") or 0) < 2 else PASSED,
            "note": None if champion_telegram or align.get("status") != "FAIL" else "랭킹 텔레그램과 설정 불일치",
        },
        {
            "id": "us_shadow_v2", "market": "us", "name": "미국 섀도 포트폴리오 V2",
            "since": shadow.get("prospective_start"), "evidence": "전향적",
            "progress": {"n": (shadow.get("ledger") or {}).get("closed_positions"), "unit": "체결"},
            "headline": f"평균 {_f((shadow.get('ledger') or {}).get('mean_net_return'))} / 건", "abs": None,
            "verdict": ACCUMULATING, "note": None,
        },
        {
            "id": "h10", "market": "us", "name": "H10 프리마켓 갭 ETF",
            "since": "2026-09-28", "evidence": "사전등록·전향적",
            "progress": {"n": hp.get("eligible_sessions"), "of": hp.get("eligible_sessions_required"), "unit": "세션"},
            "headline": f"예상 도달 {hp.get('projected_minimum_date_if_no_outages')}", "abs": None,
            "verdict": ACCUMULATING, "note": None,
        },
        {
            "id": "h7", "market": "kr", "name": "H7 오후 상대압축 확장",
            "since": dp.get("first_active_session") and f"{dp['first_active_session'][:4]}-{dp['first_active_session'][4:6]}-{dp['first_active_session'][6:]}",
            "evidence": "사전등록·전향적",
            "progress": {"n": dp.get("active_complete_sessions"), "of": dp.get("required_sessions"), "unit": "세션"},
            "headline": f"남은 {dp.get('remaining_sessions')}세션", "abs": None,
            "verdict": ACCUMULATING, "note": f"최종 홀드아웃 {dp.get('untouched_final_holdout_sessions')}세션 봉인",
        },
        {
            "id": "kr_pre_breakout", "market": "kr", "name": "한국 pre-breakout 페이퍼",
            "since": paper["trades"][0]["entry_date"] if paper.get("trades") else None, "evidence": "페이퍼",
            "progress": {"n": g["sample_size"] if g else 0, "unit": "거래"},
            "headline": f"평균 {g['avg_net_return_pct']:+.2f}% / 건" if g else "-",
            "abs": f"누적 {g['total_pnl_krw']:,.0f}원" if g else None,
            "verdict": PASSED if g and g["passed"] else FAILED, "note": None,
        },
        {
            "id": "kr_etf_5050", "market": "kr", "name": "ETF 50/50 리밸런서 섀도",
            "since": inception, "evidence": "섀도(실시간 장부)",
            "progress": {"n": _days_since(inception), "of": 91, "unit": "일"},
            "headline": f"{etf.get('return_since_start_pct') or 0:+.2f}%", "abs": f"NAV {etf.get('nav_krw') or 0:,.0f}원",
            "verdict": ACCUMULATING if (_days_since(inception) or 0) < 91 else PASSED,
            "note": "운용 검증용(알파 전략 아님)",
        },
        {
            "id": "kr_surge", "market": "kr", "name": "한국 급등 예측 모델",
            "since": "2026-08-17", "evidence": "OOS 게이트",
            "progress": {"n": (surge.get("metrics") or {}).get("sample_size"), "unit": "검증 표본"},
            "headline": f"적중 {_f((surge.get('metrics') or {}).get('win_rate'), digits=0)}", "abs": None,
            "verdict": REJECTED, "note": "추천 중단 중",
        },
    ]

    ch = us.challengers()
    for arm, a in (ch.get("arms") or {}).items():
        pr = a.get("prospective") or {}
        status = a.get("status")
        board.append({
            "id": f"challenger_{arm}", "market": "us", "name": f"챌린저: {a.get('label', arm)}",
            "since": ch.get("first_prospective_date"), "evidence": "사전등록·전향적",
            "progress": {"n": pr.get("n"), "of": a.get("required"), "unit": "신호일"},
            "headline": "판정 전" if status == "ACCUMULATING" else status,
            "abs": None,
            "verdict": {"PASSED": PASSED, "REJECTED": REJECTED, "UNDERPOWERED": NO_EDGE}.get(status, ACCUMULATING),
            "note": "챔피언과 같은 픽, 운용 규칙만 다름",
        })

    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITY_ORDER}
    health = {h: sum(1 for u in units if u["health"] == h) for h in ("ok", "degraded", "failed", "disabled")}
    return {
        "generated_at": now_kst().isoformat(timespec="seconds"),
        "findings": findings,
        "finding_counts": counts,
        "validation": board,
        "unit_health": health,
        "r2_collection": prog.get("krx_r2_collection"),
        "safety": prog.get("safety"),
    }
