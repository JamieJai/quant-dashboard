import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useToday } from "../api/client";
import type { UsPosition, Verdict } from "../api/types";
import { Card, Loading, VerdictBadge } from "../components/ui";
import { krw, num, pct, shortDate, tone } from "../format";

function useStored(key: string, initial: number): [number, (v: number) => void] {
  const [v, setV] = useState<number>(() => Number(localStorage.getItem(key)) || initial);
  useEffect(() => localStorage.setItem(key, String(v)), [key, v]);
  return [v, setV];
}

const usd = (x: number | null | undefined, d = 2) => (x == null ? "–" : `$${num(x, d)}`);
const REASON: Record<string, string> = { TP: "익절", TP_GAP: "익절(갭)", SL: "손절", SL_GAP: "손절(갭)", TIME: "7일 만기" };
const FILTER: Record<string, string> = {
  filtered_by_adverse_numeric: "수치 필터",
  filtered_by_adverse_sector: "섹터 필터",
  filtered_by_adverse_regime: "국면 필터",
};

function StrategyNote({ v, what }: { v: Verdict | undefined; what: string }) {
  if (v === "passed") return <div className="callout good">✓ {what}: 전향 검증 통과. 정해진 금액 안에서 신호대로 실행해도 됩니다.</div>;
  if (v === "accumulating")
    return <div className="callout warn">◔ {what}: 아직 검증 중입니다. 신호는 그대로 따르되, 금액은 잃어도 괜찮은 수준으로 제한하세요.</div>;
  return (
    <div className="callout">
      ✕ {what}: 지금까지 전향 실적으로는 시장 대비 우위가 확인되지 않았습니다(<VerdictBadge v={v ?? "no_edge"} />). 관찰용이나 아주 작은 금액만 권합니다.
    </div>
  );
}

function todo(p: UsPosition, today: string | null): { text: string; cls: string } {
  if (p.state === "PENDING_ENTRY") return { text: "시가 매수", cls: "buy" };
  if (p.state === "EXITED") return { text: `청산됨 · ${REASON[p.reason ?? ""] ?? p.reason}`, cls: "" };
  if (today && p.exit_due <= today) return { text: "오늘 종가 매도", cls: "sell" };
  return { text: "보유 · 손절/익절 주문 유지", cls: "" };
}

