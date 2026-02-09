"use client";

import { useQuery } from "@tanstack/react-query";
import { USE_MOCK, api } from "@/lib/api";
import { mockPerformanceSummary, mockProfitCurve } from "@/lib/mock-data";
import type { PerformanceSummary, ProfitCurvePoint } from "@/lib/types";

export function usePerformanceSummary() {
  return useQuery<PerformanceSummary>({
    queryKey: ["performance-summary"],
    queryFn: () =>
      USE_MOCK
        ? Promise.resolve(mockPerformanceSummary)
        : api.get<PerformanceSummary>("/api/performance/summary"),
    refetchInterval: 30_000,
  });
}

export function useProfitCurve() {
  return useQuery<ProfitCurvePoint[]>({
    queryKey: ["profit-curve"],
    queryFn: () =>
      USE_MOCK
        ? Promise.resolve(mockProfitCurve)
        : api.get<ProfitCurvePoint[]>("/api/performance/profit-curve"),
  });
}
