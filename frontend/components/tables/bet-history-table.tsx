"use client";

import { useState } from "react";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { formatCurrency, formatOdds, getBookColor } from "@/lib/utils";
import type { BetHistoryItem } from "@/lib/types";

type SortKey = "createdAt" | "betAmount" | "winAmount" | "odds";

export function BetHistoryTable({ bets, total, onPageChange }: {
  bets: BetHistoryItem[];
  total: number;
  onPageChange?: (offset: number) => void;
}) {
  const [sortKey, setSortKey] = useState<SortKey>("createdAt");
  const [sortAsc, setSortAsc] = useState(false);
  const pageSize = 20;
  const [page, setPage] = useState(0);

  function handleSort(key: SortKey) {
    if (sortKey === key) {
      setSortAsc(!sortAsc);
    } else {
      setSortKey(key);
      setSortAsc(false);
    }
  }

  const sorted = [...bets].sort((a, b) => {
    const mult = sortAsc ? 1 : -1;
    if (sortKey === "createdAt") return mult * (new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime());
    return mult * ((a[sortKey] as number) - (b[sortKey] as number));
  });

  function goToPage(p: number) {
    setPage(p);
    onPageChange?.(p * pageSize);
  }

  const totalPages = Math.ceil(total / pageSize);
  const indicator = (key: SortKey) => (sortKey === key ? (sortAsc ? " ^" : " v") : "");

  return (
    <div>
      <div className="rounded-md border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-12">#</TableHead>
              <TableHead>Book</TableHead>
              <TableHead>Event</TableHead>
              <TableHead>Market</TableHead>
              <TableHead className="cursor-pointer" onClick={() => handleSort("odds")}>
                Odds{indicator("odds")}
              </TableHead>
              <TableHead className="cursor-pointer text-right" onClick={() => handleSort("betAmount")}>
                Risk{indicator("betAmount")}
              </TableHead>
              <TableHead className="cursor-pointer text-right" onClick={() => handleSort("winAmount")}>
                P/L{indicator("winAmount")}
              </TableHead>
              <TableHead>Result</TableHead>
              <TableHead className="cursor-pointer" onClick={() => handleSort("createdAt")}>
                Date{indicator("createdAt")}
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {sorted.map((bet) => (
              <TableRow key={bet.id}>
                <TableCell className="text-muted-foreground">{bet.id}</TableCell>
                <TableCell>
                  <span style={{ color: getBookColor(bet.book) }}>{bet.book}</span>
                </TableCell>
                <TableCell className="max-w-[200px] truncate">{bet.event}</TableCell>
                <TableCell className="text-xs">{bet.side} ({bet.market})</TableCell>
                <TableCell>{formatOdds(bet.odds)}</TableCell>
                <TableCell className="text-right">${bet.betAmount.toFixed(2)}</TableCell>
                <TableCell className={`text-right font-medium ${bet.winAmount >= 0 ? "text-green-500" : "text-red-500"}`}>
                  {formatCurrency(bet.winAmount)}
                </TableCell>
                <TableCell>
                  {bet.isWinner === null ? (
                    <Badge variant="secondary">Pending</Badge>
                  ) : bet.isWinner ? (
                    <Badge className="bg-green-500/20 text-green-500">Win</Badge>
                  ) : (
                    <Badge className="bg-red-500/20 text-red-500">Loss</Badge>
                  )}
                </TableCell>
                <TableCell className="text-xs text-muted-foreground">
                  {new Date(bet.createdAt).toLocaleDateString()}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      {totalPages > 1 && (
        <div className="flex items-center justify-between pt-4">
          <p className="text-sm text-muted-foreground">
            Showing {page * pageSize + 1}-{Math.min((page + 1) * pageSize, total)} of {total}
          </p>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" disabled={page === 0} onClick={() => goToPage(page - 1)}>
              Previous
            </Button>
            <Button size="sm" variant="outline" disabled={page >= totalPages - 1} onClick={() => goToPage(page + 1)}>
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
