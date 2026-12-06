import * as z from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api/client";
import { capabilitySchema } from "@/lib/api/inventory";

/**
 * Provisioning-request API contract (B4 routes_requests):
 *   POST /api/v1/requests            -> 202 SubmitRequestResponse
 *   POST /api/v1/requests/{id}/approve -> 202 SubmitRequestResponse
 *   POST /api/v1/requests/{id}/reject  -> 202 SubmitRequestResponse (F4 contract;
 *                                        backend reject use case lands in B7 cleanup)
 *   GET  /api/v1/requests?tenant_id=&state= -> ProvisioningRequest[]
 *   GET  /api/v1/requests/{id}       -> ProvisioningRequest
 */
export const requestStateSchema = z.enum([
  "PENDING_APPROVAL",
  "APPROVING",
  "PROVISIONING",
  "COMPLETED",
  "FAILED",
  "REJECTED",
]);
export type RequestState = z.infer<typeof requestStateSchema>;

export const submitRequestBodySchema = z.object({
  tenant_id: z.string().min(1),
  requester: z.string().min(1),
  capability: capabilitySchema,
  vendor: z.string().min(1),
  action: z.string().min(1),
  intent: z.record(z.string(), z.unknown()),
  idempotency_key: z.string().min(1),
  model_version: z.string().optional(),
});
export type SubmitRequestBody = z.infer<typeof submitRequestBodySchema>;

export const submitRequestResponseSchema = z.object({
  request_id: z.uuid(),
  state: requestStateSchema,
  tenant_id: z.string(),
  capability: capabilitySchema,
  vendor: z.string(),
  action: z.string(),
  idempotency_key: z.string(),
  created_at: z.string(),
});
export type SubmitRequestResponse = z.infer<typeof submitRequestResponseSchema>;

export const requestStepSchema = z.object({
  id: z.uuid(),
  step_name: z.string(),
  status: z.string(),
  detail: z.record(z.string(), z.string()),
  started_at: z.string().nullable(),
  finished_at: z.string().nullable(),
});
export type RequestStep = z.infer<typeof requestStepSchema>;

export const provisioningRequestSchema = z.object({
  id: z.uuid(),
  tenant_id: z.string(),
  requester: z.string(),
  capability: capabilitySchema,
  vendor: z.string(),
  action: z.string(),
  intent: z.record(z.string(), z.unknown()),
  state: requestStateSchema,
  idempotency_key: z.string(),
  model_version: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
  steps: z.array(requestStepSchema),
});
export type ProvisioningRequest = z.infer<typeof provisioningRequestSchema>;

export interface RequestListFilters {
  tenantId?: string;
  state?: string;
}

/** TanStack Query key factory for requests (rule 35). */
export const requestKeys = {
  all: ["requests"] as const,
  list: (filters: RequestListFilters) =>
    ["requests", "list", filters.tenantId ?? "", filters.state ?? ""] as const,
  detail: (id: string) => ["requests", "detail", id] as const,
};

function jsonInit(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export function fetchRequests(
  filters: RequestListFilters,
  signal?: AbortSignal,
): Promise<ProvisioningRequest[]> {
  const params = new URLSearchParams();
  if (filters.tenantId) {
    params.set("tenant_id", filters.tenantId);
  }
  if (filters.state) {
    params.set("state", filters.state);
  }
  const query = params.toString();
  return apiFetch(`/api/v1/requests${query ? `?${query}` : ""}`, z.array(provisioningRequestSchema), {
    signal,
  });
}

export function fetchRequest(id: string, signal?: AbortSignal): Promise<ProvisioningRequest> {
  return apiFetch(`/api/v1/requests/${id}`, provisioningRequestSchema, { signal });
}

export function submitProvisioningRequest(
  body: SubmitRequestBody,
): Promise<SubmitRequestResponse> {
  return apiFetch("/api/v1/requests", submitRequestResponseSchema, jsonInit("POST", body));
}

export function approveProvisioningRequest(
  id: string,
  approver: string,
): Promise<SubmitRequestResponse> {
  return apiFetch(
    `/api/v1/requests/${id}/approve`,
    submitRequestResponseSchema,
    jsonInit("POST", { approver }),
  );
}

export function rejectProvisioningRequest(
  id: string,
  approver: string,
): Promise<SubmitRequestResponse> {
  return apiFetch(
    `/api/v1/requests/${id}/reject`,
    submitRequestResponseSchema,
    jsonInit("POST", { approver }),
  );
}

export function useRequests(filters: RequestListFilters) {
  return useQuery({
    queryKey: requestKeys.list(filters),
    queryFn: ({ signal }) => fetchRequests(filters, signal),
  });
}

export function useRequest(id: string) {
  return useQuery({
    queryKey: requestKeys.detail(id),
    queryFn: ({ signal }) => fetchRequest(id, signal),
    refetchInterval: 5_000,
  });
}

export function useSubmitRequest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: submitProvisioningRequest,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: requestKeys.all });
    },
  });
}

export function useApproveRequest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, approver }: { id: string; approver: string }) =>
      approveProvisioningRequest(id, approver),
    onSuccess: (_data, variables) => {
      void queryClient.invalidateQueries({ queryKey: requestKeys.detail(variables.id) });
      void queryClient.invalidateQueries({ queryKey: requestKeys.all });
    },
  });
}

export function useRejectRequest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, approver }: { id: string; approver: string }) =>
      rejectProvisioningRequest(id, approver),
    onSuccess: (_data, variables) => {
      void queryClient.invalidateQueries({ queryKey: requestKeys.detail(variables.id) });
      void queryClient.invalidateQueries({ queryKey: requestKeys.all });
    },
  });
}
