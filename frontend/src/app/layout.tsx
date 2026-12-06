import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Network } from "lucide-react";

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
              <ThemeToggle />
            </div>
          </header>
          <main>{children}</main>
        </Providers>
      </body>
    </html>
  );
}
