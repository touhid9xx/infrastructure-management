import * as z from "zod";
import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api/client";

/**
 * Inventory API contract (B4 implements exactly this):
 *   GET /api/v1/inventory?tenant_id=<str>&capability=<capability>
 *   -> 200 application/json: InventoryNode[] (bare array, no envelope)
 * Zod mirrors the backend Pydantic models at the boundary (rule 37).
 */
export const capabilitySchema = z.enum(["net", "compute", "san", "nas", "os"]);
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
