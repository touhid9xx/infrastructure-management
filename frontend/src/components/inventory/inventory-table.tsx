import Link from "next/link";

import { CapabilityChips } from "@/components/inventory/capability-chips";
import { cn } from "@/lib/utils";
import type { InventoryNode, NodeStatusCode } from "@/lib/api/inventory";

const STATUS_STYLES: Record<NodeStatusCode, { label: string; dotClassName: string }> = {
  up: { label: "Up", dotClassName: "bg-success" },
  warn: { label: "Warn", dotClassName: "bg-warning" },
  down: { label: "Down", dotClassName: "bg-destructive" },
  unreachable: { label: "Unreachable", dotClassName: "bg-muted-foreground" },
};

function StatusBadge({ status }: { status: NodeStatusCode }) {
  const style = STATUS_STYLES[status];
  return (
    <span className="inline-flex items-center gap-1.5 text-sm font-medium">
      <span aria-hidden="true" className={cn("size-2 rounded-full", style.dotClassName)} />
      {style.label}
    </span>
  );
}

/** Inventory table: live API data since F3 (TanStack Query + Zod boundary). */
export function InventoryTable({ nodes }: { nodes: InventoryNode[] }) {
  return (
    <div className="glass overflow-x-auto rounded-xl">
      <table data-testid="inventory-table" className="w-full min-w-[720px] text-left text-sm">
        <thead>
          <tr className="border-b border-border text-xs tracking-wider text-muted-foreground uppercase">
            <th scope="col" className="px-4 py-3 font-semibold">Node</th>
            <th scope="col" className="px-4 py-3 font-semibold">Vendor / model</th>
            <th scope="col" className="px-4 py-3 font-semibold">Tenant</th>
            <th scope="col" className="px-4 py-3 font-semibold">Status</th>
            <th scope="col" className="px-4 py-3 font-semibold">Capabilities</th>
            <th scope="col" className="px-4 py-3 font-semibold">Management</th>
          </tr>
        </thead>
        <tbody>
          {nodes.map((node) => (
            <tr
              key={node.id}
              data-testid="inventory-row"
              className="border-b border-border/60 transition-colors last:border-0 hover:bg-accent/10"
            >
              <td className="px-4 py-3">
                <Link
                  href={`/nodes/${node.id}`}
                  className="font-semibold text-primary hover:underline"
                >
                  {node.name}
                </Link>
                <span className="block font-mono text-xs text-muted-foreground">{node.id}</span>
              </td>
              <td className="px-4 py-3">
                {node.vendor}
                <span className="block text-xs text-muted-foreground">{node.model}</span>
              </td>
              <td className="px-4 py-3 font-mono text-xs">{node.tenant_id}</td>
              <td className="px-4 py-3">
                <StatusBadge status={node.status} />
              </td>
              <td className="px-4 py-3">
                <CapabilityChips capabilities={node.capabilities} />
              </td>
              <td className="max-w-56 truncate px-4 py-3 font-mono text-xs text-muted-foreground">
                {node.mgmt_endpoint}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
