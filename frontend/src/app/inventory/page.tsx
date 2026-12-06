import { InventoryPageClient } from "@/components/inventory/inventory-page-client";
import { MOCK_INVENTORY_NODES } from "@/lib/mock/inventory";

export default function InventoryPage() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="mb-6">
        <h1 className="text-3xl font-bold tracking-tight">Infrastructure inventory</h1>
        <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
          Managed nodes across network, compute, and storage — static mock data in F2. The live
          <code className="mx-1 font-mono text-xs">GET /api/v1/inventory</code>
          wiring lands in FRONTEND-F3.
        </p>
      </div>
      <InventoryPageClient nodes={MOCK_INVENTORY_NODES} />
    </section>
  );
}
