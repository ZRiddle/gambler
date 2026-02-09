"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { USE_MOCK, api } from "@/lib/api";
import { mockMLPerformance } from "@/lib/mock-data";
import type { MLPerformanceResponse, RetrainResponse } from "@/lib/types";

export function useMLPerformance() {
  return useQuery<MLPerformanceResponse>({
    queryKey: ["ml-performance"],
    queryFn: () =>
      USE_MOCK
        ? Promise.resolve(mockMLPerformance)
        : api.get<MLPerformanceResponse>("/api/ml/performance"),
  });
}

export function useRetrainModel() {
  const queryClient = useQueryClient();

  return useMutation<RetrainResponse, Error, string>({
    mutationFn: (modelName: string) => {
      if (USE_MOCK) {
        return new Promise<RetrainResponse>((resolve) => {
          setTimeout(() => {
            resolve({ status: "started", message: `Retraining ${modelName}...`, modelName });
          }, 1000);
        });
      }
      return api.post<RetrainResponse>("/api/ml/retrain", { model_name: modelName });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ml-performance"] });
    },
  });
}
