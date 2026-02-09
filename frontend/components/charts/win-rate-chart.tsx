"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import type { ProfitCurvePoint } from "@/lib/types";

export function WinRateChart({ data }: { data: ProfitCurvePoint[] }) {
  const chartData = data.map((p) => ({
    date: p.date,
    winRate: p.bets > 0 ? Math.round((p.wins / p.bets) * 1000) / 10 : 0,
  }));

  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={chartData}>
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
          domain={[30, 80]}
          tickFormatter={(v: number) => `${v}%`}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: "#1a1a2e",
            border: "1px solid #27272a",
            borderRadius: "8px",
            fontSize: 12,
          }}
          formatter={(value: number) => [`${value.toFixed(1)}%`, "Win Rate"]}
          labelFormatter={(label: string) => `Date: ${label}`}
        />
        <Line
          type="monotone"
          dataKey="winRate"
          stroke="#a855f7"
          strokeWidth={2}
          dot={false}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
