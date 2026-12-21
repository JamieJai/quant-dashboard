import { Link } from "react-router-dom";
import { useOverview } from "../api/client";
import type { Market } from "../api/types";
import { Card, Loading, Meter, SeverityBadge, StatTile, VerdictBadge } from "../components/ui";

const MKT: Record<Market, string> = { us: "미국", kr: "한국", ops: "운영" };

export default function Overview() {
  const { data, error, isLoading } = useOverview();
  if (isLoading || error || !data) return <Loading error={error} />;

  const passed = data.validation.filter((v) => v.verdict === "passed").length;
  const total = data.validation.length;
  const h = data.unit_health;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>개요</h1>
          <div className="sub">기준 {data.generated_at.replace("T", " ").slice(0, 16)} KST · 1분마다 갱신</div>
        </div>
      </div>

      <div className="grid" style={{ gap: 16 }}>
        <Card>
          <div className="hero">
            <div className="big">
              {passed}
              <small> / {total}</small>
            </div>
            <div className="caption">
              <b>검증을 통과한 전략 수.</b> 통과하지 않은 전략의 신호는 참고용이며 실제 돈을 넣을 근거가 아닙니다.
              모든 판정은 백테스트가 아니라 <b>사전등록 이후의 전향적(forward) 실적</b>만으로 계산합니다.
            </div>
          </div>
        </Card>

        <div className="grid cols-4">
          <StatTile label="점검 필요 항목" value={data.finding_counts.serious + data.finding_counts.critical} sub={`주의 ${data.finding_counts.warning} · 참고 ${data.finding_counts.info}`} />
          <StatTile
            label="자동화 작업"
            value={`${h.ok} 정상`}
            sub={`실패 ${h.failed} · 저하 ${h.degraded} · 꺼짐 ${h.disabled}`}
            toneClass={h.failed ? "neg" : ""}
          />
          <StatTile
            label="한국 분봉 수집 (R2)"
            value={`${data.r2_collection?.ready_sessions ?? "–"} 세션`}
            sub={`누락 ${data.r2_collection?.missing_session_dates ?? "–"} · 최신 ${data.r2_collection?.last_ready_session ?? "–"}`}
          />
          <StatTile label="실주문" value="차단됨" sub="모든 전략 페이퍼/섀도 모드" />
        </div>

        <div className="grid cols-2">
          <Card title="점검 결과" meta={<Link to="/system">시스템 상세 →</Link>}>
            {data.findings.map((f) => (
              <div className="finding" key={f.id}>
                <div>
                  <SeverityBadge s={f.severity} />
                </div>
                <div>
                  <div className="title">
                    {f.title}
                    <span className="mkt">{MKT[f.market]}</span>
                  </div>
                  <div className="detail">{f.detail}</div>
                  {f.action && <div className="action">{f.action}</div>}
                </div>
              </div>
            ))}
          </Card>

          <Card title="전략·가설 검증 현황" explain="표본이 기준에 도달하기 전에는 결과를 들여다보고 규칙을 바꾸지 않는 것이 원칙입니다.">
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>전략</th>
                    <th>판정</th>
                    <th>진행</th>
                    <th className="r">핵심 수치</th>
                  </tr>
                </thead>
                <tbody>
                  {data.validation.map((v) => (
                    <tr key={v.id}>
                      <td>
                        <Link to={v.market === "us" ? "/us" : "/kr"} style={{ textDecoration: "none" }}>
                          <b>{v.name}</b>
                        </Link>
                        <div className="muted" style={{ fontSize: 12 }}>
                          {MKT[v.market]} · {v.evidence} · {v.since ?? "–"}부터
                          {v.note && <> · {v.note}</>}
                        </div>
                      </td>
                      <td>
                        <VerdictBadge v={v.verdict} />
                      </td>
                      <td style={{ minWidth: 110 }}>
                        <div className="mono" style={{ fontSize: 12 }}>
                          {v.progress.n ?? "–"}
                          {v.progress.of ? ` / ${v.progress.of}` : ""} {v.progress.unit}
                        </div>
                        {v.progress.of ? <Meter value={v.progress.n ?? 0} max={v.progress.of} /> : null}
                      </td>
                      <td className="r">
                        {v.headline}
                        {v.abs && <div className="muted" style={{ fontSize: 12 }}>{v.abs}</div>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
