"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { StatCard } from "@/components/cards/stat-card";
import { BookCard } from "@/components/cards/book-card";
import { ROIBarChart } from "@/components/charts/roi-bar-chart";
import { useBookStatus } from "@/hooks/use-books";
import { formatCurrency } from "@/lib/utils";
import { DollarSign, BookOpen } from "lucide-react";

export default function BooksPage() {
  const { data: books, isLoading } = useBookStatus();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-[88px] rounded-xl" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-[280px] rounded-xl" />
          ))}
        </div>
      </div>
    );
  }

  if (!books) return null;

  const totalBalance = books.reduce((s, b) => s + (b.balance ?? 0), 0);
  const totalProfit = books.reduce((s, b) => s + b.totalProfit, 0);
  const activeBooks = books.filter((b) => b.isActive).length;

  return (
    <div className="space-y-6">
      {/* Summary */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <StatCard
          label="Total Balance"
          value={`$${totalBalance.toLocaleString("en-US", { minimumFractionDigits: 2 })}`}
          delta={`${activeBooks} active books`}
          deltaType="neutral"
          icon={DollarSign}
        />
        <StatCard
          label="Total Profit"
          value={formatCurrency(totalProfit)}
          deltaType={totalProfit >= 0 ? "up" : "down"}
          icon={BookOpen}
        />
        <StatCard
          label="Active Books"
          value={`${activeBooks} / ${books.length}`}
          delta={`${books.filter((b) => b.isLimited).length} limited`}
          deltaType={books.some((b) => b.isLimited) ? "down" : "neutral"}
        />
      </div>

      {/* ROI Chart */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">ROI by Book</CardTitle>
        </CardHeader>
        <CardContent>
          <ROIBarChart data={books} />
        </CardContent>
      </Card>

      {/* Book cards grid */}
      <div>
        <h2 className="mb-4 text-sm font-semibold text-muted-foreground uppercase tracking-wider">
          All Sportsbooks
        </h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {books.map((book) => (
            <BookCard key={book.id} book={book} />
          ))}
        </div>
      </div>
    </div>
  );
}
