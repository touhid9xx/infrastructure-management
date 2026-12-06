import * as z from "zod";

/**
 * Typed API client. Base URL comes from NEXT_PUBLIC_API_BASE_URL (inlined at
 * build time); every response is Zod-parsed at the boundary and every failure
 * is normalised to ApiError — components never see raw fetch/HTTP errors.
 * SSE streaming joins this client in FRONTEND-F6 (EventSource wrapper with
 * the same normalisation).
 */
const envUrl = process.env.NEXT_PUBLIC_API_BASE_URL;

export const API_BASE_URL: string = (
  envUrl && envUrl.length > 0 ? envUrl : "http://localhost:8000"
).replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

const errorEnvelopeSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    request_id: z.string().nullable(),
  }),
});

export async function apiFetch<T>(
  path: string,
  schema: z.ZodType<T>,
  init?: RequestInit,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { Accept: "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError("network_error", `Unable to reach API at ${API_BASE_URL}`, 0);
  }

  if (!response.ok) {
    const parsed = errorEnvelopeSchema.safeParse(
      await response.json().catch(() => null),
    );
    if (parsed.success) {
      throw new ApiError(parsed.data.error.code, parsed.data.error.message, response.status);
    }
    throw new ApiError("http_error", `API returned HTTP ${response.status}`, response.status);
  }

  const data: unknown = await response.json();
  return schema.parse(data);
}

/** GET /healthz — liveness probe (B1). */
export const healthResponseSchema = z.object({ status: z.literal("ok") });
export type HealthResponse = z.infer<typeof healthResponseSchema>;

export const healthKeys = {
  all: ["health"] as const,
};

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiFetch("/healthz", healthResponseSchema, { signal });
}
