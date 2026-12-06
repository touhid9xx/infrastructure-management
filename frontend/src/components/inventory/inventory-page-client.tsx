"use client";

import { useState } from "react";
import { Inbox, LoaderCircle } from "lucide-react";

import { InventoryTable } from "@/components/inventory/inventory-table";
import { Button } from "@/components/ui/button";
import type { InventoryNode } from "@/lib/mock/inventory";

/**
 * F2 static-shell states: table (default) / skeleton preview / empty preview.
 * The two toggles exist so Playwright can assert every state headlessly;
 * F3 replaces the mock prop with the live TanStack Query result (same
 * loading/error/empty/success surfaces, real data).
 */
export function InventoryPageClient({ nodes }: { nodes: InventoryNode[] }) {
  const [showSkeleton, setShowSkeleton] = useState(false);
  const [showEmpty, setShowEmpty] = useState(false);

  const effectiveEmpty = showEmpty || nodes.length === 0;

  return (
    <div>
      <div className="mb-4 flex flex-wrap gap-2">
        <Button
          type="button"
          variant="outline"
          data-testid="inventory-skeleton-toggle"
          aria-pressed={showSkeleton}
          onClick={() => setShowSkeleton((value) => !value)}
        >
          <LoaderCircle aria-hidden="true" className={showSkeleton ? "animate-spin" : undefined} />
          {showSkeleton ? "Hide skeleton" : "Show skeleton"}
        </Button>
        <Button
          type="button"
          variant="outline"
          data-testid="inventory-empty-toggle"
          aria-pressed={showEmpty}
          onClick={() => setShowEmpty((value) => !value)}
        >
          {showEmpty ? "Show nodes" : "Preview empty state"}
        </Button>
      </div>

      {showSkeleton ? (
        <div data-testid="inventory-skeleton" aria-busy="true" className="glass rounded-xl p-4">
          {[0, 1, 2, 3].map((row) => (
            <div key={row} className="mb-3 flex animate-pulse gap-3 last:mb-0">
              <div className="h-5 w-32 rounded bg-muted" />
              <div className="h-5 w-24 rounded bg-muted" />
              <div className="h-5 w-16 rounded bg-muted" />
              <div className="h-5 flex-1 rounded bg-muted" />
            </div>
          ))}
        </div>
      ) : effectiveEmpty ? (
        <div
          data-testid="inventory-empty"
          className="glass flex flex-col items-center rounded-xl px-6 py-16 text-center"
        >
          <Inbox aria-hidden="true" className="size-10 text-muted-foreground" />
          <h2 className="mt-4 text-lg font-semibold">No infrastructure nodes yet</h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            Nothing matches the current inventory view. Nodes appear here once the live API is
            wired in FRONTEND-F3.
          </p>
          <Button type="button" className="mt-5" disabled>
            Add node (F3)
          </Button>
        </div>
      ) : (
        <InventoryTable nodes={nodes} />
      )}
    </div>
  );
}
