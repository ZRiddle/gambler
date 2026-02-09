"use client";

import { Sidebar } from "./sidebar";
import { Header } from "./header";
import { useLiveFeed } from "@/hooks/use-live-feed";
import type { ReactNode } from "react";

export function DashboardShell({ children }: { children: ReactNode }) {
  const { isConnected } = useLiveFeed();

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <div className="flex-1 md:ml-56">
        <Header isConnected={isConnected} />
        <main className="p-6">{children}</main>
      </div>
    </div>
  );
}
