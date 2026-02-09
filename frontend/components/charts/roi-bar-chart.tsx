"use client";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import { getBookColor } from "@/lib/utils";
import type { BookStatus } from "@/lib/types";

export function ROIBarChart({ data }: { data: BookStatus[] }) {
  const chartData = data.map((b) => ({
    name: b.name,
    roi: b.roi,
    color: getBookColor(b.name),
  }));

  return (
    <ResponsiveContainer width="100%" height={300}>
      <BarChart data={chartData}>
        <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
        <XAxis dataKey="name" stroke="#71717a" fontSize={11} />
        <YAxis
          stroke="#71717a"
          fontSize={11}
          tickFormatter={(v: number) => `${v}%`}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: "#1a1a2e",
            border: "1px solid #27272a",
            borderRadius: "8px",
            fontSize: 12,
          }}
          formatter={(value: number) => [`${value.toFixed(1)}%`, "ROI"]}
        />
        <Bar dataKey="roi" radius={[4, 4, 0, 0]}>
          {chartData.map((entry, index) => (
            <Cell key={index} fill={entry.color} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
