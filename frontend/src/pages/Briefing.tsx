import { useState } from "react";
import { Link } from "react-router-dom";
import { useBriefing } from "../api/client";
import type { AiBrief, AiMarket, BriefCandidate, MarketBrief, NewsItem, SectorRow } from "../api/types";
import { LineSeriesChart } from "../components/charts";
import { Card, Loading, Seg } from "../components/ui";
import { num, pct, tone } from "../format";

type Mkt = "us" | "kr";

const ZONE_CLASS: Record<string, string> = {
  normal: "b-good", pullback: "b-info", extended: "b-warning", overheated: "b-serious",
  downtrend: "b-neutral", downtrend_bounce: "b-warning", broken: "b-serious",
};
const CHECK_LABEL = { sector_strong: "강한 업종", relative_strength: "지수보다 강함", in_trade_zone: "매매 가능선 안" } as const;

function price(m: Mkt, x: number | null | undefined) {
  if (x == null) return "–";
  return m === "us" ? `$${num(x, 2)}` : `${num(x, 0)}원`;
}

const tradable = (c: BriefCandidate) => !!c.channel && !c.channel.zone.key.startsWith("downtrend");

function ago(iso: string | null) {
  if (!iso) return "";
  const h = (Date.now() - new Date(iso).getTime()) / 36e5;
  return h < 1 ? "방금" : h < 24 ? `${Math.floor(h)}시간 전` : `${Math.floor(h / 24)}일 전`;
}

function News({ items }: { items: NewsItem[] }) {
  if (!items.length) return <div className="muted" style={{ fontSize: 12.5 }}>최근 기사 없음</div>;
  return (
    <ul className="news">
      {items.map((n) => (
        <li key={n.link}>
          <a href={n.link} target="_blank" rel="noopener noreferrer">{n.title}</a>
          <span className="muted"> {n.source && `· ${n.source} `}{ago(n.published)}</span>
        </li>
      ))}
    </ul>
  );
}

function SectorBars({ rows }: { rows: SectorRow[] }) {
  const max = Math.max(...rows.map((r) => Math.abs(r.r20)), 0.01);
  return (
    <div className="sbars">
      {rows.map((r) => (
        <div className="sbar" key={r.symbol}>
          <span className="nm">
            {r.tier === "strong" ? "▲ " : r.tier === "weak" ? "▼ " : ""}
            {r.name}
          </span>
          <span className="track">
            <span className="half neg-side">
              {r.r20 < 0 && <i style={{ width: `${(Math.abs(r.r20) / max) * 100}%`, background: "var(--fall)" }} />}
            </span>
            <span className="half">
              {r.r20 >= 0 && <i style={{ width: `${(r.r20 / max) * 100}%`, background: "var(--rise)" }} />}
            </span>
          </span>
          <span className={`v ${tone(r.r20)}`}>{pct(r.r20, 1)}</span>
          <span className="v muted">5일 {pct(r.r5, 1)}</span>
        </div>
      ))}
    </div>
  );
}

function Detail({ c, m }: { c: BriefCandidate; m: Mkt }) {
  const ch = c.channel;
  return (
    <div className="grid cols-2" style={{ padding: "8px 4px 16px" }}>
      <div>
        {ch ? (
          <>
            <LineSeriesChart
              data={ch.series}
              xKey="date"
              autoDomain
              zeroLine={false}
              height={220}
              fmt={(v) => (m === "us" ? `$${num(v, v < 20 ? 2 : 0)}` : num(v, 0))}
              series={[
                { key: "close", label: "종가", color: "var(--series-1)" },
                { key: "mid", label: "회귀선", color: "var(--series-2)", dashed: true },
                { key: "lo", label: "-1σ", color: "var(--text-muted)", dashed: true },
                { key: "hi", label: "+1σ", color: "var(--text-muted)", dashed: true },
              ]}
            />
            <dl className="kv" style={{ marginTop: 8 }}>
              <dt>매매 가능선</dt>
              <dd>
                {tradable(c) ? (
                  <><b>{price(m, ch.lower1)} ~ {price(m, ch.mid)}</b> <span className="muted">(-1σ ~ 회귀선)</span></>
                ) : (
                  <span className="muted">하락 추세라 제시하지 않음</span>
                )}
              </dd>
              <dt>추격 금지선</dt>
              <dd>{price(m, ch.upper1)} 위 <span className="muted">(+1σ)</span></dd>
              <dt>추세 이탈선</dt>
              <dd>{price(m, ch.lower2)} 아래 <span className="muted">(-2σ)</span></dd>
              <dt>현재 위치</dt>
              <dd>
                {price(m, c.last)} · z = {ch.z >= 0 ? "+" : ""}{ch.z.toFixed(2)} ·{" "}
                <span className={`badge ${ZONE_CLASS[ch.zone.key] ?? "b-neutral"}`}>{ch.zone.label}</span>
              </dd>
              <dt>{ch.window}일 추세</dt>
              <dd>
                20일 환산 {pct(ch.trend_20d, 1)} · 설명력 R² {ch.r2.toFixed(2)}
                {ch.r2 < 0.3 && <span className="muted"> (추세가 약해 채널 신뢰도 낮음)</span>}
              </dd>
            </dl>
          </>
        ) : (
          <div className="empty">가격 데이터가 부족합니다.</div>
        )}
      </div>
      <div>
        <div style={{ fontWeight: 600, marginBottom: 6 }}>최근 뉴스</div>
        <News items={c.news} />
      </div>
    </div>
  );
}

