import * as z from "zod";
import { useMutation } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api/client";
import { capabilitySchema } from "@/lib/api/inventory";

/** POST /api/v1/assistant/query contract (B7/F7): advisory proposal only. */
export const proposedIntentSchema = z.object({
  capability: capabilitySchema,
  vendor: z.string(),
  action: z.string(),
  intent: z.record(z.string(), z.unknown()),
  rationale: z.string(),
  model_version: z.string(),
});
export type ProposedIntent = z.infer<typeof proposedIntentSchema>;

export const assistantQueryResponseSchema = z.object({
  proposal: proposedIntentSchema,
  advisory_only: z.literal(true),
});
export type AssistantQueryResponse = z.infer<typeof assistantQueryResponseSchema>;

export function queryAssistant(
  prompt: string,
  tenantId = "t1",
): Promise<AssistantQueryResponse> {
  return apiFetch("/api/v1/assistant/query", assistantQueryResponseSchema, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt, tenant_id: tenantId }),
  });
}

export function useAssistantQuery() {
  return useMutation({
    mutationFn: (prompt: string) => queryAssistant(prompt),
  });
}
