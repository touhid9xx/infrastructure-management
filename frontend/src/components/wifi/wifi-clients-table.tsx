"use client";

import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Inbox, RotateCcw, Wifi } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  parseWifiClientEvent,
  useWifiClients,
  wifiKeys,
  type WiFiClient,
} from "@/lib/api/wifi";
import { connectEventStream } from "@/lib/api/stream";
import { toastDeviceJoined, toastDeviceLeft } from "@/lib/toast";
import { cn } from "@/lib/utils";

const JOINED = "infra.wifi.client_joined";
const LEFT = "infra.wifi.client_left";

function SignalCell({ strength }: { strength: number }) {
  const percent = Math.max(0, Math.min(100, strength + 100));
  return (
    <span className="inline-flex items-center gap-2">
      <span aria-hidden="true" className="h-1.5 w-16 overflow-hidden rounded-full bg-muted">
        <span
          className="block h-full rounded-full"
          style={{
            width: `${percent}%`,
            backgroundColor:
              strength >= -60
                ? "var(--success)"
                : strength >= -75
                  ? "var(--warning)"
                  : "var(--destructive)",
          }}
        />
      </span>
      <span className="font-mono text-xs">{strength} dBm</span>
    </span>
  );
}

function ClientsTable({ clients }: { clients: WiFiClient[] }) {
  return (
    <div className="glass overflow-x-auto rounded-xl">
      <table data-testid="wifi-clients-table" className="w-full min-w-[720px] text-left text-sm">
        <thead>
          <tr className="border-b border-border text-xs tracking-wider text-muted-foreground uppercase">
            <th scope="col" className="px-4 py-3 font-semibold">Hostname</th>
            <th scope="col" className="px-4 py-3 font-semibold">MAC address</th>
            <th scope="col" className="px-4 py-3 font-semibold">IP address</th>
            <th scope="col" className="px-4 py-3 font-semibold">Signal</th>
            <th scope="col" className="px-4 py-3 font-semibold">Connected at</th>
            <th scope="col" className="px-4 py-3 font-semibold">Access point</th>
          </tr>
        </thead>
        <tbody>
          {clients.map((client) => (
            <tr
              key={client.mac_address}
              data-testid="wifi-client-row"
              className="border-b border-border/60 transition-colors last:border-0 hover:bg-accent/10"
            >
              <td className="px-4 py-3 font-semibold">{client.hostname}</td>
              <td className="px-4 py-3 font-mono text-xs">{client.mac_address}</td>
              <td className="px-4 py-3 font-mono text-xs">{client.ip_address}</td>
              <td className="px-4 py-3">
                <SignalCell strength={client.signal_strength} />
              </td>
              <td className="px-4 py-3 font-mono text-xs whitespace-nowrap">
                {client.connected_at.replace("T", " ").replace("Z", "")}
              </td>
              <td className="px-4 py-3 font-mono text-xs">{client.ap_id.slice(0, 8)}…</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Wi-Fi clients surface (F10: live API + SSE-driven cache updates). */
export function WifiClientsPageClient() {
  const { data, status, error, refetch } = useWifiClients();
  const queryClient = useQueryClient();
  const [live, setLive] = useState(false);

  useEffect(() => {
    const close = connectEventStream("/api/v1/wifi/stream", [JOINED, LEFT], parseWifiClientEvent, {
      onOpen: () => setLive(true),
      onError: () => setLive(false),
      onEvent: (client, eventType) => {
        queryClient.setQueryData<WiFiClient[]>(wifiKeys.clients(), (previous) => {
          const current = previous ?? [];
          if (eventType === JOINED) {
            const existing = current.filter((item) => item.mac_address !== client.mac_address);
            return [client, ...existing];
          }
          return current.filter((item) => item.mac_address !== client.mac_address);
        });
        if (eventType === JOINED) {
          toastDeviceJoined(client.hostname);
        } else {
          toastDeviceLeft(client.hostname);
        }
      },
    });
    return close;
  }, [queryClient]);

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
        <Wifi aria-hidden="true" className="size-4 text-wifi" />
        Live from GET /api/v1/wifi/clients — join/leave events stream via SSE.
        <span
          data-testid="wifi-live-indicator"
          className="ml-auto inline-flex items-center gap-1.5 text-xs font-medium"
        >
          <span
            aria-hidden="true"
            className={cn(
              "size-2.5 rounded-full",
              live ? "animate-pulse bg-success" : "bg-destructive",
            )}
          />
          {live ? "Live" : "Offline"}
        </span>
      </div>

      {status === "pending" && (
        <div data-testid="wifi-clients-skeleton" aria-busy="true" className="glass rounded-xl p-4">
          {[0, 1, 2].map((row) => (
            <div key={row} className="mb-3 flex animate-pulse gap-3 last:mb-0">
              <div className="h-5 w-32 rounded bg-muted" />
              <div className="h-5 w-24 rounded bg-muted" />
              <div className="h-5 w-20 rounded bg-muted" />
              <div className="h-5 flex-1 rounded bg-muted" />
            </div>
          ))}
        </div>
      )}

      {status === "error" && (
        <div
          data-testid="wifi-clients-error"
          className="glass flex flex-col items-center rounded-xl px-6 py-12 text-center"
        >
          <AlertTriangle aria-hidden="true" className="size-9 text-destructive" />
          <p className="mt-3 text-sm font-medium">Couldn&apos;t load Wi-Fi clients</p>
          <p className="mt-1 max-w-md text-sm text-muted-foreground">
            {error instanceof Error ? error.message : "The Wi-Fi API returned an error."}
          </p>
          <Button
            type="button"
            variant="outline"
            className="mt-4"
            data-testid="wifi-clients-retry"
            onClick={() => void refetch()}
          >
            <RotateCcw aria-hidden="true" />
            Retry
          </Button>
        </div>
      )}

      {status === "success" && data.length === 0 && (
        <div
          data-testid="wifi-empty"
          className="glass flex flex-col items-center rounded-xl px-6 py-12 text-center"
        >
          <Inbox aria-hidden="true" className="size-9 text-muted-foreground" />
          <p className="mt-3 text-sm font-medium">No Wi-Fi clients discovered</p>
          <p className="mt-1 text-sm text-muted-foreground">
            No devices are currently associated with any access point.
          </p>
        </div>
      )}

      {status === "success" && data.length > 0 && <ClientsTable clients={data} />}
    </div>
  );
}
