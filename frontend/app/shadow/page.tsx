"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ShadowStrategyTable } from "@/components/tables/shadow-strategy-table";
import { useShadowStrategies } from "@/hooks/use-shadow";
import { formatCurrency, formatPercent } from "@/lib/utils";
import { StatCard } from "@/components/cards/stat-card";
import { FlaskConical, TrendingUp, Target } from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";

const STRATEGY_COLORS = ["#22c55e", "#a855f7", "#f59e0b", "#3b82f6", "#f43f5e"];

export default function ShadowPage() {
  const { data: strategies, isLoading } = useShadowStrategies();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-[88px] rounded-xl" />
          ))}
        </div>
        <Skeleton className="h-[400px] rounded-xl" />
        <Skeleton className="h-[300px] rounded-xl" />
      </div>
    );
  }

  if (!strategies || strategies.length === 0) return null;

  const bestStrategy = strategies.reduce((a, b) => (a.roi > b.roi ? a : b), strategies[0]);
  const totalBets = strategies.reduce((s, st) => s + st.totalBets, 0);

  // Build combined curve data
  const curveMap = new Map<string, Record<string, number>>();
  strategies.forEach((st) => {
    st.profitCurve.forEach((p) => {
      const existing = curveMap.get(p.date) ?? {};
      existing[st.name] = p.profit;
      curveMap.set(p.date, existing);
    });
  });
  const curveData = Array.from(curveMap.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([date, values]) => ({ date, ...values }));

  return (
    <div className="space-y-6">
      {/* Summary */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <StatCard
          label="Best Strategy"
          value={bestStrategy.displayName}
          delta={`${formatPercent(bestStrategy.roi)} ROI`}
          deltaType="up"
          icon={FlaskConical}
        />
        <StatCard
          label="Best Profit"
          value={formatCurrency(bestStrategy.totalProfit)}
          delta={`${bestStrategy.gradedBets} graded bets`}
          deltaType={bestStrategy.totalProfit >= 0 ? "up" : "down"}
          icon={TrendingUp}
        />
        <StatCard
          label="Total Shadow Bets"
          value={totalBets.toString()}
          delta={`${strategies.length} strategies`}
          deltaType="neutral"
          icon={Target}
        />
      </div>

      {/* P/L curves comparison */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">Strategy P/L Comparison</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-[350px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={curveData}>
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
                  tickFormatter={(v: number) => `$${v.toLocaleString()}`}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#1a1a2e",
                    border: "1px solid #27272a",
                    borderRadius: "8px",
                    fontSize: 12,
                  }}
                  formatter={(value: number, name: string) => {
                    const st = strategies.find((s) => s.name === name);
                    return [`$${value.toFixed(2)}`, st?.displayName ?? name];
                  }}
                  labelFormatter={(label: string) => `Date: ${label}`}
                />
                <Legend
                  formatter={(value: string) => {
                    const st = strategies.find((s) => s.name === value);
                    return st?.displayName ?? value;
                  }}
                />
                {strategies.map((st, i) => (
                  <Line
                    key={st.name}
                    type="monotone"
                    dataKey={st.name}
                    stroke={STRATEGY_COLORS[i % STRATEGY_COLORS.length]}
                    strokeWidth={2}
                    dot={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      {/* Strategy comparison table */}
      <div>
        <h2 className="mb-4 text-sm font-semibold text-muted-foreground uppercase tracking-wider">
          Strategy Comparison
        </h2>
        <ShadowStrategyTable strategies={strategies} />
      </div>
    </div>
  );
}
