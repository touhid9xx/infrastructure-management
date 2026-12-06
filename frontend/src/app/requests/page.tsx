import { RequestsPageClient } from "@/components/requests/requests-page-client";

export default function RequestsPage() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="mb-6">
        <h1 className="text-3xl font-bold tracking-tight">Provisioning requests</h1>
        <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
          Submit a request into the approval gate, then watch it flow: pending approval →
          approving → provisioning → completed.
        </p>
      </div>
      <RequestsPageClient />
    </section>
  );
}
