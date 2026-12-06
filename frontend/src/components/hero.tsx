"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** Capability chips (design system §4): NET/HYP/SAN/NAS/OS coloured badges. */
const CAPABILITIES = [
  { code: "NET", label: "Network", className: "bg-primary text-primary-foreground" },
  { code: "HYP", label: "Virtualization", className: "bg-accent text-accent-foreground" },
  { code: "SAN", label: "Block storage", className: "bg-success text-white dark:text-emerald-950" },
  { code: "NAS", label: "File storage", className: "bg-warning text-amber-950" },
  { code: "OS", label: "Operating systems", className: "bg-destructive text-destructive-foreground" },
] as const;

export function Hero() {
  return (
    <section data-testid="hero" className="relative overflow-hidden">
      <div aria-hidden="true" className="hero-gradient absolute inset-0 opacity-90" />
      <div aria-hidden="true" className="absolute inset-0 bg-background/55 dark:bg-background/70" />
      <div className="relative mx-auto max-w-6xl px-4 py-20 sm:px-6 sm:py-28">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, ease: "easeOut" }}
          className="max-w-3xl"
        >
          <p className="text-sm font-semibold tracking-widest text-primary uppercase">
            IT Infrastructure Management
          </p>
          <h1 className="mt-4 text-4xl font-bold tracking-tight text-foreground sm:text-6xl">
            Provision networks, compute, and storage — through one approval gate.
          </h1>
          <p className="mt-5 max-w-2xl text-lg text-muted-foreground">
            Operators submit provisioning requests that flow through approval, then execute via
            vendor adapters. Live metrics and drift stream to this UI in real time.
          </p>

          <div className="mt-7 flex flex-wrap items-center gap-3">
            <Button size="lg" asChild>
              <Link href="/inventory">
                View inventory
                <ArrowRight aria-hidden="true" />
              </Link>
            </Button>
            <span className="text-sm text-muted-foreground">Static mock in F2 — live API in F3</span>
          </div>

          <ul aria-label="Platform capabilities" className="mt-10 flex flex-wrap gap-2">
            {CAPABILITIES.map((capability) => (
              <li
                key={capability.code}
                className={cn(
                  "inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-semibold shadow-sm",
                  capability.className,
                )}
              >
                <span>{capability.code}</span>
                <span className="font-normal opacity-80">{capability.label}</span>
              </li>
            ))}
          </ul>
        </motion.div>
      </div>
    </section>
  );
}
