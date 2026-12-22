"""Build the market briefing: market tone -> sector strength -> how the signals line up ->
composite ranking -> regression channel 'trade zone' -> headlines.

Runs on a timer (network: Naver chart API for KRX prices, public RSS for news) and writes
one JSON file the read-only API serves. Stdlib only. Nothing here feeds any strategy; the
composite score and the regression zone are descriptive and are labelled as unvalidated.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from typing import Any

from ..config import settings
from ..sources import kr
from ..util import now_kst, read_csv, read_json, to_float

UA = {"User-Agent": "Mozilla/5.0 (quant-dashboard briefing)"}
WINDOW = 60

US_SECTORS = {
    "XLK": "기술", "SOXX": "반도체", "SMH": "반도체(SMH)", "XLC": "커뮤니케이션", "XLY": "경기소비재",
    "XLF": "금융", "XLI": "산업재", "XLE": "에너지", "XLV": "헬스케어", "XLP": "필수소비재",
    "XLU": "유틸리티", "XLB": "소재", "XLRE": "리츠", "URA": "우라늄",
}
US_INDEX = {"SPY": "S&P500", "QQQ": "나스닥100", "IWM": "러셀2000"}
KR_SECTORS = {
    "091160": "반도체", "139260": "IT", "091180": "자동차", "466920": "조선", "449450": "방산",
    "305540": "2차전지", "244580": "바이오", "143860": "헬스케어", "117460": "에너지화학",
    "117680": "철강", "117700": "건설", "091170": "은행", "102970": "증권", "140700": "보험",
    "266360": "K콘텐츠", "228790": "화장품",
}
KR_SECTOR_OF = {  # KRX sector (sector_map) -> sector ETF above
    "전기·전자": "091160", "IT 서비스": "139260", "운송장비·부품": "091180", "제약": "244580",
    "의료·정밀기기": "143860", "화학": "117460", "금속": "117680", "건설": "117700", "금융": "091170",
    "기타금융": "091170", "은행": "091170", "증권": "102970", "보험": "140700", "오락·문화": "266360",
}


# ---------------------------------------------------------------- data access
def _get(url: str, timeout: float = 10) -> bytes | None:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return r.read()
    except Exception:  # noqa: BLE001 - one bad source must not sink the briefing
        return None


def naver_bars(symbol: str, count: int = 130) -> list[dict[str, Any]]:
    raw = _get(f"https://fchart.stock.naver.com/sise.nhn?symbol={symbol}&timeframe=day&count={count}&requestType=0")
    if not raw:
        return []
    text = raw.decode("euc-kr", errors="replace")
    name = re.search(r'name="([^"]+)"', text)
    bars = []
    for m in re.finditer(r'data="(\d{8})\|([\d.]+)\|([\d.]+)\|([\d.]+)\|([\d.]+)\|', text):
        d = m.group(1)
        bars.append({"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", "close": float(m.group(5))})
    if bars and name:
        bars[-1]["name"] = name.group(1)
    return bars


def us_bars(ticker: str) -> list[dict[str, Any]]:
    path = settings.phoenix_root / "data" / f"{ticker.replace('^', 'IDX_')}.csv"
    out = []
    for r in read_csv(path)[-200:]:
        c = to_float(r.get("Close"))
        if c and r.get("Date"):
            out.append({"date": r["Date"][:10], "close": c})
    return out


def rss(url: str, limit: int = 5) -> list[dict[str, Any]]:
    raw = _get(url)
    if not raw:
        return []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return []
    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        if not title or not link.startswith(("https://", "http://")):
            continue
        src = (it.findtext("source") or "").strip()
        if not src and " - " in title:
            title, src = title.rsplit(" - ", 1)
        try:
            ts = parsedate_to_datetime(it.findtext("pubDate") or "").isoformat()
        except (TypeError, ValueError):
            ts = None
        items.append({"title": title, "link": link, "source": src, "published": ts})
        if len(items) >= limit:
            break
    return items


def google_news(query: str, limit: int = 3) -> list[dict[str, Any]]:
    q = urllib.parse.quote(query)
    return rss(f"https://news.google.com/rss/search?q={q}+when:7d&hl=ko&gl=KR&ceid=KR:ko", limit)


# ---------------------------------------------------------------- analytics
def ret(bars: list[dict[str, Any]], n: int) -> float | None:
    if len(bars) <= n:
        return None
    return bars[-1]["close"] / bars[-1 - n]["close"] - 1


def channel(bars: list[dict[str, Any]], window: int = WINDOW) -> dict[str, Any] | None:
    """OLS of ln(close) on time over the last `window` bars, with residual-sigma bands."""
    pts = bars[-window:]
    n = len(pts)
    if n < 30:
        return None
    ys = [math.log(p["close"]) for p in pts]
    xm, ym = (n - 1) / 2, sum(ys) / n
    sxx = sum((i - xm) ** 2 for i in range(n))
    slope = sum((i - xm) * (y - ym) for i, y in enumerate(ys)) / sxx
    icpt = ym - slope * xm
    resid = [y - (icpt + slope * i) for i, y in enumerate(ys)]
    sigma = math.sqrt(sum(r * r for r in resid) / (n - 2))
    mid = icpt + slope * (n - 1)
    z = resid[-1] / sigma if sigma > 0 else 0.0
    ss_tot = sum((y - ym) ** 2 for y in ys)
    r2 = 1 - sum(r * r for r in resid) / ss_tot if ss_tot > 0 else 0.0
    return {
        "window": n,
        "trend_20d": math.exp(slope * 20) - 1,
        "r2": r2,
        "z": z,
        "mid": math.exp(mid),
        "lower1": math.exp(mid - sigma),
        "upper1": math.exp(mid + sigma),
        "lower2": math.exp(mid - 2 * sigma),
        "upper2": math.exp(mid + 2 * sigma),
        "zone": zone(z, slope),
        "series": [
            {"date": p["date"], "close": round(p["close"], 4),
             "mid": round(math.exp(icpt + slope * i), 4),
             "lo": round(math.exp(icpt + slope * i - sigma), 4),
             "hi": round(math.exp(icpt + slope * i + sigma), 4)}
            for i, p in enumerate(pts)
        ],
    }


def zone(z: float, slope: float) -> dict[str, str]:
    if slope <= 0:
        if z > 1:
            return {"key": "downtrend_bounce", "label": "하락 추세 중 급반등 · 추격 주의"}
        return {"key": "downtrend", "label": "하락 추세 · 매수 보류"}
    if z > 2:
        return {"key": "overheated", "label": "과열 (+2σ 위)"}
    if z > 1:
        return {"key": "extended", "label": "상단 근접 · 추격 주의"}
    if z >= -1:
        return {"key": "normal", "label": "정상 범위 · 매매 가능선 안"}
    if z >= -2:
        return {"key": "pullback", "label": "눌림 구간 · 관심"}
    return {"key": "broken", "label": "채널 이탈 (-2σ 아래)"}


def plan(last: float | None, ch: dict[str, Any] | None, rule: dict[str, Any] | None = None) -> dict[str, Any]:
    """Concrete buy plan for one candidate.

    rule given (a stock the US champion actually bought): the validated execution contract -
    buy at the next regular open, fixed take-profit / stop-loss, max hold. Prices are estimated
    from the last close.
    Otherwise a technical plan from the regression channel (NOT validated): first buy at
    min(last, regression line), add at -1 sigma, stop below -2 sigma, target +1 sigma.
    """
    if last is None or last <= 0:
        return {"kind": "none", "reason": "가격 데이터 없음"}
    if rule:
        tp, sl = float(rule.get("take_profit") or 0.08), float(rule.get("stop_loss") or 0.04)
        return {
            "kind": "champion", "status": "now", "buy1": last, "buy2": None,
            "stop": last * (1 - sl), "target": last * (1 + tp), "stop_pct": -sl, "target_pct": tp,
            "rr": tp / sl if sl else None, "hold_days": rule.get("hold_days", 7),
        }
    if not ch:
        return {"kind": "none", "reason": "가격 데이터 부족"}
    key = ch["zone"]["key"]
    if key.startswith("downtrend"):
        return {"kind": "none", "reason": "하락 추세 · 매수 보류"}
    if key == "broken":
        return {"kind": "none", "reason": "채널 이탈 · 반등 확인 전 보류"}
    buy1 = min(last, ch["mid"])
    buy2, stop, target = ch["lower1"], ch["lower2"] * 0.99, ch["upper1"]
    target_pct, stop_pct = target / buy1 - 1, stop / buy1 - 1
    return {
        "kind": "channel", "status": "now" if last <= ch["mid"] * 1.005 else "wait",
        "buy1": buy1, "buy2": buy2 if buy2 < buy1 else None, "stop": stop, "target": target,
        "stop_pct": stop_pct, "target_pct": target_pct,
        "rr": target_pct / -stop_pct if stop_pct < 0 else None, "hold_days": None,
    }


def champion_track(fwd: dict[str, Any]) -> dict[str, Any] | None:
    """What actually happened to the champion's picks so far (prospective, net of costs)."""
    t = fwd.get("trade_level") or {}
    net, ex = t.get("net_return") or {}, t.get("excess_vs_spy") or {}
    if not net.get("n"):
        return None
    return {"n": net.get("n"), "net_mean": net.get("mean"), "win_rate": net.get("hit_rate"),
            "excess_spy_mean": ex.get("mean"), "since": min((d.get("signal_date") for d in fwd.get("dates") or [] if d.get("signal_date")), default=None)}