function AiCard({ a, meta }: { a: AiMarket; meta: AiBrief }) {
  const sec = (title: string, lines: string[]) =>
    lines.length > 0 && (
      <div style={{ marginTop: 10 }}>
        <div className="ai-h">{title}</div>
        {lines.map((l, i) => <p key={i} className="ai-p">{l}</p>)}
      </div>
    );
  const ageH = (Date.now() - new Date(meta.generated_at).getTime()) / 3_600_000;
  return (
    <Card
      title={`AI 시황 해설 · ${a.headline}`}
      meta={`${meta.generated_at.replace("T", " ").slice(5, 16)} · Claude`}
      explain="아래 숫자와 기사 제목만 보고 Claude가 쓴 해설입니다. 매매 지시가 아니며, 틀릴 수 있으니 근거 숫자를 함께 확인하세요."
    >
      {ageH > 12 && (
        <div className="neg" style={{ fontSize: 13, marginBottom: 8 }}>
          ⚠ 해설이 {Math.floor(ageH)}시간 전 것입니다. 정상이면 최대 10시간마다 갱신되니, 시스템 탭에서 ai-brief 작업과 Claude 로그인 상태를 확인하세요.
        </div>
      )}
      <div className="grid cols-2">
        <div>
          {sec("시장 흐름", a.flow)}
          {sec("뉴스와 숫자", a.news_read)}
          {sec("신호와 시황", a.signal_fit)}
        </div>
        <div>
          {a.watch.length > 0 && (
            <div style={{ marginTop: 10 }}>
              <div className="ai-h">눈여겨볼 종목</div>
              {a.watch.map((w) => (
                <div key={w.name} className="ai-watch">
                  <b>{w.name}</b>
                  <p className="ai-p">{w.why}</p>
                  <p className="ai-p muted">⚠ {w.caution}</p>
                </div>
              ))}
            </div>
          )}
          {sec("오늘 조심할 점", a.risks)}
        </div>
      </div>
    </Card>
  );
}

