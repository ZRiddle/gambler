"use client";

import { useQuery } from "@tanstack/react-query";
import { USE_MOCK, api } from "@/lib/api";
import { mockSportsBreakdown } from "@/lib/mock-data";
import type { SportBreakdown } from "@/lib/types";

export function useSportsBreakdown() {
  return useQuery<SportBreakdown[]>({
    queryKey: ["sports-breakdown"],
    queryFn: () =>
      USE_MOCK
        ? Promise.resolve(mockSportsBreakdown)
        : api.get<SportBreakdown[]>("/api/sports/breakdown"),
  });
}