def composite(model_score: float, checks: list[bool]) -> int:
    return round(0.6 * max(0.0, min(model_score, 100.0)) + 40 * sum(checks) / len(checks))


def _sector_table(bars_by: dict[str, list[dict[str, Any]]], names: dict[str, str]) -> list[dict[str, Any]]:
    rows = [
        {"symbol": s, "name": names[s], "r1": ret(b, 1), "r5": ret(b, 5), "r20": ret(b, 20)}
        for s, b in bars_by.items() if b
    ]
    rows = [r for r in rows if r["r20"] is not None]
    rows.sort(key=lambda r: -r["r20"])
    for i, r in enumerate(rows):
        r["tier"] = "strong" if i < len(rows) / 3 else ("weak" if i >= 2 * len(rows) / 3 else "mid")
    return rows


def _index_row(name: str, bars: list[dict[str, Any]]) -> dict[str, Any]:
    return {"name": name, "last": bars[-1]["close"] if bars else None, "date": bars[-1]["date"] if bars else None,
            "r1": ret(bars, 1), "r5": ret(bars, 5), "r20": ret(bars, 20)}


def _pct(x: float | None) -> str:
    return "–" if x is None else f"{x * 100:+.1f}%"


# ---------------------------------------------------------------- US
def build_us() -> dict[str, Any]:
    idx = {t: us_bars(t) for t in US_INDEX}
    vix = us_bars("^VIX")
    sectors = _sector_table({t: us_bars(t) for t in US_SECTORS}, US_SECTORS)
    tier = {r["symbol"]: r["tier"] for r in sectors}
    spy20 = ret(idx["SPY"], 20)

    uni_files = sorted((settings.phoenix_root / "data/research/phoenix_champion_paper_universe").glob("????-??-??.json"))
    market_date = uni_files[-1].stem if uni_files else None
    signal = read_json(settings.phoenix_root / f"data/research/champion_forward_signals/{market_date}.json") or {}
    selected = {str(t).upper() for t in (read_json(uni_files[-1]) or {}).get("tickers", [])} if uni_files else set()
    filt = {s.get("ticker"): (s.get("preopen_filter") or {}).get("filter_reason") for s in signal.get("selected_slots") or []}
    ranking = (signal.get("full_ranking") or [])[:12]
    rule = signal.get("execution_contract") or {}
    fwd = read_json(settings.champion_forward) or {}

    cands = []
    for r in ranking:
        t = str(r.get("ticker", "")).upper()
        bars = us_bars(t)
        ch = channel(bars)
        r20 = ret(bars, 20)
        checks = {
            "sector_strong": tier.get(r.get("sector_etf")) == "strong",
            "relative_strength": r20 is not None and spy20 is not None and r20 > spy20,
            "in_trade_zone": bool(ch and ch["zone"]["key"] in ("normal", "pullback")),
        }
        score = to_float(r.get("final_rank_score")) or 0.0
        cands.append({
            "ticker": t, "rank": r.get("rank"), "model_score": score, "sector_etf": r.get("sector_etf"),
            "sector_name": US_SECTORS.get(r.get("sector_etf") or "", r.get("sector_etf")),
            "selected": t in selected, "filter_reason": filt.get(t),
            "last": bars[-1]["close"] if bars else None, "r5": ret(bars, 5), "r20": r20,
            "checks": checks, "composite": composite(score, list(checks.values())), "channel": ch,
            "plan": plan(bars[-1]["close"] if bars else None, ch, rule if t in selected else None),
        })
    cands.sort(key=lambda c: -c["composite"])

    with ThreadPoolExecutor(8) as ex:
        news_by = dict(zip([c["ticker"] for c in cands[:6]], ex.map(
            lambda t: rss(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={t}&region=US&lang=en-US", 3),
            [c["ticker"] for c in cands[:6]],
        ), strict=False))
        market_news = ex.submit(rss, "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114", 6).result()
    for c in cands:
        c["news"] = news_by.get(c["ticker"], [])

    vix_last = vix[-1]["close"] if vix else None
    strong = [r for r in sectors if r["tier"] == "strong"]
    weak = [r for r in sectors if r["tier"] == "weak"]
    aligned = sum(1 for c in cands[:10] if c["checks"]["sector_strong"])
    passing = [c["ticker"] for c in cands if c["selected"]]
    story = [
        f"S&P500 5일 {_pct(ret(idx['SPY'], 5))}, 20일 {_pct(spy20)} · 나스닥100 20일 {_pct(ret(idx['QQQ'], 20))} · "
        f"VIX {vix_last:.1f}" + (" (불안)" if vix_last and vix_last >= 22 else " (안정)" if vix_last and vix_last < 16 else "") if vix_last else
        f"S&P500 5일 {_pct(ret(idx['SPY'], 5))}, 20일 {_pct(spy20)}",
        "최근 20일 강한 업종: " + ", ".join(f"{r['name']} {_pct(r['r20'])}" for r in strong[:4])
        + " / 약한 업종: " + ", ".join(f"{r['name']} {_pct(r['r20'])}" for r in weak[-3:]),
        f"챔피언 모델이 보는 국면은 '{ranking[0].get('regime') if ranking else '–'}'. "
        f"상위 10개 중 {aligned}개가 강한 업종에 속해 시황과 {'잘 맞습니다' if aligned >= 6 else '일부만 맞습니다' if aligned >= 3 else '엇갈립니다'}.",
        f"오늘({market_date}) 챔피언의 실제 매수 종목은 {', '.join(passing) if passing else '없음 (전부 현금)'}입니다. 아래 종합 순위는 참고용입니다.",
    ]
    return {
        "market_date": market_date, "price_date": idx["SPY"][-1]["date"] if idx["SPY"] else None,
        "indices": [_index_row(n, idx[t]) for t, n in US_INDEX.items()] + ([_index_row("VIX", vix)] if vix else []),
        "sectors": sectors, "story": story, "candidates": cands, "market_news": market_news,
        "regime": ranking[0].get("regime") if ranking else None,
        "track": champion_track(fwd),
    }


# ---------------------------------------------------------------- KR
def _kr_sector_map() -> dict[str, str]:
    import csv
    import gzip

    files = sorted((settings.stock_root / "cache/krx_sector").glob("sector_map_*.csv.gz"))
    if not files:
        return {}
    with gzip.open(files[-1], "rt", encoding="utf-8") as f:
        return {r["code"]: r["sector"] for r in csv.DictReader(f)}


def build_kr() -> dict[str, Any]:
    with ThreadPoolExecutor(8) as ex:
        kospi_f, kosdaq_f = ex.submit(naver_bars, "KOSPI"), ex.submit(naver_bars, "KOSDAQ")
        sector_bars = dict(zip(KR_SECTORS, ex.map(naver_bars, KR_SECTORS), strict=False))
        kospi, kosdaq = kospi_f.result(), kosdaq_f.result()
    sectors = _sector_table(sector_bars, KR_SECTORS)
    tier = {r["symbol"]: r["tier"] for r in sectors}
    k20 = ret(kospi, 20)
    sector_of = _kr_sector_map()

    screen = kr.screening().get("investors", [])
    flows = {s["investor"]: (s["matches"] if s.get("data_ok", True) else None) for s in screen}
    picks: dict[str, dict[str, Any]] = {}
    for s in screen:
        for t in s["top"][:6]:
            p = picks.setdefault(t["code"], {"code": t["code"], "name": t["name"], "flows": [], "streak": 0})
            p["flows"].append(f"{s['investor']} {t['streak_days']}일")
            p["streak"] = max(p["streak"], t["streak_days"])
    with ThreadPoolExecutor(8) as ex:
        bars_by = dict(zip(picks, ex.map(naver_bars, picks), strict=False))
        news_by = dict(zip(picks, ex.map(lambda c: google_news(f'"{picks[c]["name"]}" 주가'), picks), strict=False))
        market_news = ex.submit(rss, "https://www.hankyung.com/feed/finance", 6).result()

    cands = []
    for code, p in picks.items():
        bars = bars_by.get(code) or []
        ch = channel(bars)
        r20 = ret(bars, 20)
        etf = KR_SECTOR_OF.get(sector_of.get(code, ""))
        checks = {
            "sector_strong": tier.get(etf or "") == "strong",
            "relative_strength": r20 is not None and k20 is not None and r20 > k20,
            "in_trade_zone": bool(ch and ch["zone"]["key"] in ("normal", "pullback")),
        }
        flow_score = min(p["streak"], 20) / 20 * 100
        cands.append({
            **p, "sector": sector_of.get(code), "sector_etf": etf, "sector_name": KR_SECTORS.get(etf or ""),
            "last": bars[-1]["close"] if bars else None, "r5": ret(bars, 5), "r20": r20,
            "model_score": flow_score, "checks": checks, "composite": composite(flow_score, list(checks.values())),
            "channel": ch, "news": news_by.get(code, []),
            "plan": plan(bars[-1]["close"] if bars else None, ch),
        })
    cands.sort(key=lambda c: -c["composite"])

    strong = [r for r in sectors if r["tier"] == "strong"]
    weak = [r for r in sectors if r["tier"] == "weak"]
    aligned = sum(1 for c in cands if c["checks"]["sector_strong"])
    story = [
        f"코스피 5일 {_pct(ret(kospi, 5))}, 20일 {_pct(k20)} · 코스닥 20일 {_pct(ret(kosdaq, 20))}",
        "최근 20일 강한 업종: " + ", ".join(f"{r['name']} {_pct(r['r20'])}" for r in strong[:4])
        + " / 약한 업종: " + ", ".join(f"{r['name']} {_pct(r['r20'])}" for r in weak[-3:]),
        "수급 신호(연속 순매수 종목 수): "
        + ", ".join(f"{k} {v}개" if v is not None else f"{k} 조회 실패" for k, v in flows.items())
        + (" · 외국인은 연속 매수 종목이 없어 매도 우위" if flows.get("외국인") == 0 else "")
        + (" · 조회 실패한 수급은 판단에서 제외하세요" if None in flows.values() else ""),
        f"수급 상위 {len(cands)}종목 중 {aligned}개가 강한 업종에 속합니다. 한국은 검증된 종목 매수 모델이 없어 이 목록은 관심 종목 참고용입니다.",
    ]
    return {
        "price_date": kospi[-1]["date"] if kospi else None,
        "indices": [_index_row("코스피", kospi), _index_row("코스닥", kosdaq)],
        "sectors": sectors, "story": story, "candidates": cands, "market_news": market_news,
        "track": None,
    }


def build() -> dict[str, Any]:
    out: dict[str, Any] = {"generated_at": now_kst().isoformat(timespec="seconds"), "errors": []}
    for key, fn in (("us", build_us), ("kr", build_kr)):
        try:
            out[key] = fn()
        except Exception as exc:  # noqa: BLE001 - keep the other market's briefing
            out[key] = None
            out["errors"].append(f"{key}: {type(exc).__name__}: {exc}")
    return out


def main() -> int:
    data = build()
    path = settings.briefing_path
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".briefing.")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)
    print(json.dumps({"written": str(path), "errors": data["errors"]}, ensure_ascii=False))
    return 1 if data["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
