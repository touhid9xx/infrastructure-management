import * as z from "zod";

import { API_BASE_URL } from "@/lib/api/client";

/**
 * SSE client over EventSource with the same error normalisation as the
 * fetch client: malformed frames are dropped (onError), connection state
 * is surfaced via onOpen/onError, and close() always tears the source down.
 * EventSource cannot set headers — the B4 stream routes need no auth.
 */
export interface SseHandlers<T> {
  onEvent: (event: T, eventType: string) => void;
  onOpen?: () => void;
  onError?: () => void;
}

export function connectEventStream<T>(
  path: string,
  eventName: string | string[],
  parse: (data: unknown) => T | null,
  handlers: SseHandlers<T>,
): () => void {
  const source = new EventSource(`${API_BASE_URL}${path}`);
  const eventNames = Array.isArray(eventName) ? eventName : [eventName];

  source.onopen = () => handlers.onOpen?.();
  source.onerror = () => handlers.onError?.();
  for (const name of eventNames) {
    source.addEventListener(name, (message: MessageEvent) => {
      try {
        const raw: unknown = JSON.parse(String(message.data));
        const parsed = parse(raw);
        if (parsed !== null) {
          handlers.onEvent(parsed, name);
        } else {
          handlers.onError?.();
        }
      } catch {
        handlers.onError?.();
      }
    });
  }

  return () => {
    source.close();
  };
}

/** Metric frame as published by the SNMP poller (B6) / future collectors. */
export const metricFrameSchema = z.object({
  node_id: z.string().optional(),
  node_name: z.string().optional(),
  capabilities: z.array(z.string()).optional(),
  capability: z.string().optional(),
  value: z.number().optional(),
  sys_uptime: z.union([z.string(), z.number()]).optional(),
  polled_at: z.string().optional(),
});
export type MetricFrame = z.infer<typeof metricFrameSchema>;

export function parseMetricFrame(data: unknown): MetricFrame | null {
  const parsed = metricFrameSchema.safeParse(data);
  return parsed.success ? parsed.data : null;
}

/** Numeric value carried by a frame: explicit value wins, else uptime ticks. */
export function metricValue(frame: MetricFrame): number | null {
  if (typeof frame.value === "number") {
    return frame.value;
  }
  if (frame.sys_uptime !== undefined) {
    const parsed = Number(frame.sys_uptime);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}
