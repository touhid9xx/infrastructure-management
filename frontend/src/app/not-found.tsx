import Link from "next/link";
import { Compass } from "lucide-react";

import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
      <div
        data-testid="not-found"
        className="glass flex flex-col items-center rounded-xl px-6 py-14 text-center"
      >
        <Compass aria-hidden="true" className="size-10 text-primary" />
        <h1 className="mt-4 text-xl font-bold">Page not found</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          There is nothing provisioned at this address. Head back to the dashboard or browse the
          inventory.
        </p>
        <div className="mt-5 flex gap-2">
          <Button asChild>
            <Link href="/">Dashboard</Link>
          </Button>
          <Button asChild variant="outline">
            <Link href="/inventory">Inventory</Link>
          </Button>
        </div>
      </div>
    </section>
  );
}
