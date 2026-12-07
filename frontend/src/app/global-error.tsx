"use client";

/**
 * Last-resort boundary (root layout itself failed). Must define its own
 * <html>/<body> and cannot rely on app CSS — inline styles only.
 */
export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en">
      <body
        style={{
          margin: 0,
          fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, sans-serif",
          background: "#020617",
          color: "#f1f5f9",
          minHeight: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "1rem",
        }}
      >
        <main
          data-testid="global-error"
          style={{
            maxWidth: "28rem",
            textAlign: "center",
            border: "1px solid #1e293b",
            borderRadius: "0.75rem",
            padding: "2rem",
            background: "#0f172a",
          }}
        >
          <h1 style={{ fontSize: "1.25rem", margin: "0 0 0.5rem" }}>Something went wrong</h1>
          <p style={{ color: "#94a3b8", fontSize: "0.875rem", margin: "0 0 1.25rem" }}>
            The application hit a critical error{error.digest ? ` (digest: ${error.digest})` : ""}.
          </p>
          <button
            type="button"
            data-testid="global-error-retry"
            onClick={() => reset()}
            style={{
              background: "#6366f1",
              color: "#ffffff",
              border: 0,
              borderRadius: "0.375rem",
              padding: "0.5rem 1rem",
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            Try again
          </button>
        </main>
      </body>
    </html>
  );
}
