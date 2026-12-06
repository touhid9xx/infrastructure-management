import { DriftListPanel } from "@/components/drift/drift-list-panel";

export default function DriftPage() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="mb-6">
        <h1 className="text-3xl font-bold tracking-tight">Drift findings</h1>
        <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
          Where enumerated reality disagrees with the inventory record. Accept actual to
          acknowledge the change, or enforce desired to open a provisioning request through the
          normal approval gate.
        </p>
      </div>
      <DriftListPanel />
    </section>
  );
}
