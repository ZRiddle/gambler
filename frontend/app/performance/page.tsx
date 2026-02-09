"use client";

import { DollarSign, TrendingUp, Target, BarChart3 } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { StatCard } from "@/components/cards/stat-card";
import { ProfitCurve } from "@/components/charts/profit-curve";
import { WinRateChart } from "@/components/charts/win-rate-chart";
import { BetHistoryTable } from "@/components/tables/bet-history-table";
import { usePerformanceSummary, useProfitCurve } from "@/hooks/use-performance";
import { useBetHistory } from "@/hooks/use-bets";
import { formatCurrency, formatPercent } from "@/lib/utils";
import { useState } from "react";

export default function PerformancePage() {
  const { data: summary, isLoading: summaryLoading } = usePerformanceSummary();
  const { data: curve, isLoading: curveLoading } = useProfitCurve();
  const [offset, setOffset] = useState(0);
  const { data: history, isLoading: historyLoading } = useBetHistory({ offset, limit: 20 });

  return (
    <div className="space-y-6">
      {/* Summary cards */}
      {summaryLoading ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-[88px] rounded-xl" />
          ))}
        </div>
      ) : summary ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard
            label="Total Profit"
            value={formatCurrency(summary.totalProfit)}
            delta={`Bankroll: $${summary.bankroll.toLocaleString()}`}
            deltaType={summary.totalProfit >= 0 ? "up" : "down"}
            icon={DollarSign}
          />
          <StatCard
            label="ROI"
            value={formatPercent(summary.roi)}
            delta={`$${summary.totalRisked.toLocaleString()} risked`}
            deltaType={summary.roi >= 0 ? "up" : "down"}
            icon={TrendingUp}
          />
          <StatCard
            label="Win Rate"
            value={`${summary.winRate.toFixed(1)}%`}
            delta={`${summary.wins}W - ${summary.losses}L`}
            deltaType={summary.winRate >= 55 ? "up" : "neutral"}
            icon={Target}
          />
          <StatCard
            label="Avg Bet"
            value={`$${summary.avgBetSize.toFixed(0)}`}
            delta={`${summary.totalBets} total bets`}
            deltaType="neutral"
            icon={BarChart3}
          />
        </div>
      ) : null}

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        {curveLoading ? (
          <>
            <Skeleton className="h-[400px] rounded-xl" />
            <Skeleton className="h-[400px] rounded-xl" />
          </>
        ) : curve ? (
          <>
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-base">Cumulative P/L</CardTitle>
              </CardHeader>
              <CardContent>
                <ProfitCurve data={curve} />
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-base">Daily Win Rate</CardTitle>
              </CardHeader>
              <CardContent>
                <WinRateChart data={curve} />
              </CardContent>
            </Card>
          </>
        ) : null}
      </div>

      {/* Bet history */}
      <div>
        <h2 className="mb-4 text-sm font-semibold text-muted-foreground uppercase tracking-wider">
          Bet History
        </h2>
        {historyLoading ? (
          <Skeleton className="h-[400px] rounded-xl" />
        ) : history ? (
          <BetHistoryTable
            bets={history.bets}
            total={history.total}
            onPageChange={setOffset}
          />
        ) : null}
      </div>
    </div>
  );
}
