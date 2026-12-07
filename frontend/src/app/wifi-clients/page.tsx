import { WifiClientsPageClient } from "@/components/wifi/wifi-clients-table";

export default function WifiClientsPage() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="mb-6">
        <h1 className="text-3xl font-bold tracking-tight">Wi-Fi clients</h1>
        <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
          Devices currently associated with Wi-Fi access points — phones, laptops, and IoT.
          Live discovery and join/leave streaming arrive in BACKEND-B9 / FRONTEND-F10.
        </p>
      </div>
      <WifiClientsPageClient />
    </section>
  );
}
