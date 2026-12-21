import { useQuery } from "@tanstack/react-query";
import type { Briefing, KrData, Overview, TodayData, UnitRow, UsData } from "./types";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return (await res.json()) as T;
}

// Source files change every few minutes at most; refetch once a minute.
const opts = { refetchInterval: 60_000, staleTime: 30_000 };

export const useOverview = () => useQuery({ queryKey: ["overview"], queryFn: () => get<Overview>("/api/overview"), ...opts });
export const useUs = () => useQuery({ queryKey: ["us"], queryFn: () => get<UsData>("/api/us"), ...opts });
export const useKr = () => useQuery({ queryKey: ["kr"], queryFn: () => get<KrData>("/api/kr"), ...opts });
export const useSystem = () =>
  useQuery({ queryKey: ["system"], queryFn: () => get<{ units: UnitRow[] }>("/api/system"), ...opts });
export const useToday = () => useQuery({ queryKey: ["today"], queryFn: () => get<TodayData>("/api/today"), ...opts });
export const useBriefing = () => useQuery({ queryKey: ["briefing"], queryFn: () => get<Briefing>("/api/briefing"), ...opts });
