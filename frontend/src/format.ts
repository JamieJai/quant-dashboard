// Number formatting shared by every view. Ratios come from the API as fractions (0.012 = 1.2%).

export const pct = (x: number | null | undefined, digits = 2, signed = true): string => {
  if (x == null || Number.isNaN(x)) return "–";
  const v = x * 100;
  return `${signed && v > 0 ? "+" : ""}${v.toFixed(digits)}%`;
};

/** Values already in percent units (e.g. 1.23 meaning 1.23%). */
export const pctPoints = (x: number | null | undefined, digits = 2, signed = true): string =>
  x == null ? "–" : pct(x / 100, digits, signed);

export const rate = (x: number | null | undefined): string => pct(x, 0, false);

export const num = (x: number | null | undefined, digits = 0): string =>
  x == null ? "–" : x.toLocaleString("ko-KR", { maximumFractionDigits: digits, minimumFractionDigits: digits });

export const krw = (x: number | null | undefined): string => {
  if (x == null) return "–";
  const abs = Math.abs(x);
  const sign = x < 0 ? "-" : "";
  if (abs >= 1e8) return `${sign}${(abs / 1e8).toFixed(2)}억원`;
  if (abs >= 1e4) return `${sign}${num(abs / 1e4, 0)}만원`;
  return `${sign}${num(abs)}원`;
};

export const signedKrw = (x: number | null | undefined): string =>
  x == null ? "–" : `${x > 0 ? "+" : ""}${krw(x)}`;

export const shortDate = (iso: string | null | undefined): string => (iso ? iso.slice(5, 10).replace("-", "/") : "–");

/** "Mon 2026-12-21 21:05:16 KST" (systemd) -> "12/21 21:05" */
export const systemdTime = (s: string | null | undefined): string => {
  if (!s) return "–";
  const m = s.match(/(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})/);
  return m ? `${m[2]}/${m[3]} ${m[4]}:${m[5]}` : s;
};

export const tone = (x: number | null | undefined): "pos" | "neg" | "flat" =>
  x == null || x === 0 ? "flat" : x > 0 ? "pos" : "neg";
