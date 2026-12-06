"use client";

import { useState } from "react";
import { AlertTriangle, Inbox, LoaderCircle, RotateCcw } from "lucide-react";

import { InventoryTable } from "@/components/inventory/inventory-table";
import { Button } from "@/components/ui/button";
import { useInventory } from "@/lib/api/inventory";

/**
 * Live inventory (F3): TanStack Query over GET /api/v1/inventory with
 * tenant/capability filters wired to the query-key factory.
 * Async surfaces: loading (skeleton) / error (+retry) / empty / success.
 * The skeleton/empty preview toggles from F2 remain as state previews.
 */
export function InventoryPageClient() {
  const [tenantId, setTenantId] = useState("");
  const [capability, setCapability] = useState("");
  const [showSkeleton, setShowSkeleton] = useState(false);
  const [showEmpty, setShowEmpty] = useState(false);

  const { data, status, error, refetch } = useInventory({
    tenantId: tenantId.trim() || undefined,
    capability: capability || undefined,
  });

  const effectiveEmpty = showEmpty || (status === "success" && (data?.length ?? 0) === 0);

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <label className="sr-only" htmlFor="inventory-filter-capability">
          Filter by capability
        </label>
        <select
          id="inventory-filter-capability"
          data-testid="inventory-filter-capability"
          value={capability}
          onChange={(event) => setCapability(event.target.value)}
          className="h-9 rounded-md border border-input bg-background px-2 text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        >
          <option value="">All capabilities</option>
          <option value="net">NET — Network</option>
          <option value="compute">HYP — Virtualization</option>
          <option value="san">SAN — Block storage</option>
          <option value="nas">NAS — File storage</option>
          <option value="os">OS — Operating systems</option>
        </select>

        <label className="sr-only" htmlFor="inventory-filter-tenant">
          Filter by tenant
        </label>
        <input
          id="inventory-filter-tenant"
          data-testid="inventory-filter-tenant"
          type="text"
          value={tenantId}
          onChange={(event) => setTenantId(event.target.value)}
          placeholder="Filter by tenant id"
          className="h-9 rounded-md border border-input bg-background px-3 text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        />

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

      {showSkeleton || status === "pending" ? (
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
      ) : status === "error" ? (
        <div
          data-testid="inventory-error"
          className="glass flex flex-col items-center rounded-xl border-l-4 px-6 py-16 text-center"
          style={{ borderLeftColor: "var(--destructive)" }}
        >
          <AlertTriangle aria-hidden="true" className="size-10 text-destructive" />
          <h2 className="mt-4 text-lg font-semibold">Couldn&apos;t load inventory</h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            {error instanceof Error ? error.message : "The inventory API returned an error."}
          </p>
          <Button
            type="button"
            variant="outline"
            className="mt-5"
            data-testid="inventory-retry"
            onClick={() => void refetch()}
          >
            <RotateCcw aria-hidden="true" />
            Retry
          </Button>
        </div>
      ) : effectiveEmpty ? (
        <div
          data-testid="inventory-empty"
          className="glass flex flex-col items-center rounded-xl px-6 py-16 text-center"
        >
          <Inbox aria-hidden="true" className="size-10 text-muted-foreground" />
          <h2 className="mt-4 text-lg font-semibold">No infrastructure nodes yet</h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            Nothing matches the current filters. Try a different tenant or capability.
          </p>
        </div>
      ) : (
        <InventoryTable nodes={data ?? []} />
      )}
    </div>
  );
}