export default function Today() {
  const { data, error, isLoading } = useToday();
  const [usdAmt, setUsd] = useStored("qd-usd-amount", 5000);
  const [krwAmt, setKrw] = useStored("qd-krw-amount", 10_000_000);
  if (isLoading || error || !data) return <Loading error={error} />;
  const { us, kr } = data;
  const perSlot = usdAmt / (us.slots || 5);
  const open = us.positions.filter((p) => p.state !== "EXITED");
  const closed = us.positions.filter((p) => p.state === "EXITED");
  const sellToday = open.filter((p) => us.market_date && p.exit_due <= us.market_date);
  const etf = kr.etf;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>오늘의 액션</h1>
          <div className="sub">
            미국 신호일 {us.market_date ?? "–"} · 가격은 {us.latest_bar ?? "–"} 종가 기준 · 실주문 기능 없음(직접 주문)
          </div>
        </div>
      </div>

      <div className="grid" style={{ gap: 16 }}>
        <Card title="한눈에">
          <div className="grid cols-3">
            <div>
              <div className="muted" style={{ fontSize: 12 }}>미국 · 신규 매수</div>
              <div style={{ fontSize: 22, fontWeight: 700 }}>{us.picks.length ? us.picks.map((p) => p.ticker).join(", ") : "없음 (전부 현금)"}</div>
            </div>
            <div>
              <div className="muted" style={{ fontSize: 12 }}>미국 · 오늘 종가 매도</div>
              <div style={{ fontSize: 22, fontWeight: 700 }}>{sellToday.length ? [...new Set(sellToday.map((p) => p.ticker))].join(", ") : "없음"}</div>
            </div>
            <div>
              <div className="muted" style={{ fontSize: 12 }}>한국 · ETF 50/50</div>
              <div style={{ fontSize: 22, fontWeight: 700 }}>
                {etf.action === "REBALANCE" ? "리밸런싱 실행" : `유지 · 다음 점검 ${shortDate(etf.next_check_date)}`}
              </div>
            </div>
          </div>
        </Card>

        <Card
          title="미국 · 챔피언 신규 매수"
          meta={<Link to="/us">상세 →</Link>}
          explain={`진입은 신호일 정규장 시가입니다. 시가가 전일 종가보다 ${pct(us.rule.max_gap_open, 0, false)} 넘게 높으면 건너뜁니다. 매수 후 손절 ${pct(-us.rule.stop_loss, 0)} / 익절 ${pct(us.rule.take_profit, 0)} 주문을 걸고, ${us.rule.hold_days}거래일째 종가에 남은 물량을 매도합니다. 빈 슬롯은 현금으로 둡니다.`}
        >
          <StrategyNote v={us.verdict} what="미국 챔피언" />
          <div className="money" style={{ marginBottom: 10 }}>
            미국 전략 투자금 <input type="number" min={0} step={100} value={usdAmt} onChange={(e) => setUsd(Number(e.target.value) || 0)} /> USD
            <span className="muted">→ 슬롯당 {usd(perSlot, 0)} ({us.slots}슬롯 균등)</span>
          </div>
          {us.picks.length === 0 ? (
            <div className="empty">오늘은 신규 매수 종목이 없습니다. {us.slots}개 슬롯 모두 현금으로 둡니다.</div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>종목</th><th className="r">기준가(전일 종가)</th><th className="r">예상 수량</th><th className="r">손절가≈</th><th className="r">익절가≈</th><th className="r">최대 손실≈</th><th>매도 예정일</th></tr>
                </thead>
                <tbody>
                  {us.picks.map((p) => {
                    const ref = p.entry ?? p.ref_close ?? null;
                    const qty = ref ? Math.floor(perSlot / ref) : 0;
                    return (
                      <tr key={p.ticker}>
                        <td><b>{p.ticker}</b> <span className="todo buy">{todo(p, us.market_date).text}</span></td>
                        <td className="r">{usd(ref)}</td>
                        <td className="r">{qty}주</td>
                        <td className="r">{usd(ref && ref * (1 - us.rule.stop_loss))}</td>
                        <td className="r">{usd(ref && ref * (1 + us.rule.take_profit))}</td>
                        <td className="r neg">{usd(ref && -qty * ref * us.rule.stop_loss, 0)}</td>
                        <td>{shortDate(p.exit_due)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>≈ 손절가와 익절가는 실제 시가가 정해지면 그 가격 기준으로 다시 계산하세요.</div>
            </div>
          )}
          {us.cash.length > 0 && (
            <div className="muted" style={{ fontSize: 12.5, marginTop: 8 }}>
              필터로 제외: {us.cash.map((c) => `${c.ticker}(${FILTER[c.filter_reason ?? ""] ?? c.filter_reason ?? "–"})`).join(" · ")}
            </div>
          )}
        </Card>

        <Card
          title="미국 · 보유 기간 안의 포지션"
          meta={`최근 ${open.length}건 보유 중 · ${closed.length}건 최근 청산`}
          explain="지난 신호대로 샀다면 지금 들고 있을 종목입니다. 같은 종목이 다른 날 다시 뽑히면 슬롯을 따로 셉니다. 수익률은 진입 시가 대비 마지막 종가 기준이며 비용은 빠져 있습니다."
        >
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>할 일</th><th>종목</th><th>신호일</th><th className="r">진입가</th><th className="r">현재/청산</th><th className="r">수익률</th><th className="r">손절가</th><th className="r">익절가</th><th>만기</th></tr>
              </thead>
              <tbody>
                {[...open, ...closed].map((p) => {
                  const t = todo(p, us.market_date);
                  return (
                    <tr key={`${p.signal_date}-${p.ticker}`} style={p.state === "EXITED" ? { opacity: 0.6 } : undefined}>
                      <td><span className={`todo ${t.cls}`}>{t.text}</span></td>
                      <td><b>{p.ticker}</b></td>
                      <td>{shortDate(p.signal_date)}</td>
                      <td className="r">{usd(p.entry)}</td>
                      <td className="r">{usd(p.state === "EXITED" ? p.exit : p.last_close)}</td>
                      <td className={`r ${tone(p.return)}`}>{pct(p.return)}</td>
                      <td className="r">{usd(p.sl_price)}</td>
                      <td className="r">{usd(p.tp_price)}</td>
                      <td>{p.state === "EXITED" ? `${shortDate(p.exit_date)} 청산` : `${shortDate(p.exit_due)} (${p.days_held}/${us.rule.hold_days}일)`}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>

        <div className="grid cols-2">
          <Card
            title="한국 · ETF 50/50 리밸런서"
            meta={<Link to="/kr">상세 →</Link>}
            explain={`KODEX 200과 TIGER 미국S&P500을 50:50으로 들고, 매달 첫 점검일에 비중이 ±${etf.band_pp ?? 5}%p 넘게 벌어졌을 때만 맞춥니다.`}
          >
            <StrategyNote v={etf.verdict} what="ETF 50/50" />
            <div className="money" style={{ marginBottom: 10 }}>
              ETF 투자금 <input type="number" min={0} step={100000} value={krwAmt} onChange={(e) => setKrw(Number(e.target.value) || 0)} /> 원
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>ETF</th><th className="r">종가</th><th className="r">목표 비중</th><th className="r">목표 수량</th><th className="r">섀도 현재 비중</th></tr>
                </thead>
                <tbody>
                  {etf.legs.map((l) => (
                    <tr key={l.code}>
                      <td><b>{l.name}</b> <span className="muted mono">{l.code}</span></td>
                      <td className="r">{krw(l.close)}</td>
                      <td className="r">{pct(l.target_weight, 0, false)}</td>
                      <td className="r">{Math.floor((krwAmt * l.target_weight) / l.close)}주</td>
                      <td className="r">{pct(l.weight, 1, false)} <span className="muted">({l.drift_pp > 0 ? "+" : ""}{l.drift_pp}%p)</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="muted" style={{ fontSize: 12.5, marginTop: 8 }}>
              {etf.action === "REBALANCE"
                ? "오늘 리밸런싱일입니다. 목표 수량에 맞춰 매매하세요."
                : etf.action === "BAND_BREACHED"
                  ? `비중이 밴드를 벗어났습니다. 다음 점검일(${etf.next_check_date})에 맞춥니다.`
                  : `할 일 없음. 최대 편차 ${etf.max_abs_drift_pp ?? "–"}%p (기준 ${etf.band_pp ?? 5}%p) · 다음 점검 ${etf.next_check_date ?? "–"}`}
            </div>
          </Card>

          <Card title="한국 · 수급 스크리닝 (참고용)" explain="연기금·금융투자의 연속 순매수 종목입니다(외국인은 KRX 조회 실패가 잦아 제외). 검증된 매수 신호가 아니라 관심 종목 목록입니다. pre-breakout 페이퍼 전략은 검증에 실패해 여기서는 다루지 않습니다.">
            <StrategyNote v={kr.pre_breakout_verdict} what="한국 개별종목 전략" />
            {kr.screening.map((s) => (
              <div key={s.investor} style={{ marginBottom: 8, fontSize: 13 }}>
                <b>{s.investor}</b> <span className="muted">{shortDate(s.date)} · {s.data_ok === false ? "조회 실패" : `${s.matches}종목`}</span>
                <div className="muted">{s.top.length ? s.top.map((t) => `${t.name}(${t.streak_days}일)`).join(" · ") : "해당 없음"}</div>
              </div>
            ))}
          </Card>
        </div>
      </div>
    </>
  );
}
