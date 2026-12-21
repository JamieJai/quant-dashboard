import { Fragment } from "react";
import { useUs } from "../api/client";
import type { Stat } from "../api/types";
import { DivergingBars, LineSeriesChart } from "../components/charts";
import { Card, Loading, Meter, StatTile, VerdictBadge } from "../components/ui";
import { num, pct, rate, tone } from "../format";

const CH_DESC: Record<string, string> = {
  C1_HEDGED_SPY: "픽마다 같은 금액 SPY 공매도 → 시장 영향 제거",
  C2_ATR_STOP: "손절 = 2×ATR (4~15%), 익절 = 손절×2, 7일",
  C3_LOW_TURNOVER: "익절 +12% / 손절 -6% / 20일 보유",
};
const CH_VERDICT = { ACCUMULATING: "accumulating", PASSED: "passed", REJECTED: "rejected", UNDERPOWERED: "no_edge" } as const;

const FILTER_LABEL: Record<string, string> = {
  filtered_by_adverse_numeric: "시장·섹터 조건 미달",
  filtered_by_adverse_sector: "제외 섹터",
  filtered_by_adverse_regime: "약세장 레짐",
  filtered_by_min_price: "가격 미달",
  filtered_by_min_dollar_volume: "거래대금 미달",
};

const CHECK_LABEL: Record<string, string> = {
  champion_identity: "챔피언 ID",
  model_directory: "모델 디렉터리",
  model_fingerprints: "모델 파일 해시",
  rank_mode: "정렬 방식",
  xgb_blend_weight: "XGB 블렌드 가중치",
  take_profit: "익절 +8%",
  stop_loss: "손절 -4%",
  hold_days: "보유 7일",
  benchmark_execution_filters_wired: "실행 필터(갭·거래대금 등)",
  paper_upstream_is_frozen_champion: "페이퍼 입력 = 고정 챔피언",
};

function statLine(s: Stat | null | undefined) {
  if (!s) return "–";
  return `n=${s.n ?? "–"} · 적중 ${rate(s.hit_rate)} · t=${s.t_stat?.toFixed(2) ?? "–"}`;
}

