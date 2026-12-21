import { useState } from "react";
import { useSystem } from "../api/client";
import { HealthBadge, Card, Loading, Seg } from "../components/ui";
import { systemdTime } from "../format";

type Filter = "all" | "problem";

export default function System() {
  const { data, error, isLoading } = useSystem();
  const [filter, setFilter] = useState<Filter>("all");
  if (isLoading || error || !data) return <Loading error={error} />;
  const rows = data.units.filter((u) => filter === "all" || u.health === "failed" || u.health === "degraded");

  return (
    <>
      <div className="page-head">
        <div>
          <h1>시스템</h1>
          <div className="sub">두 앱의 systemd 타이머·서비스 상태 (읽기 전용)</div>
        </div>
        <Seg<Filter> value={filter} onChange={setFilter} options={[{ value: "all", label: `전체 ${data.units.length}` }, { value: "problem", label: "문제만" }]} />
      </div>
      <Card>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>상태</th>
                <th>작업</th>
                <th>앱</th>
                <th>마지막 실행</th>
                <th>다음 실행</th>
                <th>결과</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((u) => (
                <tr key={u.scope + u.unit}>
                  <td><HealthBadge h={u.health} /></td>
                  <td>
                    <b>{u.unit.replace(/\.service$/, "")}</b>
                    <div className="muted" style={{ fontSize: 12 }}>{u.description}</div>
                    {u.note && <div style={{ fontSize: 12, marginTop: 2 }}>{u.note}</div>}
                  </td>
                  <td>{u.app}{u.scope === "system" ? " · system" : ""}</td>
                  <td className="mono">{u.kind === "daemon" ? "상시 실행" : systemdTime(u.last_trigger ?? u.last_exit)}</td>
                  <td className="mono">{systemdTime(u.next_run)}</td>
                  <td className="mono">{u.kind === "daemon" ? "running" : `${u.result || "–"}${u.exit_status && u.exit_status !== "0" ? ` (${u.exit_status})` : ""}`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
