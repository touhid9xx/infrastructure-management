import * as z from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api/client";

/**
 * Drift findings contract (backend drift routes land with reconcile/F6;
 * F5 consumes it behind the drift badge with Playwright-mocked payloads):
 *   GET /api/v1/drift?node_id=<uuid> -> DriftFinding[] (unresolved when
 *   resolved_at is null). desired/actual are arbitrary JSON (field values).
 */
export const driftFindingSchema = z.object({
  id: z.uuid(),
  node_id: z.uuid(),
  capability: z.string(),
  field: z.string(),
  desired: z.unknown(),
  actual: z.unknown(),
  severity: z.enum(["info", "warn", "critical"]),
  detected_at: z.string(),
  resolved_at: z.string().nullable(),
});
export type DriftFinding = z.infer<typeof driftFindingSchema>;

export const driftKeys = {
  node: (nodeId: string) => ["drift", "node", nodeId] as const,
  list: (nodeId?: string) => ["drift", "list", nodeId ?? ""] as const,
};

export const resolveDriftResponseSchema = z.object({
  finding: driftFindingSchema,
  provisioning_request_id: z.uuid().nullable(),
});
export type ResolveDriftResponse = z.infer<typeof resolveDriftResponseSchema>;

export function fetchDriftFindings(
  nodeId: string,
  signal?: AbortSignal,
): Promise<DriftFinding[]> {
  return apiFetch(
    `/api/v1/drift?node_id=${encodeURIComponent(nodeId)}`,
    z.array(driftFindingSchema),
    { signal },
  );
}

export function useDriftFindings(nodeId: string) {
  return useQuery({
    queryKey: driftKeys.node(nodeId),
    queryFn: ({ signal }) => fetchDriftFindings(nodeId, signal),
  });
}

export function fetchAllDriftFindings(signal?: AbortSignal): Promise<DriftFinding[]> {
  return apiFetch("/api/v1/drift", z.array(driftFindingSchema), { signal });
}

export function useDriftList() {
  return useQuery({
    queryKey: driftKeys.list(),
    queryFn: ({ signal }) => fetchAllDriftFindings(signal),
  });
}

export type DriftResolution = "accept_actual" | "enforce_desired";

export function resolveDriftFinding(
  findingId: string,
  resolution: DriftResolution,
): Promise<ResolveDriftResponse> {
  return apiFetch(`/api/v1/drift/${findingId}/resolve`, resolveDriftResponseSchema, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ resolution }),
  });
}

export function useResolveDrift() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, resolution }: { id: string; resolution: DriftResolution }) =>
      resolveDriftFinding(id, resolution),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["drift"] });
      void queryClient.invalidateQueries({ queryKey: ["requests"] });
    },
  });
}
