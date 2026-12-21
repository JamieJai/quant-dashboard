import type { ReactNode } from "react";
import type { Severity, Verdict } from "../api/types";

export function Card({ title, meta, children, className = "", explain }: {
  title?: ReactNode;
  meta?: ReactNode;
  explain?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${className}`}>
      {(title || meta) && (
        <div className="card-head">
          {title && <h2>{title}</h2>}
          {meta && <div className="meta">{meta}</div>}
        </div>
      )}
      {explain && <p className="explain">{explain}</p>}
      {children}
    </section>
  );
}

export function StatTile({ label, value, sub, toneClass }: { label: string; value: ReactNode; sub?: ReactNode; toneClass?: string }) {
  return (
    <div className="card tile">
      <div className="label">{label}</div>
      <div className={`value ${toneClass ?? ""}`}>{value}</div>
      {sub && <div className="delta">{sub}</div>}
    </div>
  );
}

const SEV: Record<Severity, { cls: string; icon: string; label: string }> = {
  critical: { cls: "b-critical", icon: "⛔", label: "긴급" },
  serious: { cls: "b-serious", icon: "▲", label: "중요" },
  warning: { cls: "b-warning", icon: "!", label: "주의" },
  info: { cls: "b-info", icon: "i", label: "참고" },
};

export function SeverityBadge({ s }: { s: Severity }) {
  const v = SEV[s];
  return (
    <span className={`badge ${v.cls}`} aria-label={v.label}>
      <span aria-hidden>{v.icon}</span>
      {v.label}
    </span>
  );
}

const VERDICT: Record<Verdict, { cls: string; icon: string; label: string; hint: string }> = {
  passed: { cls: "b-good", icon: "✓", label: "통과", hint: "사전 기준 충족" },
  accumulating: { cls: "b-info", icon: "◔", label: "누적 중", hint: "표본이 아직 부족 — 판단 보류" },
  no_edge: { cls: "b-neutral", icon: "–", label: "우위 미확인", hint: "실적은 있으나 통계적으로 우연과 구분 안 됨" },
  failed: { cls: "b-serious", icon: "✕", label: "미통과", hint: "승격 게이트 실패" },
  rejected: { cls: "b-critical", icon: "✕", label: "기각", hint: "검증에서 기각됨 — 사용 금지" },
};

export function VerdictBadge({ v }: { v: Verdict }) {
  const x = VERDICT[v];
  return (
    <span className={`badge ${x.cls}`} title={x.hint}>
      <span aria-hidden>{x.icon}</span>
      {x.label}
    </span>
  );
}

export function HealthBadge({ h }: { h: "ok" | "degraded" | "failed" | "disabled" }) {
  const m = {
    ok: ["b-good", "●", "정상"],
    degraded: ["b-warning", "◐", "저하"],
    failed: ["b-critical", "✕", "실패"],
    disabled: ["b-neutral", "○", "꺼짐"],
  }[h];
  return (
    <span className={`badge ${m[0]}`}>
      <span aria-hidden>{m[1]}</span>
      {m[2]}
    </span>
  );
}

export function Meter({ value, max }: { value: number; max: number }) {
  const w = Math.max(0, Math.min(100, (value / Math.max(max, 1)) * 100));
  return (
    <div className="meter" role="meter" aria-valuenow={value} aria-valuemax={max} aria-valuemin={0}>
      <span style={{ width: `${w}%` }} />
    </div>
  );
}

export function Seg<T extends string>({ value, options, onChange }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="seg" role="tablist">
      {options.map((o) => (
        <button key={o.value} role="tab" aria-selected={o.value === value} className={o.value === value ? "on" : ""} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Loading({ error }: { error?: unknown }) {
  if (error) return <div className="error">불러오기 실패: {String((error as Error).message ?? error)}</div>;
  return <div className="empty">불러오는 중…</div>;
}
