"use client";

import { DollarSign, TrendingUp, Activity, Zap } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";
import { StatCard } from "@/components/cards/stat-card";
import { BetCard } from "@/components/cards/bet-card";
import { useActiveBets } from "@/hooks/use-bets";
import { usePerformanceSummary } from "@/hooks/use-performance";
import { useLiveFeed } from "@/hooks/use-live-feed";
import { formatCurrency, timeAgo, cn } from "@/lib/utils";

const feedTypeStyles: Record<string, { label: string; color: string }> = {
  new_bet: { label: "BET", color: "bg-blue-500/20 text-blue-400" },
  bet_graded: { label: "GRADED", color: "bg-purple-500/20 text-purple-400" },
  alert: { label: "ALERT", color: "bg-amber-500/20 text-amber-400" },
  balance_update: { label: "BAL", color: "bg-teal-500/20 text-teal-400" },
};

export default function HomePage() {
  const { data: activeBets, isLoading: betsLoading } = useActiveBets();
  const { data: summary, isLoading: summaryLoading } = usePerformanceSummary();
  const { messages } = useLiveFeed();

  return (
    <div className="space-y-6">
      {/* Summary stats */}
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
            delta={`${formatCurrency(summary.todayPL)} today`}
            deltaType={summary.todayPL >= 0 ? "up" : "down"}
            icon={DollarSign}
          />
          <StatCard
            label="ROI"
            value={`${summary.roi.toFixed(1)}%`}
            delta={`${summary.totalBets} total bets`}
            deltaType="neutral"
            icon={TrendingUp}
          />
          <StatCard
            label="Win Rate"
            value={`${summary.winRate.toFixed(1)}%`}
            delta={`${summary.wins}W - ${summary.losses}L`}
            deltaType={summary.winRate >= 55 ? "up" : "neutral"}
            icon={Activity}
          />
          <StatCard
            label="Streak"
            value={`${summary.currentStreak}${summary.streakType}`}
            delta={`${summary.openBetCount} open bets`}
            deltaType={summary.streakType === "W" ? "up" : "down"}
            icon={Zap}
          />
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Active bets */}
        <div className="lg:col-span-2 space-y-4">
          <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wider">
            Active Bets ({activeBets?.length ?? 0})
          </h2>
          {betsLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 3 }).map((_, i) => (
                <Skeleton key={i} className="h-[120px] rounded-xl" />
              ))}
            </div>
          ) : activeBets && activeBets.length > 0 ? (
            <div className="space-y-3">
              {activeBets.map((bet) => (
                <BetCard key={bet.id} bet={bet} />
              ))}
            </div>
          ) : (
            <Card>
              <CardContent className="flex h-[120px] items-center justify-center text-muted-foreground">
                No active bets
              </CardContent>
            </Card>
          )}
        </div>

        {/* Live feed */}
        <div>
          <h2 className="mb-4 text-sm font-semibold text-muted-foreground uppercase tracking-wider">
            Live Feed
          </h2>
          <Card>
            <CardContent className="p-0">
              <ScrollArea className="h-[460px]">
                <div className="space-y-0 divide-y divide-border">
                  {messages.length === 0 ? (
                    <div className="flex h-[200px] items-center justify-center text-sm text-muted-foreground">
                      Waiting for events...
                    </div>
                  ) : (
                    messages.map((msg, i) => {
                      const style = feedTypeStyles[msg.type] ?? {
                        label: msg.type,
                        color: "bg-secondary text-muted-foreground",
                      };
                      return (
                        <div key={i} className="flex items-start gap-3 px-4 py-3">
                          <Badge className={cn("mt-0.5 text-[10px] font-mono shrink-0", style.color)}>
                            {style.label}
                          </Badge>
                          <div className="flex-1 min-w-0">
                            <p className="text-sm leading-tight">
                              {msg.data.message ??
                                (msg.type === "new_bet"
                                  ? `${msg.data.side} ${msg.data.market} @ ${msg.data.book}`
                                  : msg.type === "bet_graded"
                                  ? `${msg.data.event} - ${msg.data.result?.toUpperCase()} ${msg.data.profit != null ? formatCurrency(msg.data.profit) : ""}`
                                  : msg.type === "balance_update"
                                  ? `${msg.data.book} balance: $${msg.data.amount?.toLocaleString()}`
                                  : "Event")}
                            </p>
                            <p className="mt-0.5 text-[10px] text-muted-foreground">
                              {timeAgo(msg.data.timestamp)}
                            </p>
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
