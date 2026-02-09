"use client";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { formatCurrency, formatPercent } from "@/lib/utils";
import type { ShadowStrategy } from "@/lib/types";

export function ShadowStrategyTable({ strategies }: { strategies: ShadowStrategy[] }) {
  const best = strategies.reduce((a, b) => (a.roi > b.roi ? a : b), strategies[0]);

  return (
    <div className="rounded-md border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Strategy</TableHead>
            <TableHead className="text-right">Bets</TableHead>
            <TableHead className="text-right">Win Rate</TableHead>
            <TableHead className="text-right">Wagered</TableHead>
            <TableHead className="text-right">Profit</TableHead>
            <TableHead className="text-right">ROI</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {strategies.map((s) => (
            <TableRow key={s.name}>
              <TableCell className="font-medium">
                {s.displayName}
                {s.name === best?.name && (
                  <Badge className="ml-2 bg-green-500/20 text-green-500 text-[10px]">Best</Badge>
                )}
              </TableCell>
              <TableCell className="text-right">{s.gradedBets}</TableCell>
              <TableCell className="text-right">{s.winRate.toFixed(1)}%</TableCell>
              <TableCell className="text-right">${s.totalWagered.toLocaleString()}</TableCell>
              <TableCell className={`text-right font-medium ${s.totalProfit >= 0 ? "text-green-500" : "text-red-500"}`}>
                {formatCurrency(s.totalProfit)}
              </TableCell>
              <TableCell className={`text-right font-medium ${s.roi >= 0 ? "text-green-500" : "text-red-500"}`}>
                {formatPercent(s.roi)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
