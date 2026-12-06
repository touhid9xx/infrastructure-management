import { cn } from "@/lib/utils";
import type { RequestState } from "@/lib/api/requests";

const STATE_STYLES: Record<RequestState, string> = {
  PENDING_APPROVAL: "bg-warning text-amber-950",
  APPROVING: "bg-accent text-accent-foreground",
  PROVISIONING: "bg-primary text-primary-foreground",
  COMPLETED: "bg-success text-white dark:text-emerald-950",
  FAILED: "bg-destructive text-destructive-foreground",
  REJECTED: "bg-muted text-muted-foreground",
};

/** Request state badge (design tokens per state). */
export function StateBadge({ state }: { state: RequestState }) {
  return (
    <span
      data-testid="request-state-badge"
      className={cn(
        "inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-bold tracking-wide shadow-sm",
        STATE_STYLES[state],
      )}
    >
      {state}
    </span>
  );
}
