import { create } from "zustand";

/**
 * UI-only state (rule: Zustand for UI state only — server state lives in
 * TanStack Query). E.g. assistant drawer visibility, sidebar collapse.
 */
interface UiState {
  assistantOpen: boolean;
  setAssistantOpen: (open: boolean) => void;
  toggleAssistant: () => void;
}

export const useUiStore = create<UiState>()((set) => ({
  assistantOpen: false,
  setAssistantOpen: (open) => set({ assistantOpen: open }),
  toggleAssistant: () => set((state) => ({ assistantOpen: !state.assistantOpen })),
}));
