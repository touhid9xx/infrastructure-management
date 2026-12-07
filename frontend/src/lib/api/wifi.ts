import * as z from "zod";
import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api/client";

/**
 * Wi-Fi clients contract (BACKEND-B9 implements GET /api/v1/wifi/clients).
 * Field-for-field the B8 domain WiFiClient entity.
 */
export const wifiClientSchema = z.object({
  mac_address: z.string(),
  ip_address: z.string(),
  hostname: z.string(),
  connected_at: z.string(),
  signal_strength: z.number(),
  ap_id: z.uuid(),
});
export type WiFiClient = z.infer<typeof wifiClientSchema>;

export const wifiClientsResponseSchema = z.array(wifiClientSchema);

/** TanStack Query key factory for Wi-Fi clients (F9). */
export const wifiKeys = {
  all: ["wifi"] as const,
  clients: () => ["wifi", "clients"] as const,
};

export function fetchWifiClients(signal?: AbortSignal): Promise<WiFiClient[]> {
  return apiFetch("/api/v1/wifi/clients", wifiClientsResponseSchema, { signal });
}

/**
 * F9: mock-backed query (same key + schema as the live hook in F10).
 * The mock lives in lib/mock/wifi-clients.ts and is Zod-parsed here so the
 * table renders through exactly the boundary validation the API will use.
 */
export function useWifiClients() {
  return useQuery({
    queryKey: wifiKeys.clients(),
    queryFn: async ({ signal }) => {
      const { MOCK_WIFI_CLIENTS } = await import("@/lib/mock/wifi-clients");
      void signal;
      return wifiClientsResponseSchema.parse(MOCK_WIFI_CLIENTS);
    },
  });
}
