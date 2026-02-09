"use client";

import { useQuery } from "@tanstack/react-query";
import { USE_MOCK, api } from "@/lib/api";
import { mockShadowStrategies } from "@/lib/mock-data";
import type { ShadowStrategy, ShadowCompareResult } from "@/lib/types";

export function useShadowStrategies() {
  return useQuery<ShadowStrategy[]>({
    queryKey: ["shadow-strategies"],
    queryFn: () =>
      USE_MOCK
        ? Promise.resolve(mockShadowStrategies)
        : api.get<ShadowStrategy[]>("/api/shadow/strategies"),
  });
}

export function useShadowCompare(params?: {
  sport?: string;
  market?: string;
  dateFrom?: string;
  dateTo?: string;
}) {
  return useQuery<ShadowCompareResult>({
    queryKey: ["shadow-compare", params],
    queryFn: () => {
      if (USE_MOCK) {
        let strategies = mockShadowStrategies;
        if (params?.sport) {
          // Mock: just return all strategies, filtering would happen server-side
        }
        return Promise.resolve({ strategies, filters: params ?? {} });
      }
      const qs = new URLSearchParams();
      if (params?.sport) qs.set("sport", params.sport);
      if (params?.market) qs.set("market", params.market);
      if (params?.dateFrom) qs.set("date_from", params.dateFrom);
      if (params?.dateTo) qs.set("date_to", params.dateTo);
      return api.get<ShadowCompareResult>(`/api/shadow/compare?${qs}`);
    },
  });
}
