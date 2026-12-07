import type { Metadata } from "next";
import type { ReactNode } from "react";
import Link from "next/link";
import { Network } from "lucide-react";

import { AppNav } from "@/components/app-nav";
import { AssistantDrawer } from "@/components/assistant/assistant-drawer";
import { Providers } from "@/components/providers";
import { ThemeToggle } from "@/components/theme-toggle";

import "./globals.css";

export const metadata: Metadata = {
  title: "IT Infrastructure Management Platform",
  description:
    "Capability-based management of network, OS, virtualization, and storage resources.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <Providers>
          <header className="glass sticky top-0 z-40">
            <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
              <div className="flex items-center gap-2.5">
                <span className="hero-gradient inline-flex size-9 items-center justify-center rounded-lg text-white shadow">
                  <Network aria-hidden="true" className="size-5" />
                </span>
                <span className="leading-tight">
                  <span className="block text-sm font-bold tracking-tight">Infra Platform</span>
                  <span className="block text-xs text-muted-foreground">
                    Network · Compute · Storage · OS
                  </span>
                </span>
              </div>
              <div className="flex items-center gap-2">
                <AssistantDrawer />
                <ThemeToggle />
              </div>
            </div>
          </header>
          <nav
            aria-label="Primary mobile"
            className="flex gap-1 overflow-x-auto border-b border-border px-4 py-2 lg:hidden"
          >
            {[
              { label: "Dashboard", href: "/" },
              { label: "Inventory", href: "/inventory" },
              { label: "Wi-Fi", href: "/wifi-clients" },
              { label: "Requests", href: "/requests" },
              { label: "Drift", href: "/drift" },
            ].map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="rounded-full bg-muted px-3 py-1 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors hover:bg-accent/60 hover:text-foreground"
              >
                {item.label}
              </Link>
            ))}
          </nav>
          <div className="mx-auto flex w-full max-w-7xl">
            <aside className="sticky top-16 hidden h-[calc(100vh-4rem)] w-56 shrink-0 border-r border-border lg:block">
              <AppNav />
            </aside>
            <main className="min-w-0 flex-1">{children}</main>
          </div>
        </Providers>
      </body>
    </html>
  );
}
