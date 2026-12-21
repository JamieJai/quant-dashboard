import { useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useOverview } from "./api/client";
import Kr from "./pages/Kr";
import Overview from "./pages/Overview";
import System from "./pages/System";
import Briefing from "./pages/Briefing";
import Today from "./pages/Today";
import Us from "./pages/Us";

type Theme = "system" | "light" | "dark";

function useTheme(): [Theme, (t: Theme) => void] {
  const [theme, setTheme] = useState<Theme>(() => (localStorage.getItem("qd-theme") as Theme) || "system");
  useEffect(() => {
    const root = document.documentElement;
    if (theme === "system") root.removeAttribute("data-theme");
    else root.setAttribute("data-theme", theme);
    localStorage.setItem("qd-theme", theme);
  }, [theme]);
  return [theme, setTheme];
}

export default function App() {
  const [theme, setTheme] = useTheme();
  const { data } = useOverview();
  const urgent = data ? data.finding_counts.serious + data.finding_counts.critical : 0;
  const failed = data?.unit_health.failed ?? 0;
  const next: Record<Theme, Theme> = { system: "light", light: "dark", dark: "system" };
  const themeLabel: Record<Theme, string> = { system: "자동", light: "라이트", dark: "다크" };

  return (
    <div className="shell">
      <nav className="nav">
        <div className="brand">Quant Dashboard</div>
        <NavLink to="/" end>브리핑</NavLink>
        <NavLink to="/today">오늘 할 일</NavLink>
        <NavLink to="/overview">
          개요 {urgent > 0 && <span className="badge b-serious">{urgent}</span>}
        </NavLink>
        <NavLink to="/us">미국</NavLink>
        <NavLink to="/kr">한국</NavLink>
        <NavLink to="/system">
          시스템 {failed > 0 && <span className="badge b-critical">{failed}</span>}
        </NavLink>
        <div className="foot">
          읽기 전용 · 주문 기능 없음
          <div>
            <button className="linkish" onClick={() => setTheme(next[theme])}>테마: {themeLabel[theme]}</button>
          </div>
        </div>
      </nav>
      <main>
        <Routes>
          <Route path="/" element={<Briefing />} />
          <Route path="/today" element={<Today />} />
          <Route path="/overview" element={<Overview />} />
          <Route path="/us" element={<Us />} />
          <Route path="/kr" element={<Kr />} />
          <Route path="/system" element={<System />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
