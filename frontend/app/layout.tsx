import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Providers } from "./providers";
import { DashboardShell } from "@/components/layout/dashboard-shell";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "EVFrontRunner Dashboard",
  description: "Automated sports betting dashboard",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className={inter.className}>
        <Providers>
          <DashboardShell>{children}</DashboardShell>
        </Providers>
      </body>
    </html>
  );
}
