"use client";

import { useState } from "react";
import { AlertTriangle, GitFork, RotateCcw } from "lucide-react";

import { CapabilityChips } from "@/components/inventory/capability-chips";
import { Button } from "@/components/ui/button";
import { useDriftFindings } from "@/lib/api/drift";
import { useNode, useNodeRelationships, type InventoryNode } from "@/lib/api/inventory";
import { cn } from "@/lib/utils";

type TabId = "overview" | "network" | "compute" | "storage" | "os" | "events" | "metrics";

function visibleTabs(node: InventoryNode): { id: TabId; label: string; testId: string }[] {
  const tabs: { id: TabId; label: string; testId: string }[] = [
    { id: "overview", label: "Overview", testId: "node-tab-overview" },
  ];
  if (node.capabilities.includes("net")) {
    tabs.push({ id: "network", label: "Network", testId: "node-tab-network" });
  }
  if (node.capabilities.includes("compute")) {
    tabs.push({ id: "compute", label: "Compute", testId: "node-tab-compute" });
  }
  if (node.capabilities.includes("san") || node.capabilities.includes("nas")) {
    tabs.push({ id: "storage", label: "Storage", testId: "node-tab-storage" });
  }
  if (node.capabilities.includes("os")) {
    tabs.push({ id: "os", label: "OS", testId: "node-tab-os" });
  }
  tabs.push({ id: "events", label: "Events", testId: "node-tab-events" });
  tabs.push({ id: "metrics", label: "Metrics", testId: "node-tab-metrics" });
  return tabs;
}

function DriftBadge({ nodeId }: { nodeId: string }) {
  const { data, status } = useDriftFindings(nodeId);
  const open = (data ?? []).filter((finding) => finding.resolved_at === null);
  const critical = open.some((finding) => finding.severity === "critical");

  return (
    <span
      data-testid="node-drift-badge"
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold shadow-sm",
        status === "pending" && "animate-pulse bg-muted text-muted-foreground",
        status === "error" && "bg-muted text-muted-foreground",
        status === "success" && open.length === 0 && "bg-success text-white dark:text-emerald-950",
        status === "success" && open.length > 0 && !critical && "bg-warning text-amber-950",
        status === "success" && critical && "bg-destructive text-destructive-foreground",
      )}
    >
      {status === "pending" && "Checking drift…"}
      {status === "error" && "Drift unavailable"}
      {status === "success" &&
        (open.length === 0
          ? "No drift"
          : `${open.length} drift finding${open.length === 1 ? "" : "s"}`)}
    </span>
  );
}

function PlaceholderPanel({ testId, title, children }: { testId: string; title: string; children: string }) {
  return (
    <div data-testid={testId} className="glass rounded-xl p-5">
      <h3 className="font-semibold">{title}</h3>
      <p className="mt-2 max-w-2xl text-sm text-muted-foreground">{children}</p>
    </div>
  );
}

