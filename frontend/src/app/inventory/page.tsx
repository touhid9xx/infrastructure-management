import { InventoryPageClient } from "@/components/inventory/inventory-page-client";

export default function InventoryPage() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="mb-6">
        <h1 className="text-3xl font-bold tracking-tight">Infrastructure inventory</h1>
        <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
          Managed nodes across network, compute, and storage — live from
          <code className="mx-1 font-mono text-xs">GET /api/v1/inventory</code>
          via TanStack Query (route implemented in BACKEND-B4; F3 verifies against the mocked
          contract).
        </p>
      </div>
      <InventoryPageClient />
    </section>
  );
}
