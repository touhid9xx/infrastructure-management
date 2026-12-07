"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { Bot, Send, Sparkles } from "lucide-react";

import { CapabilityChips } from "@/components/inventory/capability-chips";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { useAssistantQuery, type ProposedIntent } from "@/lib/api/assistant";
import { toastActionError } from "@/lib/toast";
import { proposalToPrefill, useUiStore } from "@/stores/ui-store";

/**
 * AI assistant drawer (F7): advisory proposals only (rule 32).
 * "Create request" hands the proposal to the submit form via the UI store —
 * there is deliberately no Execute path anywhere in this component.
 */
export function AssistantDrawer() {
  const router = useRouter();
  const open = useUiStore((state) => state.assistantOpen);
  const setOpen = useUiStore((state) => state.setAssistantOpen);
  const setRequestPrefill = useUiStore((state) => state.setRequestPrefill);
  const queryAssistant = useAssistantQuery();
  const [prompt, setPrompt] = useState("");
  const [proposal, setProposal] = useState<ProposedIntent | null>(null);

  const onSend = async (): Promise<void> => {
    const trimmed = prompt.trim();
    if (!trimmed) {
      return;
    }
    try {
      const result = await queryAssistant.mutateAsync(trimmed);
      setProposal(result.proposal);
    } catch (cause) {
      toastActionError("Assistant query", cause);
    }
  };

  const onCreateRequest = (): void => {
    if (!proposal) {
      return;
    }
    setRequestPrefill(proposalToPrefill(proposal));
    setOpen(false);
    router.push("/requests");
  };

  return (
    <>
      <Button
        type="button"
        variant="outline"
        size="sm"
        data-testid="assistant-open-button"
        onClick={() => setOpen(true)}
      >
        <Bot aria-hidden="true" />
        <span className="hidden sm:inline">Assistant</span>
      </Button>

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent data-testid="assistant-drawer" side="right" className="flex flex-col">
          <SheetHeader>
            <SheetTitle className="flex items-center gap-2">
              <Sparkles aria-hidden="true" className="size-5 text-primary" />
              Infrastructure assistant
            </SheetTitle>
            <SheetDescription>
              Advisory only — proposals never execute directly. Review a proposal, then create a
              request to send it through the approval gate.
            </SheetDescription>
          </SheetHeader>

          <div className="flex flex-col gap-3">
            <label htmlFor="assistant-query-input" className="text-sm font-medium">
              What do you want to change?
            </label>
            <textarea
              id="assistant-query-input"
              data-testid="assistant-query-input"
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              rows={3}
              placeholder="e.g. Create VLAN 42 for production on the core switch"
              className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            />
            <Button
              type="button"
              data-testid="assistant-send"
              disabled={queryAssistant.isPending || prompt.trim().length === 0}
              onClick={() => void onSend()}
            >
              <Send aria-hidden="true" />
              {queryAssistant.isPending ? "Asking…" : "Ask assistant"}
            </Button>
          </div>

          {proposal && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35 }}
              data-testid="proposed-intent-card"
              className="glass rounded-xl p-4"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-secondary px-2.5 py-0.5 text-xs font-bold text-secondary-foreground">
                  Proposed intent
                </span>
                <CapabilityChips capabilities={[proposal.capability]} />
              </div>
              <p className="mt-3 font-mono text-sm">
                {proposal.vendor} · {proposal.action}
              </p>
              <pre className="mt-2 overflow-x-auto rounded-md bg-muted p-3 font-mono text-xs">
                {JSON.stringify(proposal.intent, null, 2)}
              </pre>
              {proposal.rationale && (
                <p className="mt-3 text-sm text-muted-foreground">{proposal.rationale}</p>
              )}
              <p className="mt-2 text-xs text-muted-foreground">
                Model: <span className="font-mono">{proposal.model_version}</span> · advisory only
              </p>
              <Button
                type="button"
                className="mt-4 w-full"
                data-testid="proposed-intent-create-request"
                onClick={onCreateRequest}
              >
                Create request
              </Button>
            </motion.div>
          )}
        </SheetContent>
      </Sheet>
    </>
  );
}
