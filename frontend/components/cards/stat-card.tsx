import type { LucideIcon } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: string;
  delta?: string;
  deltaType?: "up" | "down" | "neutral";
  icon?: LucideIcon;
}

export function StatCard({ label, value, delta, deltaType = "neutral", icon: Icon }: StatCardProps) {
  return (
    <Card>
      <CardContent className="flex items-center gap-4 p-4">
        {Icon && (
          <div className="rounded-lg bg-accent p-2">
            <Icon className="h-5 w-5 text-muted-foreground" />
          </div>
        )}
        <div className="flex-1">
          <p className="text-xs text-muted-foreground">{label}</p>
          <p className="text-2xl font-bold">{value}</p>
          {delta && (
            <p
              className={cn(
                "text-xs",
                deltaType === "up" && "text-green-500",
                deltaType === "down" && "text-red-500",
                deltaType === "neutral" && "text-muted-foreground"
              )}
            >
              {delta}
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
