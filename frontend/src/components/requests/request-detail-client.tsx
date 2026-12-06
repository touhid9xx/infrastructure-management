"use client";

import { AlertTriangle, Check, LoaderCircle, RotateCcw } from "lucide-react";
import { toast } from "sonner";

import { StateBadge } from "@/components/requests/state-badge";
import { Button } from "@/components/ui/button";
import {
  useApproveRequest,
  useRejectRequest,
  useRequest,
  type ProvisioningRequest,
  type RequestState,
} from "@/lib/api/requests";
import { cn } from "@/lib/utils";

const FLOW_STATES: RequestState[] = [
  "PENDING_APPROVAL",
  "APPROVING",
  "PROVISIONING",
  "COMPLETED",
];

const FLOW_LABELS: Record<string, string> = {
  PENDING_APPROVAL: "Pending approval",
  APPROVING: "Approving",
  PROVISIONING: "Provisioning",
  COMPLETED: "Completed",
  FAILED: "Failed",
  REJECTED: "Rejected",
};

/** Approver identity until real auth lands — must differ from the requester. */
const APPROVER = "bob@example.com";

function Stepper({ state }: { state: RequestState }) {
  const isErrorTerminal = state === "FAILED" || state === "REJECTED";
  const currentIndex = FLOW_STATES.indexOf(state);
  const steps: { label: string; stepState: "done" | "current" | "upcoming" | "error" }[] =
    FLOW_STATES.map((flowState, index) => ({
      label: FLOW_LABELS[flowState] ?? flowState,
      stepState:
        index < currentIndex || (isErrorTerminal && index < Math.max(currentIndex, 0))
          ? "done"
          : index === currentIndex && !isErrorTerminal
            ? "current"
            : "upcoming",
    }));
  if (isErrorTerminal) {
    steps.push({ label: FLOW_LABELS[state] ?? state, stepState: "error" });
  }

  return (
    <ol
      data-testid="request-stepper"
      aria-label="Request progress"
      className="flex flex-wrap items-start gap-2 sm:gap-0"
    >
      {steps.map((step, index) => (
        <li
          key={`${step.label}-${index}`}
          data-testid="request-step"
          data-state={step.stepState}
          aria-current={step.stepState === "current" ? "step" : undefined}
          className="flex items-center gap-2 sm:flex-1 sm:last:flex-none"
        >
          <span
            aria-hidden="true"
            className={cn(
              "inline-flex size-8 shrink-0 items-center justify-center rounded-full text-xs font-bold shadow-sm",
              step.stepState === "done" && "bg-success text-white dark:text-emerald-950",
              step.stepState === "current" && "bg-primary text-primary-foreground",
              step.stepState === "upcoming" && "bg-muted text-muted-foreground",
              step.stepState === "error" && "bg-destructive text-destructive-foreground",
            )}
          >
            {step.stepState === "done" ? (
              <Check className="size-4" />
            ) : step.stepState === "current" ? (
              <LoaderCircle className="size-4 animate-spin" />
            ) : (
              index + 1
            )}
          </span>
          <span
            className={cn(
              "text-sm whitespace-nowrap",
              step.stepState === "current" && "font-semibold",
              step.stepState === "upcoming" && "text-muted-foreground",
            )}
          >
            {step.label}
          </span>
          {index < steps.length - 1 && (
            <span aria-hidden="true" className="mx-1 hidden h-px flex-1 bg-border sm:block" />
          )}
        </li>
      ))}
    </ol>
  );
}

function DetailRows({ request }: { request: ProvisioningRequest }) {
  const rows: [string, string][] = [
    ["Tenant", request.tenant_id],
    ["Requester", request.requester],
    ["Capability", request.capability],
    ["Vendor", request.vendor],
    ["Action", request.action],
    ["Idempotency key", request.idempotency_key],
    ["Model version", request.model_version || "—"],
    ["Created", request.created_at],
    ["Updated", request.updated_at],
  ];
  return (
    <dl className="glass grid gap-x-6 gap-y-3 rounded-xl p-5 sm:grid-cols-2">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
            {label}
          </dt>
          <dd className="mt-0.5 font-mono text-sm break-all">{value}</dd>
        </div>
      ))}
      <div className="sm:col-span-2">
        <dt className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
          Intent
        </dt>
        <dd className="mt-0.5">
          <pre className="overflow-x-auto rounded-md bg-muted p-3 font-mono text-xs">
            {JSON.stringify(request.intent, null, 2)}
          </pre>
        </dd>
      </div>
    </dl>
  );
}

export function RequestDetailClient({ id }: { id: string }) {
  const { data, status, error, refetch } = useRequest(id);
  const approve = useApproveRequest();
  const reject = useRejectRequest();

  if (status === "pending") {
    return (
      <div data-testid="request-detail-skeleton" aria-busy="true" className="glass rounded-xl p-5">
        {[0, 1, 2].map((row) => (
          <div key={row} className="mb-3 h-5 animate-pulse rounded bg-muted last:mb-0" />
        ))}
      </div>
    );
  }

  if (status === "error" || data === undefined) {
    return (
      <div
        data-testid="request-detail-error"
        className="glass flex flex-col items-center rounded-xl px-6 py-12 text-center"
      >
        <AlertTriangle aria-hidden="true" className="size-9 text-destructive" />
        <p className="mt-3 text-sm font-medium">Couldn&apos;t load this request</p>
        <p className="mt-1 max-w-md text-sm text-muted-foreground">
          {error instanceof Error ? error.message : "The requests API returned an error."}
        </p>
        <Button
          type="button"
          variant="outline"
          className="mt-4"
          data-testid="request-detail-retry"
          onClick={() => void refetch()}
        >
          <RotateCcw aria-hidden="true" />
          Retry
        </Button>
      </div>
    );
  }

  const canDecide = data.state === "PENDING_APPROVAL";

  const onApprove = async (): Promise<void> => {
    try {
      const result = await approve.mutateAsync({ id: data.id, approver: APPROVER });
      toast.success(`Request approved — state ${result.state}`);
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "Approval failed");
    }
  };

  const onReject = async (): Promise<void> => {
    try {
      const result = await reject.mutateAsync({ id: data.id, approver: APPROVER });
      toast.success(`Request rejected — state ${result.state}`);
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "Rejection failed");
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold tracking-tight">
          {data.action} <span className="text-muted-foreground">on {data.vendor}</span>
        </h1>
        <StateBadge state={data.state} />
      </div>

      <div className="glass rounded-xl p-5">
        <Stepper state={data.state} />
      </div>

      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          data-testid="request-approve"
          disabled={!canDecide || approve.isPending}
          onClick={() => void onApprove()}
        >
          {approve.isPending ? "Approving…" : "Approve"}
        </Button>
        <Button
          type="button"
          variant="outline"
          data-testid="request-reject"
          disabled={!canDecide || reject.isPending}
          onClick={() => void onReject()}
        >
          {reject.isPending ? "Rejecting…" : "Reject"}
        </Button>
        {!canDecide && (
          <span className="self-center text-sm text-muted-foreground">
            This request is already {data.state.toLowerCase().replaceAll("_", " ")}.
          </span>
        )}
      </div>

      <DetailRows request={data} />
    </div>
  );
}
