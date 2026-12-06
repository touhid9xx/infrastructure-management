import { Database, MonitorSmartphone, Network, Server } from "lucide-react";

import { ApiStatusCard } from "@/components/api-status-card";
import { DriftListPanel } from "@/components/drift/drift-list-panel";
import { Hero } from "@/components/hero";
import { MetricsPanel } from "@/components/metrics/metrics-panel";

const DOMAINS = [
  {
    icon: Network,
    title: "Network",
    description: "Switches, routers, VLANs, and ports — enumerated, reconciled, drift-checked.",
  },
  {
    icon: Server,
    title: "Virtualization & OS",
    description: "VMs, snapshots, migration, plus Linux/Windows services and packages.",
  },
  {
    icon: Database,
    title: "Storage",
    description: "SAN block volumes and LUN mapping alongside NAS shares and quotas.",
  },
] as const;

export default function HomePage() {
  return (
    <>
      <Hero />
      <section className="mx-auto grid max-w-6xl gap-4 px-4 py-10 sm:px-6 md:grid-cols-2 lg:grid-cols-4">
        <ApiStatusCard />
        {DOMAINS.map((domain) => (
          <article key={domain.title} className="glass rounded-xl p-5">
            <domain.icon aria-hidden="true" className="size-6 text-primary" />
            <h2 className="mt-3 text-base font-semibold">{domain.title}</h2>
            <p className="mt-2 text-sm text-muted-foreground">{domain.description}</p>
          </article>
        ))}
        <article className="glass flex rounded-xl p-5 md:col-span-2 lg:col-span-4">
          <MonitorSmartphone aria-hidden="true" className="mt-0.5 size-6 shrink-0 text-primary" />
          <div className="ml-4">
            <h2 className="text-base font-semibold">One gated pipeline</h2>
            <p className="mt-2 text-sm text-muted-foreground">
              Every change — human or LLM-proposed — re-enters the same submit → approve →
              provision pipeline. The assistant advises; it never executes directly.
            </p>
          </div>
        </article>
      </section>
      <section className="mx-auto grid max-w-6xl gap-4 px-4 pb-14 sm:px-6 lg:grid-cols-2">
        <MetricsPanel />
        <DriftListPanel />
      </section>
    </>
  );
}