function Market({ b, m, ai }: { b: MarketBrief; m: Mkt; ai: AiBrief | null }) {
  const [open, setOpen] = useState<string | null>(null);
  const id = (c: BriefCandidate) => c.ticker ?? c.code ?? "";
  return (
    <div className="grid" style={{ gap: 16 }}>
      {ai?.[m] && <AiCard a={ai[m]!} meta={ai} />}
      <Card title="① 지금 시장 흐름" meta={`가격 기준 ${b.price_date ?? "–"}`}>
        <ol className="story">
          {b.story.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ol>
        <div className="grid cols-4" style={{ marginTop: 12 }}>
          {b.indices.map((x) => (
            <div className="tile" key={x.name}>
              <div className="label">{x.name}</div>
              <div className="value" style={{ fontSize: 20 }}>{num(x.last, x.name === "VIX" ? 1 : 2)}</div>
              <div className="delta">
                <span className={tone(x.r1)}>1일 {pct(x.r1, 1)}</span> · <span className={tone(x.r5)}>5일 {pct(x.r5, 1)}</span> ·{" "}
                <span className={tone(x.r20)}>20일 {pct(x.r20, 1)}</span>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid cols-2">
        <Card title="② 업종 강약 (20일 수익률)" explain="업종 ETF의 최근 20거래일 수익률입니다. 위쪽 1/3(▲)을 '강한 업종', 아래쪽 1/3(▼)을 '약한 업종'으로 봅니다.">
          <SectorBars rows={b.sectors} />
        </Card>
        <Card title="시장 뉴스" meta={m === "us" ? "CNBC" : "한국경제"}>
          <News items={b.market_news} />
        </Card>
      </div>

      <Card
        title={m === "us" ? "③ 챔피언 상위 종목 × 시황 = 종합 순위" : "③ 수급 상위 종목 × 시황 = 종합 순위"}
        meta={m === "us" ? `챔피언 신호일 ${b.market_date ?? "–"}` : "연기금·금융투자 연속 순매수"}
        explain={
          (m === "us"
            ? "모델 점수 = 챔피언 종합점수(0~100). "
            : "모델 점수 = 연속 순매수 일수(20일=100). ") +
          "종합 = 모델 점수×0.6 + 체크 3개(강한 업종 / 지수보다 강함 / 매매 가능선 안) 각 13.3점. 행을 누르면 회귀 채널과 뉴스가 열립니다. 종합 점수는 판단을 돕는 정리용이며 검증된 매매 신호가 아닙니다."
        }
      >
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>종목</th><th className="r">종합</th><th className="r">모델</th><th>시황 체크</th><th>회귀 위치</th>
                <th className="r">현재가</th><th className="r">매매 가능선</th><th className="r">20일</th>
              </tr>
            </thead>
            <tbody>
              {b.candidates.map((c) => {
                const k = id(c);
                const isOpen = open === k;
                return [
                  <tr key={k} onClick={() => setOpen(isOpen ? null : k)} style={{ cursor: "pointer" }}>
                    <td>
                      <b>{c.ticker ?? c.name}</b>{" "}
                      <span className="muted" style={{ fontSize: 12 }}>
                        {c.sector_name ?? c.sector ?? ""}
                        {m === "us" && (c.selected ? " · ✅ 오늘 매수" : c.filter_reason ? " · 필터 제외" : "")}
                        {m === "kr" && c.flows ? ` · ${c.flows.join(", ")}` : ""}
                      </span>
                    </td>
                    <td className="r"><b style={{ fontSize: 15 }}>{c.composite}</b></td>
                    <td className="r muted">{Math.round(c.model_score)}</td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      {(Object.keys(CHECK_LABEL) as (keyof typeof CHECK_LABEL)[]).map((key) => (
                        <span key={key} className={`chk ${c.checks[key] ? "on" : ""}`} title={CHECK_LABEL[key]}>
                          {c.checks[key] ? "✓" : "✕"} {CHECK_LABEL[key]}
                        </span>
                      ))}
                    </td>
                    <td>{c.channel ? <span className={`badge ${ZONE_CLASS[c.channel.zone.key] ?? "b-neutral"}`}>{c.channel.zone.label}</span> : "–"}</td>
                    <td className="r">{price(m, c.last)}</td>
                    <td className="r">{tradable(c) && c.channel ? `${price(m, c.channel.lower1)} ~ ${price(m, c.channel.mid)}` : <span className="muted">하락 추세</span>}</td>
                    <td className={`r ${tone(c.r20)}`}>{pct(c.r20, 1)}</td>
                  </tr>,
                  isOpen && (
                    <tr key={`${k}-d`} className="detail-row">
                      <td colSpan={8} style={{ whiteSpace: "normal" }}><Detail c={c} m={m} /></td>
                    </tr>
                  ),
                ];
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

export default function Briefing() {
  const { data, error, isLoading } = useBriefing();
  const [m, setM] = useState<Mkt>(
    () => (new URLSearchParams(window.location.search).get("m") as Mkt) || (localStorage.getItem("qd-brief-mkt") as Mkt) || "us",
  );
  if (isLoading || error || !data) return <Loading error={error} />;
  const b = data[m];
  return (
    <>
      <div className="page-head">
        <div>
          <h1>시황 브리핑</h1>
          <div className="sub">
            {data.generated_at.replace("T", " ").slice(0, 16)} 생성 · 30분마다 갱신 · 오늘 할 일은 <Link to="/today">오늘 할 일</Link>
          </div>
        </div>
        <Seg<Mkt>
          value={m}
          onChange={(v) => {
            setM(v);
            localStorage.setItem("qd-brief-mkt", v);
          }}
          options={[{ value: "us", label: "미국" }, { value: "kr", label: "한국" }]}
        />
      </div>
      {data.errors.length > 0 && <div className="callout">일부 데이터를 못 가져왔습니다: {data.errors.join(" / ")}</div>}
      {b ? <Market b={b} m={m} ai={data.ai} /> : <div className="empty">{m === "us" ? "미국" : "한국"} 브리핑을 만들지 못했습니다.</div>}
      <div className="muted" style={{ fontSize: 12, marginTop: 16, lineHeight: 1.6 }}>
        회귀 채널은 최근 60거래일 로그가격에 직선을 맞춘 선(회귀선)과 그 주변 ±1σ, ±2σ 범위입니다. "매매 가능선"은 상승 추세일 때
        -1σ부터 회귀선 사이를 말하고, 과거 가격의 통계적 위치일 뿐 미래 수익을 보장하지 않습니다. 하락 추세에서는 매매 가능선을 제시하지 않습니다.
      </div>
    </>
  );
}
