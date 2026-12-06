"use client";

import { AlertTriangle, Inbox, RotateCcw } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { useDriftList, useResolveDrift, type DriftResolution } from "@/lib/api/drift";
import { cn } from "@/lib/utils";

const SEVERITY_ACCENT: Record<string, string> = {
  critical: "var(--destructive)",
  warn: "var(--warning)",
  info: "var(--muted-foreground)",
};

function formatValue(value: unknown): string {
  return typeof value === "string" ? value : JSON.stringify(value);
}

/**
 * Drift findings (F6): open findings with accept-actual / enforce-desired
 * actions. Enforce creates a provisioning request through the normal
 * pipeline (backend resolve_drift) — never executes directly here.
 */
export function DriftListPanel() {
  const { data, status, error, refetch } = useDriftList();
  const resolve = useResolveDrift();

  const openFindings = (data ?? []).filter((finding) => finding.resolved_at === null);

  const onResolve = async (id: string, resolution: DriftResolution): Promise<void> => {
    try {
      const result = await resolve.mutateAsync({ id, resolution });
      if (resolution === "accept_actual") {
        toast.success("Drift accepted — finding resolved");
      } else if (result.provisioning_request_id) {
        toast.success(
          `Enforcement request ${result.provisioning_request_id} created`,
        );
      }
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "Drift action failed");
    }
  };

  return (
    <section aria-label="Drift findings" className="glass rounded-xl p-5">
      <h2 className="font-semibold">Drift findings</h2>

      {status === "pending" && (
        <div data-testid="drift-skeleton" aria-busy="true" className="mt-4">
          {[0, 1].map((row) => (
            <div key={row} className="mb-3 h-16 animate-pulse rounded-lg bg-muted" />
          ))}
        </div>
      )}

      {status === "error" && (
        <div
          data-testid="drift-error"
          className="mt-4 flex items-center gap-3 text-sm text-muted-foreground"
        >
          <AlertTriangle aria-hidden="true" className="size-5 text-destructive" />
          <span>{error instanceof Error ? error.message : "Drift findings unavailable."}</span>
          <Button type="button" variant="outline" size="sm" onClick={() => void refetch()}>
            <RotateCcw aria-hidden="true" />
            Retry
          </Button>
        </div>
      )}

      {status === "success" && openFindings.length === 0 && (
        <div
          data-testid="drift-empty"
          className="mt-4 flex items-center gap-3 text-sm text-muted-foreground"
        >
          <Inbox aria-hidden="true" className="size-5" />
          No open drift findings — infrastructure matches desired state.
        </div>
      )}

      {status === "success" && openFindings.length > 0 && (
        <ul data-testid="drift-list" className="mt-4 flex flex-col gap-3">
          {openFindings.map((finding) => {
            const busy = resolve.isPending && resolve.variables?.id === finding.id;
            return (
              <li
                key={finding.id}
                className="rounded-lg border border-border border-l-4 bg-background/60 p-4"
                style={{ borderLeftColor: SEVERITY_ACCENT[finding.severity] ?? "var(--border)" }}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-secondary px-2.5 py-0.5 text-xs font-bold text-secondary-foreground uppercase">
                    {finding.severity}
                  </span>
                  <span className="font-medium">{finding.field}</span>
                  <span className="text-sm text-muted-foreground">
                    {finding.capability} · node {finding.node_id.slice(0, 8)}…
                  </span>
                </div>
                <p className="mt-2 font-mono text-xs break-all text-muted-foreground">
                  desired: {formatValue(finding.desired)} · actual: {formatValue(finding.actual)}
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    data-testid="drift-accept-actual"
                    disabled={busy}
                    onClick={() => void onResolve(finding.id, "accept_actual")}
                  >
                    Accept actual
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    data-testid="drift-enforce-desired"
                    disabled={busy}
                    onClick={() => void onResolve(finding.id, "enforce_desired")}
                  >
                    Enforce desired
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
