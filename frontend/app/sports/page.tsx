"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { StatCard } from "@/components/cards/stat-card";
import { LeagueBreakdownTable } from "@/components/tables/league-breakdown-table";
import { useSportsBreakdown } from "@/hooks/use-sports";
import { formatCurrency, formatPercent } from "@/lib/utils";
import { Target, TrendingUp, Trophy } from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Cell,
} from "recharts";

export default function SportsPage() {
  const { data: sports, isLoading } = useSportsBreakdown();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-[88px] rounded-xl" />
          ))}
        </div>
        <Skeleton className="h-[400px] rounded-xl" />
      </div>
    );
  }

  if (!sports) return null;

  const totalBets = sports.reduce((s, sp) => s + sp.bets, 0);
  const totalProfit = sports.reduce((s, sp) => s + sp.profit, 0);
  const bestSport = sports.reduce((a, b) => (a.roi > b.roi ? a : b), sports[0]);

  const barData = sports.map((sp) => ({
    name: sp.sport,
    bets: sp.bets,
    profit: sp.profit,
    roi: sp.roi,
  }));

  const COLORS = ["#14b8a6", "#a855f7", "#f59e0b", "#3b82f6", "#f43f5e", "#10b981"];

  return (
    <div className="space-y-6">
      {/* Summary */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <StatCard
          label="Total Bets"
          value={totalBets.toString()}
          delta={`${sports.length} sports`}
          deltaType="neutral"
          icon={Target}
        />
        <StatCard
          label="Total Profit"
          value={formatCurrency(totalProfit)}
          deltaType={totalProfit >= 0 ? "up" : "down"}
          icon={TrendingUp}
        />
        <StatCard
          label="Best Sport"
          value={bestSport?.sport ?? "N/A"}
          delta={bestSport ? `${formatPercent(bestSport.roi)} ROI` : ""}
          deltaType="up"
          icon={Trophy}
        />
      </div>

      {/* Sport volume chart */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">Bet Volume & ROI by Sport</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-[250px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={barData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                <XAxis dataKey="name" stroke="#71717a" fontSize={12} />
                <YAxis stroke="#71717a" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#1a1a2e",
                    border: "1px solid #27272a",
                    borderRadius: "8px",
                    fontSize: 12,
                  }}
                  formatter={(value: number, name: string) => [
                    name === "bets" ? value : `${value.toFixed(1)}%`,
                    name === "bets" ? "Bets" : "ROI",
                  ]}
                />
                <Bar dataKey="bets" radius={[4, 4, 0, 0]}>
                  {barData.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      {/* Breakdown table */}
      <div>
        <h2 className="mb-4 text-sm font-semibold text-muted-foreground uppercase tracking-wider">
          Breakdown by Sport / League / Market
        </h2>
        <LeagueBreakdownTable sports={sports} />
      </div>
    </div>
  );
}
