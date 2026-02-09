"use client";

import { useQuery } from "@tanstack/react-query";
import { USE_MOCK, api } from "@/lib/api";
import { mockActiveBets, mockBetHistory } from "@/lib/mock-data";
import type { ActiveBet, BetHistoryItem, BetHistoryResponse } from "@/lib/types";

export function useActiveBets() {
  return useQuery<ActiveBet[]>({
    queryKey: ["active-bets"],
    queryFn: () =>
      USE_MOCK
        ? Promise.resolve(mockActiveBets)
        : api.get<ActiveBet[]>("/api/bets/active"),
    refetchInterval: 15_000,
  });
}

export function useBetHistory(filters?: {
  sport?: string;
  book?: string;
  market?: string;
  limit?: number;
  offset?: number;
}) {
  return useQuery<BetHistoryResponse>({
    queryKey: ["bet-history", filters],
    queryFn: () => {
      if (USE_MOCK) {
        let items = mockBetHistory;
        if (filters?.sport) items = items.filter((b) => b.sport === filters.sport);
        if (filters?.book) items = items.filter((b) => b.book === filters.book);
        if (filters?.market) items = items.filter((b) => b.market === filters.market);
        const offset = filters?.offset ?? 0;
        const limit = filters?.limit ?? 20;
        return Promise.resolve({
          bets: items.slice(offset, offset + limit),
          total: items.length,
          limit,
          offset,
        });
      }
      const params = new URLSearchParams();
      if (filters?.sport) params.set("sport", filters.sport);
      if (filters?.book) params.set("book", filters.book);
      if (filters?.market) params.set("market", filters.market);
      if (filters?.limit) params.set("limit", String(filters.limit));
      if (filters?.offset) params.set("offset", String(filters.offset));
      return api.get<BetHistoryResponse>(`/api/bets/history?${params}`);
    },
  });
}
