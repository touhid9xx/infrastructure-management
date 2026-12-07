import { create } from "zustand";

import type { ProposedIntent } from "@/lib/api/assistant";

/**
 * UI-only state (rule: Zustand for UI state only — server state lives in
 * TanStack Query). E.g. assistant drawer visibility, request-form prefill
 * handoff from an LLM proposal (F7).
 */
export interface RequestPrefill {
  capability: string;
  vendor: string;
  action: string;
  intent: Record<string, unknown>;
}

interface UiState {
  assistantOpen: boolean;
  setAssistantOpen: (open: boolean) => void;
  toggleAssistant: () => void;
  requestPrefill: RequestPrefill | null;
  setRequestPrefill: (prefill: RequestPrefill | null) => void;
}

export const useUiStore = create<UiState>()((set) => ({
  assistantOpen: false,
  setAssistantOpen: (open) => set({ assistantOpen: open }),
  toggleAssistant: () => set((state) => ({ assistantOpen: !state.assistantOpen })),
  requestPrefill: null,
  setRequestPrefill: (prefill) => set({ requestPrefill: prefill }),
}));

export function proposalToPrefill(proposal: ProposedIntent): RequestPrefill {
  return {
    capability: proposal.capability,
    vendor: proposal.vendor,
    action: proposal.action,
    intent: proposal.intent,
  };
}
