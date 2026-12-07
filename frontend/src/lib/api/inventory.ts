import * as z from "zod";
import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api/client";

/**
 * Inventory API contract (B4 implements exactly this):
 *   GET /api/v1/inventory?tenant_id=<str>&capability=<capability>
 *   -> 200 application/json: InventoryNode[] (bare array, no envelope)
 * Zod mirrors the backend Pydantic models at the boundary (rule 37).
 */
export const capabilitySchema = z.enum(["net", "compute", "san", "nas", "os", "wifi"]);
export type CapabilityCode = z.infer<typeof capabilitySchema>;

export const nodeStatusSchema = z.enum(["up", "down", "warn", "unreachable"]);
export type NodeStatusCode = z.infer<typeof nodeStatusSchema>;

export const inventoryNodeSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  vendor: z.string(),
  model: z.string(),
  tenant_id: z.string(),
  mgmt_endpoint: z.string(),
  status: nodeStatusSchema,
  capabilities: z.array(capabilitySchema),
  labels: z.record(z.string(), z.string()),
  created_at: z.string(),
});
export type InventoryNode = z.infer<typeof inventoryNodeSchema>;

export const inventoryListSchema = z.array(inventoryNodeSchema);

export interface InventoryFilters {
  tenantId?: string;
  capability?: string;
}

/** TanStack Query key factory for inventory (rule 35). */
export const inventoryKeys = {
  all: ["inventory"] as const,
  list: (filters: InventoryFilters) =>
    ["inventory", "list", filters.tenantId ?? "", filters.capability ?? ""] as const,
};

export function fetchInventory(
  filters: InventoryFilters,
  signal?: AbortSignal,
): Promise<InventoryNode[]> {
  const params = new URLSearchParams();
  if (filters.tenantId) {
    params.set("tenant_id", filters.tenantId);
  }
  if (filters.capability) {
    params.set("capability", filters.capability);
  }
  const query = params.toString();
  return apiFetch(`/api/v1/inventory${query ? `?${query}` : ""}`, inventoryListSchema, {
    signal,
  });
}

export function useInventory(filters: InventoryFilters) {
  return useQuery({
    queryKey: inventoryKeys.list(filters),
    queryFn: ({ signal }) => fetchInventory(filters, signal),
  });
}

export const nodeRelationshipSchema = z.object({
  id: z.uuid(),
  from_node_id: z.uuid(),
  to_node_id: z.uuid(),
  relationship_type: z.enum(["uplink", "hosts", "exports", "maps", "runs_on"]),
  metadata: z.record(z.string(), z.string()),
});
export type NodeRelationship = z.infer<typeof nodeRelationshipSchema>;

export const nodeKeys = {
  detail: (id: string) => ["inventory", "node", id] as const,
  relationships: (id: string) => ["inventory", "node", id, "relationships"] as const,
};

export function fetchNode(id: string, signal?: AbortSignal): Promise<InventoryNode> {
  return apiFetch(`/api/v1/nodes/${id}`, inventoryNodeSchema, { signal });
}

export function fetchNodeRelationships(
  id: string,
  signal?: AbortSignal,
): Promise<NodeRelationship[]> {
  return apiFetch(
    `/api/v1/nodes/${id}/relationships`,
    z.array(nodeRelationshipSchema),
    { signal },
  );
}

export function useNode(id: string) {
  return useQuery({
    queryKey: nodeKeys.detail(id),
    queryFn: ({ signal }) => fetchNode(id, signal),
  });
}

export function useNodeRelationships(id: string) {
  return useQuery({
    queryKey: nodeKeys.relationships(id),
    queryFn: ({ signal }) => fetchNodeRelationships(id, signal),
  });
}
