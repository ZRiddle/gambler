import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { getBookColor } from "@/lib/utils";
import { formatCurrency, formatOdds, timeAgo } from "@/lib/utils";
import type { ActiveBet } from "@/lib/types";

export function BetCard({ bet }: { bet: ActiveBet }) {
  const bookColor = getBookColor(bet.book);

  return (
    <Card className="overflow-hidden">
      <div className="h-1" style={{ backgroundColor: bookColor }} />
      <CardContent className="p-4">
        <div className="flex items-start justify-between">
          <div className="space-y-1">
            <p className="text-sm font-medium">{bet.event}</p>
            <p className="text-xs text-muted-foreground">
              {bet.side} {formatOdds(bet.odds)}
            </p>
            <p className="text-xs text-muted-foreground">
              {bet.market} &middot; {bet.league}
            </p>
          </div>
          <div className="text-right">
            <Badge variant={bet.status === "LIVE" ? "default" : "secondary"}>
              {bet.status}
            </Badge>
            <p className="mt-1 text-sm font-semibold">
              {formatCurrency(bet.betAmount).replace("+", "")} to win {formatCurrency(bet.toWin).replace("+", "")}
            </p>
          </div>
        </div>
        <div className="mt-2 flex items-center justify-between text-xs text-muted-foreground">
          <span style={{ color: bookColor }}>{bet.book}</span>
          <span>{timeAgo(bet.placedAt)}</span>
        </div>
      </CardContent>
    </Card>
  );
}
