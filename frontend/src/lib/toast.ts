import { toast } from "sonner";

/**
 * Toast consistency (F8 audit): every user-facing outcome goes through
 * these helpers so wording/format stays uniform across the app.
 */
export function toastRequestSubmitted(requestId: string): void {
  toast.success(`Request ${requestId} submitted — pending approval`);
}

export function toastRequestApproved(state: string): void {
  toast.success(`Request approved — state ${state}`);
}

export function toastRequestRejected(state: string): void {
  toast.success(`Request rejected — state ${state}`);
}

export function toastDriftAccepted(): void {
  toast.success("Drift accepted — finding resolved");
}

export function toastDriftEnforced(requestId: string): void {
  toast.success(`Enforcement request ${requestId} created`);
}

export function toastPrefillApplied(): void {
  toast.success("Assistant proposal applied — review and submit");
}

export function toastDeviceJoined(hostname: string): void {
  toast.success(`New device joined: ${hostname}`);
}

export function toastDeviceLeft(hostname: string): void {
  toast.success(`Device left: ${hostname}`);
}

export function toastActionError(context: string, cause: unknown): void {
  toast.error(cause instanceof Error ? cause.message : `${context} failed`);
}
