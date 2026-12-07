"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bot, ClipboardList, LayoutDashboard, Server, TriangleAlert, Wifi } from "lucide-react";

import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { label: "Dashboard", href: "/" as string | null, icon: LayoutDashboard, badge: null },
  { label: "Inventory", href: "/inventory" as string | null, icon: Server, badge: null },
  { label: "Wi-Fi clients", href: "/wifi-clients" as string | null, icon: Wifi, badge: null },
  { label: "Requests", href: "/requests" as string | null, icon: ClipboardList, badge: null },
  { label: "Drift", href: "/drift" as string | null, icon: TriangleAlert, badge: null },
  { label: "Assistant", href: null, icon: Bot, badge: "drawer" },
] as const;

/** Dashboard sidebar: enabled routes are real links; future stages render disabled with their stage badge. */
export function AppNav() {
  const pathname = usePathname();

  return (
    <nav aria-label="Primary" className="flex flex-col gap-1 p-3">
      {NAV_ITEMS.map((item) => {
        const active = item.href !== null && pathname === item.href;
        const className = cn(
          "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
          active
            ? "bg-primary text-primary-foreground shadow"
            : "text-muted-foreground hover:bg-accent/60 hover:text-foreground",
          item.href === null && "cursor-not-allowed opacity-50 hover:bg-transparent",
        );
        const content = (
          <>
            <item.icon aria-hidden="true" className="size-4 shrink-0" />
            <span className="flex-1">{item.label}</span>
            {item.badge !== null && (
              <span className="rounded-full bg-muted px-1.5 py-0.5 text-[10px] font-bold text-muted-foreground">
                {item.badge}
              </span>
            )}
          </>
        );

        return item.href !== null ? (
          <Link key={item.label} href={item.href} className={className} aria-current={active ? "page" : undefined}>
            {content}
          </Link>
        ) : (
          <span key={item.label} className={className} aria-disabled="true">
            {content}
          </span>
        );
      })}
    </nav>
  );
}
