"use client";

import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatCurrency, formatPercent } from "@/lib/utils";
import type { SportBreakdown } from "@/lib/types";

export function LeagueBreakdownTable({ sports }: { sports: SportBreakdown[] }) {
  return (
    <Accordion type="multiple" className="space-y-2">
      {sports.map((sport) => (
        <AccordionItem key={sport.sport} value={sport.sport} className="rounded-lg border px-4">
          <AccordionTrigger className="py-3">
            <div className="flex w-full items-center justify-between pr-4">
              <span className="font-semibold">{sport.sport}</span>
              <div className="flex items-center gap-6 text-sm text-muted-foreground">
                <span>{sport.bets} bets</span>
                <span>{sport.winRate.toFixed(1)}% WR</span>
                <span className={sport.profit >= 0 ? "text-green-500" : "text-red-500"}>
                  {formatCurrency(sport.profit)}
                </span>
                <span className={sport.roi >= 0 ? "text-green-500" : "text-red-500"}>
                  {formatPercent(sport.roi)}
                </span>
              </div>
            </div>
          </AccordionTrigger>
          <AccordionContent>
            {sport.leagues.map((league) => (
              <div key={league.league} className="mb-4">
                <h4 className="mb-2 text-sm font-medium text-muted-foreground">{league.league}</h4>
                <div className="rounded-md border">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Market</TableHead>
                        <TableHead className="text-right">Bets</TableHead>
                        <TableHead className="text-right">Win Rate</TableHead>
                        <TableHead className="text-right">Profit</TableHead>
                        <TableHead className="text-right">ROI</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {league.markets.map((m) => (
                        <TableRow key={m.market}>
                          <TableCell>{m.market}</TableCell>
                          <TableCell className="text-right">{m.bets}</TableCell>
                          <TableCell className="text-right">{m.winRate.toFixed(1)}%</TableCell>
                          <TableCell className={`text-right ${m.profit >= 0 ? "text-green-500" : "text-red-500"}`}>
                            {formatCurrency(m.profit)}
                          </TableCell>
                          <TableCell className={`text-right ${m.roi >= 0 ? "text-green-500" : "text-red-500"}`}>
                            {formatPercent(m.roi)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </div>
            ))}
          </AccordionContent>
        </AccordionItem>
      ))}
    </Accordion>
  );
}
