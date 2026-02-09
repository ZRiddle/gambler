"use client";

import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const titles: Record<string, string> = {
  "/": "Active Bets",
  "/performance": "Performance",
  "/books": "Sportsbooks",
  "/sports": "Sports Breakdown",
  "/shadow": "Shadow Strategies",
  "/ml": "ML Models",
  "/clv": "CLV Analysis",
};

export function Header({ isConnected }: { isConnected: boolean }) {
  const pathname = usePathname();
  const title = titles[pathname] ?? "Dashboard";

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-border bg-background/80 px-6 backdrop-blur">
      <h1 className="text-lg font-semibold">{title}</h1>
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <span
          className={cn(
            "h-2 w-2 rounded-full",
            isConnected ? "bg-green-500" : "bg-red-500"
          )}
        />
        {isConnected ? "Live" : "Disconnected"}
      </div>
    </header>
  );
}
