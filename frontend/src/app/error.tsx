"use client";

import { useEffect } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";

/** Route-segment error boundary: render crashes land here instead of a blank page. */
export default function AppError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Client-side only; never log credentials or request payloads.
    console.error("route_error", error.message, error.digest ?? "");
  }, [error]);

  return (
    <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
      <div
        data-testid="app-error"
        className="glass flex flex-col items-center rounded-xl px-6 py-14 text-center"
      >
        <AlertTriangle aria-hidden="true" className="size-10 text-destructive" />
        <h1 className="mt-4 text-xl font-bold">Something went wrong</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          This page hit an unexpected error. Your provisioning requests are safe — retry loading
          the page.
        </p>
        {error.digest && (
          <p className="mt-2 font-mono text-xs text-muted-foreground">digest: {error.digest}</p>
        )}
        <Button type="button" className="mt-5" data-testid="error-retry" onClick={() => reset()}>
          <RotateCcw aria-hidden="true" />
          Try again
        </Button>
      </div>
    </section>
  );
}