export default function Us() {
  const { data, error, isLoading } = useUs();
  if (isLoading || error || !data) return <Loading error={error} />;
  const c = data.champion;
  const no = c.non_overlapping;
  const last = c.curve[c.curve.length - 1];
  const tradeNet = c.trade_level.net_return;
  const h10 = data.h10;
  const p = data.picks;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>미국 · Phoenix</h1>
          <div className="sub">챔피언 7일 포워드 검증 · 2026-08-03부터 · 비용 반영(왕복 약 0.39%)</div>
        </div>
        <VerdictBadge v={(no.excess_vs_spy?.t_stat ?? 0) >= 2 ? "passed" : "no_edge"} />
      </div>

      <div className="grid" style={{ gap: 16 }}>
        <div className="grid cols-4">
          <StatTile label="누적 수익 (비중첩 창 복리)" value={pct(last?.strategy)} toneClass={tone(last?.strategy)} sub={`같은 기간 SPY ${pct(last?.spy)}`} />
          <StatTile label="SPY 대비 초과 / 7일 창" value={pct(no.excess_vs_spy?.mean)} toneClass={tone(no.excess_vs_spy?.mean)} sub={statLine(no.excess_vs_spy)} />
          <StatTile label="종목 1건당 순수익" value={pct(tradeNet?.mean)} toneClass={tone(tradeNet?.mean)} sub={`${num(tradeNet?.n)}건 · 적중 ${rate(tradeNet?.hit_rate)} · t=${tradeNet?.t_stat?.toFixed(2)}`} />
          <StatTile label="현금 슬롯 비중" value={rate(c.counts.cash_weight)} sub="픽이 없으면 현금 → 하락장에서 덜 잃음" />
        </div>

        <div className="grid cols-2">
          <Card
            title="챔피언 vs SPY (비중첩 7일 창 복리)"
            meta={`${c.curve.length}개 창 · 대기 ${c.pending.length}`}
            explain="겹치는 7일 창을 단순 합산하면 수익이 부풀려집니다. 앞 창이 끝난 뒤 시작한 창만 이어붙여 실제 운용했을 때의 곡선에 가깝게 그렸습니다."
          >
            <LineSeriesChart
              data={c.curve}
              xKey="date"
              fmt={(v) => pct(v, 1)}
              series={[
                { key: "strategy", label: "챔피언", color: "var(--series-1)" },
                { key: "spy", label: "SPY", color: "var(--benchmark)", dashed: true },
              ]}
            />
          </Card>
          <Card title="신호일별 7일 창: SPY 대비 초과수익" meta={`${c.windows.length}개 (겹침 포함)`} explain="막대 하나 = 그날 픽 5종목을 7일 보유한 결과. 이웃 막대끼리 기간이 겹치므로 독립 표본이 아닙니다.">
            <DivergingBars
              data={c.windows}
              xKey="date"
              yKey="excess_vs_spy"
              label="SPY 대비"
              fmt={(v) => pct(v, 1)}
              extra={(r) => [
                { name: "포트폴리오", value: pct(r.portfolio_net as number, 2) },
                { name: "SPY", value: pct(r.spy_net as number, 2) },
                { name: "현금 슬롯", value: `${r.cash_slots}/${r.slots}` },
              ]}
            />
          </Card>
        </div>

        <div className="grid cols-3">
          <Card title="통계 요약 (비중첩)" explain="t 값이 2 이상이어야 우연이 아니라고 말하기 시작할 수 있습니다.">
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>지표</th><th className="r">평균</th><th className="r">적중</th><th className="r">t</th><th className="r">n</th></tr>
                </thead>
                <tbody>
                  {([
                    ["포트폴리오 절대", no.portfolio_net],
                    ["SPY 대비", no.excess_vs_spy],
                    ["유니버스 대비", no.excess_vs_universe],
                    ["투자 슬롯만 유니버스 대비", no.active_excess_vs_universe],
                  ] as const).map(([k, s]) => (
                    <tr key={k}>
                      <td>{k}</td>
                      <td className={`r ${tone(s?.mean)}`}>{pct(s?.mean)}</td>
                      <td className="r">{rate(s?.hit_rate)}</td>
                      <td className="r">{s?.t_stat?.toFixed(2) ?? "–"}</td>
                      <td className="r">{s?.n ?? "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="muted" style={{ fontSize: 12, marginTop: 8 }}>
              청산 사유: {Object.entries(c.counts.exit_reasons).map(([k, v]) => `${k} ${v}`).join(" · ")}
            </div>
          </Card>

          <Card
            title="레거시 랭킹(main.py) ↔ 챔피언 설정"
            meta={data.alignment.status === "PASS" ? "일치" : "불일치"}
          >
            {data.alignment.status !== "PASS" &&
              (p.telegram_enabled ? (
                <div className="callout" style={{ borderColor: "var(--good)", background: "color-mix(in srgb, var(--good) 8%, transparent)" }}>
                  데일리 텔레그램은 <b>챔피언 픽</b>으로 전환됨. 아래 불일치는 텔레그램 봇의 <b>/top 명령</b>(레거시 랭킹)에만 해당합니다.
                </div>
              ) : (
                <div className="callout">21:00 텔레그램 랭킹은 위에서 검증 중인 챔피언과 <b>다른 설정</b>으로 계산됩니다. 랭킹의 실적은 검증된 적이 없습니다.</div>
              ))}
            <table>
              <tbody>
                {Object.entries(data.alignment.checks).map(([k, v]) => (
                  <tr key={k}>
                    <td>{CHECK_LABEL[k] ?? k}</td>
                    <td className="r">
                      <span className={`badge ${v.passed ? "b-good" : "b-critical"}`}>{v.passed ? "✓ 일치" : "✕ 다름"}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card title="H10 프리마켓 갭 ETF (사전등록)" meta={h10.status}>
            <div className="mono" style={{ fontSize: 13, marginBottom: 6 }}>
              적격 세션 {h10.progress.eligible_sessions} / {h10.progress.eligible_sessions_required}
            </div>
            <Meter value={h10.progress.eligible_sessions} max={h10.progress.eligible_sessions_required} />
            <dl className="kv" style={{ marginTop: 12 }}>
              <dt>예상 도달</dt><dd>{h10.progress.projected_minimum_date_if_no_outages}</dd>
              <dt>최근 적격</dt><dd>{h10.progress.last_eligible_session}</dd>
              {Object.entries(h10.arms).map(([k, a]) => (
                <Fragment key={k}><dt>{k}</dt><dd>이벤트 세션 {a.event_sessions}/{a.event_sessions_required} · {a.events}건</dd></Fragment>
              ))}
            </dl>
            <div className="muted" style={{ fontSize: 12, marginTop: 10 }}>
              60세션이 차면 사전등록된 평가를 한 번 실행합니다. 그 전에는 성과를 보지 않습니다.
            </div>
          </Card>
        </div>


        <Card
          title="챌린저 3종 (사전등록 · 챔피언과 같은 픽)"
          meta={`${data.challengers.first_prospective_date ?? "–"}부터 · 통과 기준 t ≥ ${data.challengers.t_critical ?? "–"}`}
          explain="챔피언과 같은 종목을 운용 규칙만 바꿔 매일 나란히 채점합니다. 판정은 신호일 60개가 쌓이면 한 번만 내리고, 그 전엔 규칙을 바꾸지 않습니다. 회색 숫자는 등록 전에 이미 본 기간이라 판정에 쓰지 않는 참고값입니다."
        >
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>챌린저</th><th>판정</th><th>진행</th><th className="r">검정값 평균</th><th className="r">HAC t</th><th className="r">등록 전 참고(8~12월)</th></tr>
              </thead>
              <tbody>
                {Object.entries(data.challengers.arms).map(([k, a]) => (
                  <tr key={k}>
                    <td><b>{a.label}</b><div className="muted" style={{ fontSize: 12 }}>{CH_DESC[k] ?? k}</div></td>
                    <td><VerdictBadge v={CH_VERDICT[a.status]} /></td>
                    <td style={{ minWidth: 110 }}>
                      <div className="mono" style={{ fontSize: 12 }}>{a.prospective.n} / {a.required} 신호일</div>
                      <Meter value={a.prospective.n} max={a.required} />
                    </td>
                    <td className={`r ${tone(a.prospective.mean)}`}>{a.prospective.n ? pct(a.prospective.mean) : "–"}</td>
                    <td className="r">{a.prospective.hac_t?.toFixed(2) ?? "–"}</td>
                    <td className="r muted">
                      {pct(a.seen_period_descriptive.mean)} · t={a.seen_period_descriptive.hac_t?.toFixed(2) ?? "–"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <div className="grid cols-3">
          <Card
            className="span-2"
            title={`챔피언 픽 · 미국 ${p.market_date ?? "–"} 장`}
            meta={
              p.telegram?.market_date === p.market_date && p.telegram?.status === "SENT"
                ? `텔레그램 발송 ${p.telegram.sent_at_kst.slice(11, 16)}`
                : p.telegram_enabled ? "텔레그램 발송 대기" : "텔레그램 미연동"
            }
            explain={`포워드 검증이 채점하는 바로 그 픽입니다. 기준 ${p.source_market_date ?? "–"} 종가 · 상위 5개 중 필터를 통과한 종목만 매수, 나머지 슬롯은 현금.`}
          >
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>#</th><th>종목</th><th>판정</th><th className="r">점수</th><th className="r">신뢰</th><th className="r">위험</th><th>섹터</th><th>탈락 사유</th></tr>
                </thead>
                <tbody>
                  {p.slots.map((s) => (
                    <tr key={s.ticker}>
                      <td>{s.rank}</td>
                      <td><b>{s.ticker}</b></td>
                      <td>{s.selected ? <span className="badge b-good">✓ 매수 후보</span> : <span className="badge b-neutral">○ 현금</span>}</td>
                      <td className="r">{s.score?.toFixed(1) ?? "–"}</td>
                      <td className="r">{s.confidence?.toFixed(0) ?? "–"}</td>
                      <td className="r">{s.risk?.toFixed(0) ?? "–"}</td>
                      <td>{s.sector_etf ?? "–"}</td>
                      <td className="muted" style={{ fontSize: 12 }}>{s.selected ? "" : FILTER_LABEL[s.filter_reason ?? ""] ?? s.filter_reason ?? "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {p.execution_contract && (
              <div className="muted" style={{ fontSize: 12, marginTop: 8 }}>
                규칙: 시가 진입 · 익절 {pct(p.execution_contract.take_profit, 0)} / 손절 {pct(-p.execution_contract.stop_loss, 0)} · 최대 {p.execution_contract.hold_days}일 · 시가 갭 {pct(p.execution_contract.max_gap_open, 0)} 초과 시 진입 안 함
              </div>
            )}
          </Card>
          <Card title="섀도 포트폴리오 V2 · 수집기">
            <dl className="kv">
              <dt>섀도 상태</dt><dd>{data.shadow.status}</dd>
              <dt>체결</dt><dd>{data.shadow.ledger?.closed_positions ?? "–"}건 / {Math.round(data.shadow.ledger?.observed_days ?? 0)}일</dd>
              <dt>평균 순수익</dt><dd className={tone(data.shadow.ledger?.mean_net_return)}>{pct(data.shadow.ledger?.mean_net_return)}</dd>
              <dt>호가 거부율</dt><dd>{rate(data.shadow.ledger?.execution_quote_rejection_rate)}</dd>
              <dt>Toss 수집기</dt><dd>{data.collector.status}</dd>
              <dt>bar conflict</dt><dd>{String(data.collector.metrics.bar_conflicts ?? "–")}</dd>
              <dt>호가 커버리지</dt><dd>{rate(data.collector.metrics.quote_coverage_fraction as number)}</dd>
              <dt>킬스위치 검증</dt><dd>{data.kill_switch.status}</dd>
            </dl>
          </Card>
        </div>
      </div>
    </>
  );
}
