"use client";

import { useState } from "react";
import Link from "next/link";
import { AlertTriangle, Inbox, RotateCcw } from "lucide-react";

import { StateBadge } from "@/components/requests/state-badge";
import { SubmitRequestForm } from "@/components/requests/submit-request-form";
import { Button } from "@/components/ui/button";
import { useRequests } from "@/lib/api/requests";

export function RequestsPageClient() {
  const [stateFilter, setStateFilter] = useState("");
  const { data, status, error, refetch } = useRequests({
    state: stateFilter || undefined,
  });

  return (
    <div className="flex flex-col gap-8">
      <SubmitRequestForm />

      <section aria-label="Provisioning requests">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 className="text-lg font-semibold">Requests</h2>
          <select
            aria-label="Filter by state"
            data-testid="requests-filter-state"
            value={stateFilter}
            onChange={(event) => setStateFilter(event.target.value)}
            className="h-9 rounded-md border border-input bg-background px-2 text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
          >
            <option value="">All states</option>
            <option value="PENDING_APPROVAL">Pending approval</option>
            <option value="APPROVING">Approving</option>
            <option value="PROVISIONING">Provisioning</option>
            <option value="COMPLETED">Completed</option>
            <option value="FAILED">Failed</option>
            <option value="REJECTED">Rejected</option>
          </select>
        </div>

        {status === "pending" ? (
          <div data-testid="requests-skeleton" aria-busy="true" className="glass rounded-xl p-4">
            {[0, 1, 2].map((row) => (
              <div key={row} className="mb-3 flex animate-pulse gap-3 last:mb-0">
                <div className="h-5 w-40 rounded bg-muted" />
                <div className="h-5 w-24 rounded bg-muted" />
                <div className="h-5 flex-1 rounded bg-muted" />
              </div>
            ))}
          </div>
        ) : status === "error" ? (
          <div
            data-testid="requests-error"
            className="glass flex flex-col items-center rounded-xl px-6 py-12 text-center"
          >
            <AlertTriangle aria-hidden="true" className="size-9 text-destructive" />
            <p className="mt-3 text-sm font-medium">Couldn&apos;t load requests</p>
            <p className="mt-1 max-w-md text-sm text-muted-foreground">
              {error instanceof Error ? error.message : "The requests API returned an error."}
            </p>
            <Button
              type="button"
              variant="outline"
              className="mt-4"
              data-testid="requests-retry"
              onClick={() => void refetch()}
            >
              <RotateCcw aria-hidden="true" />
              Retry
            </Button>
          </div>
        ) : data.length === 0 ? (
          <div
            data-testid="requests-empty"
            className="glass flex flex-col items-center rounded-xl px-6 py-12 text-center"
          >
            <Inbox aria-hidden="true" className="size-9 text-muted-foreground" />
            <p className="mt-3 text-sm font-medium">No provisioning requests yet</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Submit one with the form above.
            </p>
          </div>
        ) : (
          <ul data-testid="request-list" className="glass divide-y divide-border/60 rounded-xl">
            {data.map((request) => (
              <li key={request.id}>
                <Link
                  href={`/requests/${request.id}`}
                  className="flex flex-wrap items-center gap-3 px-4 py-3 transition-colors hover:bg-accent/10"
                >
                  <span className="font-medium">{request.action}</span>
                  <span className="text-sm text-muted-foreground">
                    {request.vendor} · {request.capability} · {request.tenant_id}
                  </span>
                  <span className="ml-auto">
                    <StateBadge state={request.state} />
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
