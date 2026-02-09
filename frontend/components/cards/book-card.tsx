import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { getBookColor, getHeatColor, getHeatLabel, formatCurrency, formatPercent } from "@/lib/utils";
import type { BookStatus } from "@/lib/types";

export function BookCard({ book }: { book: BookStatus }) {
  const bookColor = getBookColor(book.name);
  const heatColor = getHeatColor(book.heatLevel);

  return (
    <Card className="overflow-hidden">
      <div className="h-1" style={{ backgroundColor: bookColor }} />
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle className="text-base" style={{ color: bookColor }}>
            {book.name}
          </CardTitle>
          <div className="flex items-center gap-2">
            {book.isLimited && (
              <Badge variant="destructive" className="text-[10px]">
                Limited
              </Badge>
            )}
            <Badge variant={book.isActive ? "default" : "secondary"}>
              {book.isActive ? "Active" : "Inactive"}
            </Badge>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-3 pb-4">
        <div className="grid grid-cols-3 gap-3 text-center">
          <div>
            <p className="text-xs text-muted-foreground">Bets</p>
            <p className="text-sm font-semibold">{book.betCount}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Win Rate</p>
            <p className="text-sm font-semibold">{book.winRate.toFixed(1)}%</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">ROI</p>
            <p className="text-sm font-semibold">{formatPercent(book.roi)}</p>
          </div>
        </div>
        <div className="flex items-center justify-between">
          <div>
            <p className="text-xs text-muted-foreground">Profit</p>
            <p className={`text-sm font-semibold ${book.totalProfit >= 0 ? "text-green-500" : "text-red-500"}`}>
              {formatCurrency(book.totalProfit)}
            </p>
          </div>
          {book.balance !== null && (
            <div className="text-right">
              <p className="text-xs text-muted-foreground">Balance</p>
              <p className="text-sm font-semibold">${book.balance.toLocaleString("en-US", { minimumFractionDigits: 2 })}</p>
            </div>
          )}
        </div>
        <div>
          <div className="flex items-center justify-between text-xs mb-1">
            <span className="text-muted-foreground">Account Heat</span>
            <span style={{ color: heatColor }}>{getHeatLabel(book.heatLevel)}</span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-secondary">
            <div
              className="h-full rounded-full transition-all"
              style={{ width: `${book.heatLevel * 100}%`, backgroundColor: heatColor }}
            />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
