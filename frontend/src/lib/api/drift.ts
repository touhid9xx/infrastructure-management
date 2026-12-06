import * as z from "zod";
import { useQuery } from "@tanstack/react-query";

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
};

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
