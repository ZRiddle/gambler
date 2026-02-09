"use client";

import {
  Activity,
  TrendingUp,
  BookOpen,
  Target,
  FlaskConical,
  Brain,
  LineChart,
} from "lucide-react";
import { NavItem } from "./nav-item";
import { Separator } from "@/components/ui/separator";

const navItems = [
  { href: "/", label: "Home", icon: Activity },
  { href: "/performance", label: "Performance", icon: TrendingUp },
  { href: "/books", label: "Books", icon: BookOpen },
  { href: "/sports", label: "Sports", icon: Target },
  { href: "/shadow", label: "Shadow", icon: FlaskConical },
  { href: "/ml", label: "ML", icon: Brain },
  { href: "/clv", label: "CLV", icon: LineChart },
];

export function Sidebar() {
  return (
    <aside className="fixed left-0 top-0 z-30 hidden h-screen w-56 border-r border-border bg-card md:block">
      <div className="flex h-14 items-center px-4">
        <span className="text-lg font-bold tracking-tight">
          EV<span className="text-primary">FrontRunner</span>
        </span>
      </div>
      <Separator />
      <nav className="flex flex-col gap-1 p-3">
        {navItems.map((item) => (
          <NavItem key={item.href} {...item} />
        ))}
      </nav>
    </aside>
  );
}
