"use client";

import { useQuery } from "@tanstack/react-query";
import { USE_MOCK, api } from "@/lib/api";
import { mockCLVAnalysis } from "@/lib/mock-data";
import type { CLVAnalysis } from "@/lib/types";

export function useCLVAnalysis() {
  return useQuery<CLVAnalysis>({
    queryKey: ["clv-analysis"],
    queryFn: () =>
      USE_MOCK
        ? Promise.resolve(mockCLVAnalysis)
        : api.get<CLVAnalysis>("/api/clv/analysis"),
  });
}
