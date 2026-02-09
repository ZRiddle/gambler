"use client";

import { useQuery } from "@tanstack/react-query";
import { USE_MOCK, api } from "@/lib/api";
import { mockBookStatus } from "@/lib/mock-data";
import type { BookStatus } from "@/lib/types";

export function useBookStatus() {
  return useQuery<BookStatus[]>({
    queryKey: ["book-status"],
    queryFn: () =>
      USE_MOCK
        ? Promise.resolve(mockBookStatus)
        : api.get<BookStatus[]>("/api/books/status"),
    refetchInterval: 60_000,
  });
}
