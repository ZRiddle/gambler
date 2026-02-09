"use client";

import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ZAxis,
} from "recharts";
import type { CLVScatterPoint } from "@/lib/types";

const sportColors: Record<string, string> = {
  Basketball: "#f59e0b",
  Football: "#3b82f6",
  Hockey: "#22c55e",
  Baseball: "#ef4444",
};

export function CLVScatter({ data }: { data: CLVScatterPoint[] }) {
  const sports = Array.from(new Set(data.map((d) => d.sport)));

  return (
    <ResponsiveContainer width="100%" height={350}>
      <ScatterChart>
        <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
        <XAxis
          dataKey="expectedEdge"
          name="Expected Edge"
          stroke="#71717a"
          fontSize={11}
          tickFormatter={(v: number) => `${v.toFixed(0)}%`}
          label={{ value: "Expected Edge %", position: "bottom", offset: -5, fill: "#71717a", fontSize: 11 }}
        />
        <YAxis
          dataKey="actualCLV"
          name="Actual CLV"
          stroke="#71717a"
          fontSize={11}
          tickFormatter={(v: number) => `${v.toFixed(0)}%`}
          label={{ value: "Actual CLV %", angle: -90, position: "insideLeft", fill: "#71717a", fontSize: 11 }}
        />
        <ZAxis range={[30, 30]} />
        <Tooltip
          contentStyle={{
            backgroundColor: "#1a1a2e",
            border: "1px solid #27272a",
            borderRadius: "8px",
            fontSize: 12,
          }}
          formatter={(value: number, name: string) => [`${value.toFixed(2)}%`, name]}
        />
        {sports.map((sport) => (
          <Scatter
            key={sport}
            name={sport}
            data={data.filter((d) => d.sport === sport)}
            fill={sportColors[sport] ?? "#71717a"}
            opacity={0.7}
          />
        ))}
      </ScatterChart>
    </ResponsiveContainer>
  );
}
