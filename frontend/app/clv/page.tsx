"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { StatCard } from "@/components/cards/stat-card";
import { CLVScatter } from "@/components/charts/clv-scatter";
import { useCLVAnalysis } from "@/hooks/use-clv";
import { formatCurrency } from "@/lib/utils";
import { LineChart as LineChartIcon, TrendingUp, Target } from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  BarChart,
  Bar,
} from "recharts";
import { getBookColor } from "@/lib/utils";

export default function CLVPage() {
  const { data, isLoading } = useCLVAnalysis();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-[88px] rounded-xl" />
          ))}
        </div>
        <Skeleton className="h-[400px] rounded-xl" />
      </div>
    );
  }

  if (!data) return null;

  const { summary } = data;

  return (
    <div className="space-y-6">
      {/* Summary cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="Avg CLV"
          value={`${summary.avgCLV.toFixed(1)}%`}
          deltaType="up"
          icon={TrendingUp}
        />
        <StatCard
          label="Capture Rate"
          value={`${summary.captureRate.toFixed(1)}%`}
          deltaType="up"
          icon={Target}
        />
        <StatCard
          label="Positive CLV %"
          value={`${summary.positiveCLVPct.toFixed(1)}%`}
          deltaType={summary.positiveCLVPct >= 60 ? "up" : "neutral"}
          icon={LineChartIcon}
        />
        <StatCard
          label="CLV Profit"
          value={formatCurrency(summary.totalCLVProfit)}
          deltaType={summary.totalCLVProfit >= 0 ? "up" : "down"}
        />
      </div>

      {/* CLV over time */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">CLV Capture Rate Over Time</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.overTime}>
                <defs>
                  <linearGradient id="clvGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#a855f7" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#a855f7" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                <XAxis
                  dataKey="date"
                  stroke="#71717a"
                  fontSize={11}
                  tickFormatter={(v: string) => v.slice(5)}
                />
                <YAxis
                  stroke="#71717a"
                  fontSize={11}
                  tickFormatter={(v: number) => `${v}%`}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#1a1a2e",
                    border: "1px solid #27272a",
                    borderRadius: "8px",
                    fontSize: 12,
                  }}
                  formatter={(value: number, name: string) => [
                    `${value.toFixed(1)}%`,
                    name === "captureRate" ? "Capture Rate" : name === "avgCLV" ? "Avg CLV" : name,
                  ]}
                />
                <Area
                  type="monotone"
                  dataKey="captureRate"
                  stroke="#a855f7"
                  strokeWidth={2}
                  fill="url(#clvGradient)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Scatter */}
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-base">Expected Edge vs Actual CLV</CardTitle>
          </CardHeader>
          <CardContent>
            <CLVScatter data={data.scatter} />
          </CardContent>
        </Card>

        {/* Distribution */}
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-base">CLV Distribution</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[350px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                  <XAxis dataKey="bin" stroke="#71717a" fontSize={10} />
                  <YAxis stroke="#71717a" fontSize={10} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#1a1a2e",
                      border: "1px solid #27272a",
                      borderRadius: "8px",
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="count" fill="#22c55e" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* CLV by book */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">CLV by Sportsbook</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {data.byBook.map((b) => (
              <div key={b.book} className="rounded-lg border p-3">
                <p className="text-sm font-medium" style={{ color: getBookColor(b.book) }}>
                  {b.book}
                </p>
                <p className="mt-1 text-lg font-bold">{b.avgCLV.toFixed(1)}%</p>
                <p className="text-[10px] text-muted-foreground">
                  {b.captureRate.toFixed(0)}% capture -- {b.totalBets} bets
                </p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
