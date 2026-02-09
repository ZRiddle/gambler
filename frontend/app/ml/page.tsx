"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useMLPerformance, useRetrainModel } from "@/hooks/use-ml";
import { Brain, RefreshCw } from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  LineChart,
  Line,
} from "recharts";

const statusColors: Record<string, string> = {
  active: "bg-green-500/20 text-green-500",
  training: "bg-amber-500/20 text-amber-500",
  stale: "bg-red-500/20 text-red-500",
};

export default function MLPage() {
  const { data, isLoading } = useMLPerformance();
  const retrain = useRetrainModel();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-[320px] rounded-xl" />
          ))}
        </div>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-6">
      {/* Overall stats */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <Card>
          <CardContent className="flex items-center gap-4 p-4">
            <div className="rounded-lg bg-accent p-2">
              <Brain className="h-5 w-5 text-muted-foreground" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Overall Accuracy</p>
              <p className="text-2xl font-bold">{(data.overallAccuracy * 100).toFixed(1)}%</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center gap-4 p-4">
            <div>
              <p className="text-xs text-muted-foreground">ROI Lift</p>
              <p className="text-2xl font-bold text-green-500">+{data.overallROILift.toFixed(1)}%</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center gap-4 p-4">
            <div>
              <p className="text-xs text-muted-foreground">Models</p>
              <p className="text-2xl font-bold">{data.models.length}</p>
              <p className="text-xs text-muted-foreground">
                {data.models.filter((m) => m.status === "active").length} active
              </p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Model cards */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2 xl:grid-cols-3">
        {data.models.map((model) => (
          <Card key={model.name} className="overflow-hidden">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base">{model.name}</CardTitle>
                <Badge className={statusColors[model.status] ?? "bg-secondary"}>
                  {model.status}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                {model.sport} -- {model.sampleSize.toLocaleString()} samples
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* Metrics */}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <p className="text-[10px] text-muted-foreground uppercase">Accuracy</p>
                  <p className="text-sm font-semibold">{(model.accuracy * 100).toFixed(1)}%</p>
                </div>
                <div>
                  <p className="text-[10px] text-muted-foreground uppercase">Precision</p>
                  <p className="text-sm font-semibold">{(model.precision * 100).toFixed(1)}%</p>
                </div>
                <div>
                  <p className="text-[10px] text-muted-foreground uppercase">Recall</p>
                  <p className="text-sm font-semibold">{(model.recall * 100).toFixed(1)}%</p>
                </div>
                <div>
                  <p className="text-[10px] text-muted-foreground uppercase">ROI Lift</p>
                  <p className="text-sm font-semibold text-green-500">+{model.roiLift.toFixed(1)}%</p>
                </div>
              </div>

              {/* Feature importance */}
              <div>
                <p className="mb-2 text-xs font-medium text-muted-foreground">Feature Importance</p>
                <div className="h-[160px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={model.features.slice(0, 6)}
                      layout="vertical"
                      margin={{ left: 0, right: 5 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#27272a" horizontal={false} />
                      <XAxis
                        type="number"
                        stroke="#71717a"
                        fontSize={10}
                        tickFormatter={(v: number) => `${(v * 100).toFixed(0)}%`}
                      />
                      <YAxis
                        type="category"
                        dataKey="feature"
                        stroke="#71717a"
                        fontSize={9}
                        width={90}
                        tickFormatter={(v: string) => v.replace(/_/g, " ")}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#1a1a2e",
                          border: "1px solid #27272a",
                          borderRadius: "8px",
                          fontSize: 11,
                        }}
                        formatter={(value: number) => [`${(value * 100).toFixed(1)}%`, "Importance"]}
                      />
                      <Bar dataKey="importance" fill="#a855f7" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Prediction distribution */}
              <div>
                <p className="mb-2 text-xs font-medium text-muted-foreground">Prediction Distribution</p>
                <div className="h-[120px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={model.predictionDistribution}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                      <XAxis dataKey="bin" stroke="#71717a" fontSize={9} />
                      <YAxis stroke="#71717a" fontSize={9} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#1a1a2e",
                          border: "1px solid #27272a",
                          borderRadius: "8px",
                          fontSize: 11,
                        }}
                      />
                      <Bar dataKey="count" fill="#14b8a6" radius={[2, 2, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Retrain button */}
              <Button
                variant="outline"
                size="sm"
                className="w-full"
                disabled={retrain.isPending || model.status === "training"}
                onClick={() => retrain.mutate(model.name)}
              >
                <RefreshCw className={`mr-2 h-3 w-3 ${retrain.isPending ? "animate-spin" : ""}`} />
                {retrain.isPending ? "Retraining..." : "Retrain Model"}
              </Button>

              <p className="text-[10px] text-muted-foreground text-center">
                Last trained: {new Date(model.lastTrained).toLocaleDateString()}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
