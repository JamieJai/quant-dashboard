import { useState, type ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { shortDate } from "../format";

export interface SeriesDef {
  key: string;
  label: string;
  color: string; // a CSS var reference, e.g. "var(--series-1)"
  dashed?: boolean;
}

type Row = Record<string, unknown>;

const axisTick = { fill: "var(--text-muted)", fontSize: 11 };

function TooltipBox({ label, rows }: { label: ReactNode; rows: { name: string; color: string; value: string }[] }) {
  return (
    <div className="tt">
      <div className="h">{label}</div>
      {rows.map((r) => (
        <div className="row" key={r.name}>
          <span>
            <i style={{ background: r.color }} />
            {r.name}
          </span>
          <b>{r.value}</b>
        </div>
      ))}
    </div>
  );
}

export function Legend({ series }: { series: SeriesDef[] }) {
  if (series.length < 2) return null;
  return (
    <div className="legend">
      {series.map((s) => (
        <span key={s.key}>
          <i className={s.dashed ? "dash" : ""} style={{ background: s.color }} />
          {s.label}
        </span>
      ))}
    </div>
  );
}

/** Data-table fallback for any chart (accessibility + exact numbers). */
export function ChartTable({ data, xKey, series, fmt }: { data: Row[]; xKey: string; series: SeriesDef[]; fmt: (v: number) => string }) {
  return (
    <div className="table-wrap" style={{ maxHeight: 280 }}>
      <table>
        <thead>
          <tr>
            <th>{xKey}</th>
            {series.map((s) => (
              <th className="r" key={s.key}>{s.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {[...data].reverse().map((r, i) => (
            <tr key={i}>
              <td>{String(r[xKey])}</td>
              {series.map((s) => (
                <td className="r" key={s.key}>{typeof r[s.key] === "number" ? fmt(r[s.key] as number) : "–"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function LineSeriesChart({ data, xKey, series, fmt, height = 260, zeroLine = true, autoDomain = false }: {
  data: Row[];
  xKey: string;
  series: SeriesDef[];
  fmt: (v: number) => string;
  height?: number;
  zeroLine?: boolean;
  autoDomain?: boolean;
}) {
  const [table, setTable] = useState(false);
  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <Legend series={series} />
        <button className="linkish" onClick={() => setTable((t) => !t)}>{table ? "차트 보기" : "표 보기"}</button>
      </div>
      {table ? (
        <ChartTable data={data} xKey={xKey} series={series} fmt={fmt} />
      ) : (
        <ResponsiveContainer width="100%" height={height}>
          <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid stroke="var(--grid)" vertical={false} />
            <XAxis dataKey={xKey} tick={axisTick} tickFormatter={shortDate} axisLine={false} tickLine={false} minTickGap={24} />
            <YAxis tick={axisTick} tickFormatter={(v: number) => fmt(v)} axisLine={false} tickLine={false} width={64} domain={autoDomain ? ["auto", "auto"] : undefined} />
            {zeroLine && <ReferenceLine y={0} stroke="var(--text-muted)" strokeWidth={1} />}
            <Tooltip
              cursor={{ stroke: "var(--text-muted)", strokeDasharray: "3 3" }}
              content={({ active, payload, label }) =>
                active && payload?.length ? (
                  <TooltipBox
                    label={label}
                    rows={series.map((s) => {
                      const p = payload.find((x) => x.dataKey === s.key);
                      return { name: s.label, color: s.color, value: p && typeof p.value === "number" ? fmt(p.value) : "–" };
                    })}
                  />
                ) : null
              }
            />
            {series.map((s) => (
              <Line
                key={s.key}
                type="linear"
                dataKey={s.key}
                name={s.label}
                stroke={s.color}
                strokeWidth={2}
                strokeDasharray={s.dashed ? "5 4" : undefined}
                dot={false}
                activeDot={{ r: 4, strokeWidth: 2, stroke: "var(--surface-1)" }}
                isAnimationActive={false}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}

/** Bars that diverge from zero: rise = red, fall = blue (Korean market convention). */
export function DivergingBars({ data, xKey, yKey, label, fmt, height = 220, extra }: {
  data: Row[];
  xKey: string;
  yKey: string;
  label: string;
  fmt: (v: number) => string;
  height?: number;
  extra?: (row: Row) => { name: string; value: string }[];
}) {
  const [table, setTable] = useState(false);
  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
        <div className="legend">
          <span><i style={{ background: "var(--rise)", height: 8, width: 8 }} />플러스</span>
          <span><i style={{ background: "var(--fall)", height: 8, width: 8 }} />마이너스</span>
        </div>
        <button className="linkish" onClick={() => setTable((t) => !t)}>{table ? "차트 보기" : "표 보기"}</button>
      </div>
      {table ? (
        <ChartTable data={data} xKey={xKey} series={[{ key: yKey, label, color: "" }]} fmt={fmt} />
      ) : (
        <ResponsiveContainer width="100%" height={height}>
          <BarChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }} barCategoryGap={2}>
            <CartesianGrid stroke="var(--grid)" vertical={false} />
            <XAxis dataKey={xKey} tick={axisTick} tickFormatter={shortDate} axisLine={false} tickLine={false} minTickGap={24} />
            <YAxis tick={axisTick} tickFormatter={(v: number) => fmt(v)} axisLine={false} tickLine={false} width={64} />
            <ReferenceLine y={0} stroke="var(--text-muted)" />
            <Tooltip
              cursor={{ fill: "var(--surface-2)" }}
              content={({ active, payload, label: l }) => {
                if (!active || !payload?.length) return null;
                const row = payload[0].payload as Row;
                const v = row[yKey] as number;
                return (
                  <TooltipBox
                    label={l}
                    rows={[{ name: label, color: v >= 0 ? "var(--rise)" : "var(--fall)", value: fmt(v) }, ...(extra?.(row).map((e) => ({ ...e, color: "transparent" })) ?? [])]}
                  />
                );
              }}
            />
            <Bar dataKey={yKey} maxBarSize={18} radius={[4, 4, 4, 4]} isAnimationActive={false}>
              {data.map((r, i) => (
                <Cell key={i} fill={(r[yKey] as number) >= 0 ? "var(--rise)" : "var(--fall)"} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