function RelationshipsPanel({ nodeId }: { nodeId: string }) {
  const { data, status, error, refetch } = useNodeRelationships(nodeId);

  return (
    <section data-testid="node-relationships" aria-label="Node relationships" className="glass rounded-xl p-5">
      <h2 className="flex items-center gap-2 font-semibold">
        <GitFork aria-hidden="true" className="size-5 text-primary" />
        Relationships
      </h2>
      {status === "pending" && (
        <div aria-busy="true" className="mt-4 flex animate-pulse gap-3">
          <div className="h-5 w-40 rounded bg-muted" />
          <div className="h-5 flex-1 rounded bg-muted" />
        </div>
      )}
      {status === "error" && (
        <div className="mt-3 flex items-center gap-3 text-sm text-muted-foreground">
          <span>{error instanceof Error ? error.message : "Relationships unavailable."}</span>
          <Button type="button" variant="outline" size="sm" onClick={() => void refetch()}>
            <RotateCcw aria-hidden="true" />
            Retry
          </Button>
        </div>
      )}
      {status === "success" && data.length === 0 && (
        <p className="mt-3 text-sm text-muted-foreground">No relationships recorded for this node.</p>
      )}
      {status === "success" && data.length > 0 && (
        <ul className="mt-3 divide-y divide-border/60">
          {data.map((rel) => (
            <li key={rel.id} className="flex flex-wrap items-center gap-2 py-2 text-sm">
              <span className="rounded-full bg-secondary px-2.5 py-0.5 text-xs font-bold text-secondary-foreground">
                {rel.relationship_type}
              </span>
              <span className="font-mono text-xs break-all">
                {rel.from_node_id} → {rel.to_node_id}
              </span>
              {Object.entries(rel.metadata).map(([key, value]) => (
                <span key={key} className="font-mono text-xs text-muted-foreground">
                  {key}={value}
                </span>
              ))}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function NodeDetailClient({ id }: { id: string }) {
  const { data: node, status, error, refetch } = useNode(id);
  const [activeTab, setActiveTab] = useState<TabId>("overview");

  if (status === "pending") {
    return (
      <div data-testid="node-detail-skeleton" aria-busy="true" className="glass rounded-xl p-5">
        {[0, 1, 2].map((row) => (
          <div key={row} className="mb-3 h-5 animate-pulse rounded bg-muted last:mb-0" />
        ))}
      </div>
    );
  }

  if (status === "error" || node === undefined) {
    return (
      <div
        data-testid="node-detail-error"
        className="glass flex flex-col items-center rounded-xl px-6 py-12 text-center"
      >
        <AlertTriangle aria-hidden="true" className="size-9 text-destructive" />
        <p className="mt-3 text-sm font-medium">Couldn&apos;t load this node</p>
        <p className="mt-1 max-w-md text-sm text-muted-foreground">
          {error instanceof Error ? error.message : "The inventory API returned an error."}
        </p>
        <Button
          type="button"
          variant="outline"
          className="mt-4"
          data-testid="node-detail-retry"
          onClick={() => void refetch()}
        >
          <RotateCcw aria-hidden="true" />
          Retry
        </Button>
      </div>
    );
  }

  const tabs = visibleTabs(node);
  const overviewRows: [string, string][] = [
    ["Vendor", node.vendor],
    ["Model", node.model],
    ["Tenant", node.tenant_id],
    ["Status", node.status],
    ["Management endpoint", node.mgmt_endpoint],
    ["Created", node.created_at],
  ];

  return (
    <div data-testid="node-detail" className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-3xl font-bold tracking-tight">{node.name}</h1>
        <CapabilityChips capabilities={node.capabilities} />
        <DriftBadge nodeId={node.id} />
      </div>
      <p className="font-mono text-xs text-muted-foreground">{node.id}</p>

      <div role="tablist" aria-label="Node sections" className="flex flex-wrap gap-2">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            data-testid={tab.testId}
            onClick={() => setActiveTab(tab.id)}
            className={cn(
              "rounded-full px-4 py-1.5 text-sm font-medium transition-colors",
              activeTab === tab.id
                ? "bg-primary text-primary-foreground shadow"
                : "bg-muted text-muted-foreground hover:bg-accent/60 hover:text-foreground",
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "overview" && (
        <div data-testid="node-panel-overview" className="glass rounded-xl p-5">
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            {overviewRows.map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
                  {label}
                </dt>
                <dd className="mt-0.5 font-mono text-sm break-all">{value}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      {activeTab === "network" && (
        <PlaceholderPanel testId="node-panel-network" title="Network">
          VLANs and interfaces for this node enumerate via the vendor driver transport (DOCKER-D
          lab). Until then this tab confirms the node is network-capable and shows its inventory
          record above.
        </PlaceholderPanel>
      )}
      {activeTab === "compute" && (
        <PlaceholderPanel testId="node-panel-compute" title="Compute">
          Virtual machines on this host enumerate via the libvirt transport (DOCKER-D lab).
        </PlaceholderPanel>
      )}
      {activeTab === "storage" && (
        <PlaceholderPanel testId="node-panel-storage" title="Storage">
          Block volumes, LUN mappings, and file shares enumerate via the storage drivers
          (DOCKER-D lab).
        </PlaceholderPanel>
      )}
      {activeTab === "os" && (
        <PlaceholderPanel testId="node-panel-os" title="Operating system">
          Services and packages on this node enumerate via the OS drivers (later stages).
        </PlaceholderPanel>
      )}
      {activeTab === "events" && (
        <PlaceholderPanel testId="node-panel-events" title="Events">
          Domain events for this node stream live in FRONTEND-F6 (Kafka-backed SSE). Provisioning
          request events already flow over GET /api/v1/stream/events.
        </PlaceholderPanel>
      )}
      {activeTab === "metrics" && (
        <PlaceholderPanel testId="node-panel-metrics" title="Metrics">
          Live metrics charts arrive in FRONTEND-F6 via the SSE metrics stream
          (GET /api/v1/stream/metrics). This placeholder reserves the tab surface.
        </PlaceholderPanel>
      )}

      <RelationshipsPanel nodeId={node.id} />
    </div>
  );
}
