"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity } from "lucide-react";

import { API_BASE_URL, fetchHealth, healthKeys } from "@/lib/api/client";
import { cn } from "@/lib/utils";

/**
 * Live API liveness via TanStack Query + the typed client (F1 proof that
 * providers + NEXT_PUBLIC_API_BASE_URL wiring works end to end).
 */
export function ApiStatusCard() {
  const { status, data } = useQuery({
    queryKey: healthKeys.all,
    queryFn: ({ signal }) => fetchHealth(signal),
    retry: false,
    refetchInterval: 15_000,
  });

  const healthy = status === "success" && data?.status === "ok";

  return (
    <div data-testid="api-status" className="glass rounded-xl p-5">
      <div className="flex items-center gap-2">
        <Activity aria-hidden="true" className="size-5 text-primary" />
        <h2 className="text-base font-semibold">API connection</h2>
      </div>
      <p className="mt-3 flex items-center gap-2 text-sm text-muted-foreground">
        <span
          aria-hidden="true"
          className={cn(
            "inline-block size-2.5 rounded-full",
            status === "pending" && "animate-pulse bg-warning",
            healthy && "animate-pulse bg-success",
            status === "error" && "bg-destructive",
          )}
        />
        {status === "pending" && <span data-testid="api-status-text">Checking API…</span>}
        {healthy && (
          <span data-testid="api-status-text">
            API healthy · <span className="font-mono text-xs">{API_BASE_URL}</span>
          </span>
        )}
        {status === "error" && (
          <span data-testid="api-status-text">
            API unreachable at <span className="font-mono text-xs">{API_BASE_URL}</span> — is
            uvicorn running?
          </span>
        )}
      </p>
    </div>
  );
}
