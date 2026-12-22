import { useState } from "react";
import { useKr } from "../api/client";
import { DivergingBars, LineSeriesChart } from "../components/charts";
import { Card, Loading, Meter, Seg, StatTile, VerdictBadge } from "../components/ui";
import { krw, num, pct, pctPoints, rate, signedKrw, tone } from "../format";

const GATE_LABEL: Record<string, string> = {
  "win_rate<0.55": "승률 55% 미만",
  "max_drawdown_pct<-15": "최대낙폭 -15% 초과",
  "worst_loss_streak_trades>5": "연속 손실 5회 초과",
  "worst_loss_streak_sum_pct<-20": "연속 손실 합 -20% 초과",
  "positive_month_rate<0.5": "수익 난 달 50% 미만",
};

const ABL: Record<string, string> = { value: "가치", quality: "수익성", momentum: "모멘텀", low_vol: "저변동" };

const EXIT: Record<string, string> = { stop: "손절", target: "익절", time_exit: "기간만료" };

export default function Kr() {
  const { data, error, isLoading } = useKr();
  const [investor, setInvestor] = useState("연기금");
  if (isLoading || error || !data) return <Loading error={error} />;
  const { etf, paper, screening, surge } = data;
  const g = paper.gate;
  const h7 = data.h7.data_progress ?? {};
  const scr = screening.investors.find((i) => i.investor === investor) ?? screening.investors[0];
  const positions = Object.entries(etf.positions ?? {});

  return (
    <>
      <div className="page-head">
        <div>
          <h1>한국 · python-stock</h1>
          <div className="sub">ETF 50/50 섀도 · pre-breakout 페이퍼 · 수급 스크리닝 · H7</div>
        </div>
      </div>

      <div className="grid" style={{ gap: 16 }}>
        <div className="grid cols-4">
          <StatTile label="ETF 50/50 섀도 수익률" value={pctPoints(etf.return_since_start_pct)} toneClass={tone(etf.return_since_start_pct)} sub={`NAV ${krw(etf.nav_krw)} · ${etf.inception_date}부터`} />
          <StatTile label="pre-breakout 누적 손익" value={signedKrw(g?.total_pnl_krw)} toneClass={tone(g?.total_pnl_krw)} sub={`${g?.sample_size ?? 0}건 · 승률 ${rate(g?.win_rate)}`} />
          <StatTile label="H7 표본" value={`${h7.active_complete_sessions ?? "–"} / ${h7.required_sessions ?? "–"}`} sub={`남은 ${h7.remaining_sessions ?? "–"}세션 · 홀드아웃 ${h7.untouched_final_holdout_sessions ?? "–"}세션 봉인`} />
          <StatTile label="급등 예측 모델" value={surge.status === "REJECTED" ? "기각 · 추천 중단" : surge.status} toneClass={surge.status === "REJECTED" ? "neg" : ""} sub={`검증 적중률 ${rate(surge.metrics?.win_rate)} · 3일 평균 ${pct(surge.metrics?.avg_return_3d)}`} />
        </div>

        <div className="grid cols-3">
          <Card
            className="span-2"
            title="ETF 50/50 리밸런서 (섀도, 1천만원 가상)"
            meta={`다음 점검 ${etf.next_check_date}`}
            explain="수익률은 시장 그 자체입니다(KODEX 200 + TIGER S&P500). 이 섀도의 목적은 '규칙대로 리밸런싱이 돌아가는가'를 실계좌 전에 확인하는 것."
          >
            <LineSeriesChart
              data={etf.nav_series}
              xKey="date"
              fmt={(v) => pct(v, 1)}
              series={[
                { key: "return", label: "50/50 포트폴리오", color: "var(--series-1)" },
                { key: "069500", label: "KODEX 200", color: "var(--series-2)" },
                { key: "360750", label: "TIGER 미국S&P500", color: "var(--series-3)" },
              ]}
            />
          </Card>
          <Card title="보유 · 드리프트" meta={`밴드 ±${etf.band_pp}pp`}>
            <table>
              <thead>
                <tr><th>종목</th><th className="r">비중</th><th className="r">드리프트</th><th className="r">평가손익</th></tr>
              </thead>
              <tbody>
                {positions.map(([sym, p]) => {
                  const pnl = p.market_value_krw - p.cost_basis_krw;
                  return (
                    <tr key={sym}>
                      <td><b>{p.name}</b><div className="muted" style={{ fontSize: 12 }}>{p.quantity}주 · {num(p.close)}원</div></td>
                      <td className="r">{rate(p.weight)}</td>
                      <td className="r">{p.drift_pp > 0 ? "+" : ""}{p.drift_pp.toFixed(2)}pp</td>
                      <td className={`r ${tone(pnl)}`}>{signedKrw(pnl)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <dl className="kv" style={{ marginTop: 12 }}>
              <dt>최대 드리프트</dt><dd>{etf.max_abs_drift_pp}pp {Math.abs(etf.max_abs_drift_pp) >= etf.band_pp ? "· 밴드 이탈" : "· 밴드 안"}</dd>
              <dt>현금</dt><dd>{krw(etf.cash_krw)}</dd>
              <dt>누적 비용</dt><dd>{krw(etf.total_costs_krw)}</dd>
              <dt>마지막 리밸런싱</dt><dd>{etf.last_action?.session_date} · {etf.last_action?.reason}</dd>
            </dl>
          </Card>
        </div>

        <div className="grid cols-3">
          <Card className="span-2" title="pre-breakout 페이퍼 누적 손익" meta={<VerdictBadge v={g?.passed ? "passed" : "failed"} />} explain="종가 진입 · 익절 +8% / 손절 -5% / 최대 7일 · 비용·세금 반영.">
            <LineSeriesChart
              data={paper.trades.map((t) => ({ date: t.exit_date, cum: t.cum_pnl_krw, name: t.name }))}
              xKey="date"
              fmt={(v) => signedKrw(v)}
              series={[{ key: "cum", label: "누적 손익", color: "var(--series-1)" }]}
            />
          </Card>
          <Card title="승격 게이트">
            {g && (
              <>
                <table>
                  <tbody>
                    <tr><td>표본</td><td className="r">{g.sample_size}건</td></tr>
                    <tr><td>승률</td><td className="r">{rate(g.win_rate)}</td></tr>
                    <tr><td>건당 평균 / 중앙값</td><td className="r">{pctPoints(g.avg_net_return_pct)} / {pctPoints(g.median_net_return_pct)}</td></tr>
                    <tr><td>Profit factor</td><td className="r">{g.profit_factor?.toFixed(2)}</td></tr>
                    <tr><td>최대낙폭(수익률 합 기준)</td><td className="r neg">{pctPoints(g.max_drawdown_pct, 1)}</td></tr>
                    <tr><td>수익 난 달</td><td className="r">{rate(g.positive_month_rate)}</td></tr>
                  </tbody>
                </table>
                <div style={{ marginTop: 10, display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {g.fail_reasons.map((r) => (
                    <span key={r} className="badge b-serious">✕ {GATE_LABEL[r] ?? r}</span>
                  ))}
                </div>
              </>
            )}
          </Card>
        </div>

        <div className="grid cols-3">
          <Card title="월별 손익">
            <DivergingBars
              data={paper.monthly.map((m) => ({ ...m, date: m.month }))}
              xKey="month"
              yKey="pnl_krw"
              label="손익"
              height={200}
              fmt={(v) => signedKrw(v)}
              extra={(r) => [{ name: "거래 / 승", value: `${r.trades} / ${r.wins}` }]}
            />
          </Card>
          <Card className="span-2" title="최근 청산 · 보유 중" meta={`보유 ${paper.open_positions.length}`}>
            <div className="table-wrap" style={{ maxHeight: 290 }}>
              <table>
                <thead>
                  <tr><th>종목</th><th>진입</th><th>청산</th><th>사유</th><th className="r">순수익</th><th className="r">손익</th></tr>
                </thead>
                <tbody>
                  {paper.open_positions.map((p) => (
                    <tr key={"o" + p.code}>
                      <td><b>{p.name}</b> <span className="muted">{p.code}</span></td>
                      <td>{p.entry_date}</td>
                      <td colSpan={2}><span className="badge b-info">◔ 보유 중</span> <span className="muted">목표 +{p.target_pct}% / 손절 {p.stop_pct}%</span></td>
                      <td className="r">–</td>
                      <td className="r">{krw(p.notional_krw)}</td>
                    </tr>
                  ))}
                  {[...paper.trades].reverse().map((t) => (
                    <tr key={t.code + t.entry_date}>
                      <td><b>{t.name}</b> <span className="muted">{t.code}</span></td>
                      <td>{t.entry_date}</td>
                      <td>{t.exit_date}</td>
                      <td>{EXIT[t.exit_reason] ?? t.exit_reason}</td>
                      <td className={`r ${tone(t.net_return_pct)}`}>{pctPoints(t.net_return_pct)}</td>
                      <td className={`r ${tone(t.pnl_krw)}`}>{signedKrw(t.pnl_krw)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>

        <div className="grid cols-3">
          <Card
            className="span-2"
            title={`수급 연속 순매수 스크리닝 (${scr?.date ?? "–"})`}
            meta={<Seg value={investor} onChange={setInvestor} options={screening.investors.map((i) => ({ value: i.investor, label: `${i.investor} ${i.data_ok === false ? "✕" : i.matches}` }))} />}
            explain="시총 5,000억 이상 · 5/10/15일 연속 순매수. 검증된 매매 신호가 아니라 관찰 목록입니다. 순매수 합계 상위 15개."
          >
            {scr && scr.top.length ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>종목</th><th>시장</th><th className="r">시총</th><th className="r">연속일</th><th className="r">순매수 합</th><th className="r">시총 대비</th></tr>
                  </thead>
                  <tbody>
                    {scr.top.map((r) => (
                      <tr key={r.code}>
                        <td><b>{r.name}</b> <span className="muted">{r.code}</span></td>
                        <td>{r.market}</td>
                        <td className="r">{num(r.market_cap_eok / 10000, 1)}조</td>
                        <td className="r">{r.streak_days}일</td>
                        <td className="r">{num(r.net_buy_sum_eok)}억</td>
                        <td className="r">{r.net_buy_cap_ratio?.toFixed(2)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : scr?.data_ok === false ? (
              <div className="empty">이 날 {scr.investor} 데이터를 KRX에서 받지 못했습니다(조회 실패). 0종목은 '매수 없음'이 아니라 '확인 불가'입니다.</div>
            ) : (
              <div className="empty">해당 조건 종목 없음</div>
            )}
          </Card>
          <Card title="H7 오후 상대압축 확장 (사전등록)">
            <div className="mono" style={{ fontSize: 13, marginBottom: 6 }}>
              완료 세션 {String(h7.active_complete_sessions ?? "–")} / {String(h7.required_sessions ?? "–")}
            </div>
            <Meter value={Number(h7.active_complete_sessions ?? 0)} max={Number(h7.required_sessions ?? 60)} />
            <dl className="kv" style={{ marginTop: 12 }}>
              <dt>첫 세션</dt><dd>{String(h7.first_active_session ?? "–")}</dd>
              <dt>최근 세션</dt><dd>{String(h7.last_active_session ?? "–")}</dd>
              <dt>분봉만 완료</dt><dd>{String(h7.minute_only_complete_sessions ?? "–")}</dd>
              <dt>섹터 기준 완료</dt><dd>{String(h7.pit_sector_reference_complete_sessions ?? "–")}</dd>
              <dt>개발 세션</dt><dd>{String(h7.development_sessions ?? "–")}</dd>
              <dt>봉인 홀드아웃</dt><dd>{String(h7.untouched_final_holdout_sessions ?? "–")}</dd>
            </dl>
            <div className="muted" style={{ fontSize: 12, marginTop: 10 }}>
              60세션 도달 후 개발 40세션으로 평가 → 통과 시에만 봉인된 20세션을 한 번 엽니다.
            </div>
          </Card>
        </div>

        {data.research.items.length > 0 && (
          <Card
            title="종목 선택 모델 검증 기록 (사전등록 · 1회 판정)"
            meta={data.research.generated_kst?.slice(0, 10)}
            explain="조건을 미리 고정해 두고 과거 데이터로 딱 한 번 채점한 결과입니다. 기각된 모델은 조건을 바꿔 같은 기간에 재시도하지 않습니다(과적합 방지)."
          >
            <div className="grid cols-2">
              {data.research.items.map((it) => {
                const m = it.metrics;
                const rejected = (it.verdict ?? "").includes("REJECTED");
                return (
                  <div key={it.id}>
                    <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 6 }}>
                      <strong>{it.id}</strong>
                      <span className="muted">{it.name}</span>
                      <span className={rejected ? "neg" : "pos"} style={{ marginLeft: "auto", fontWeight: 600 }}>
                        {rejected ? "기각" : it.verdict ?? "–"}
                      </span>
                    </div>
                    <dl className="kv">
                      <dt>검증 기간</dt><dd>{it.period}</dd>
                      {it.id === "H11" ? (
                        <>
                          <dt>KODEX200 대비 연 초과</dt><dd className={tone(m.annual_excess)}>{pct(m.annual_excess, 1)} <span className="muted">(기준 +3%)</span></dd>
                          <dt>t 통계</dt><dd>{num(m.nw_t, 2)} <span className="muted">(기준 2)</span></dd>
                          <dt>최대낙폭</dt><dd>{pct(m.mdd, 1)} <span className="muted">vs 지수 {pct(m.mdd_bench, 1)}</span></dd>
                          <dt>요소별 단독</dt>
                          <dd>
                            {Object.entries(it.ablations).map(([k, v]) => (
                              <span key={k} className={tone(v)} style={{ marginRight: 10 }}>{ABL[k] ?? k} {pct(v, 1)}</span>
                            ))}
                          </dd>
                        </>
                      ) : (
                        <>
                          <dt>1건당 초과수익</dt><dd className={tone(m.mean_per_event)}>{pct(m.mean_per_event, 1)}</dd>
                          <dt>t 통계 (리밸런스 묶음)</dt><dd>{num(m.t_clustered, 2)} <span className="muted">(기준 2)</span></dd>
                          <dt>이긴 리밸런스 비율</dt><dd>{rate(m.positive_share)} <span className="muted">(기준 60%)</span></dd>
                          <dt>표본</dt><dd>{m.n_events ?? "–"}건 · {m.n_rebalances ?? "–"}회</dd>
                        </>
                      )}
                    </dl>
                  </div>
                );
              })}
            </div>
          </Card>
        )}
      </div>
    </>
  );
}
