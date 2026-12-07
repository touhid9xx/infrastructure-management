"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { capabilitySchema } from "@/lib/api/inventory";
import { useSubmitRequest } from "@/lib/api/requests";
import { useUiStore } from "@/stores/ui-store";

/** Intent is entered as JSON text; parsed here so the API only ever sees an object. */
const intentJsonSchema = z
  .string()
  .min(1, "Intent JSON is required")
  .refine((value) => {
    try {
      const parsed: unknown = JSON.parse(value);
      return typeof parsed === "object" && parsed !== null && !Array.isArray(parsed);
    } catch {
      return false;
    }
  }, "Intent must be a JSON object, e.g. {\"vlan_id\": 42}");

const formSchema = z.object({
  tenant_id: z.string().min(1, "Tenant is required"),
  requester: z.string().min(1, "Requester is required"),
  capability: capabilitySchema,
  vendor: z.string().min(1, "Vendor is required"),
  action: z.string().min(1, "Action is required"),
  intent_json: intentJsonSchema,
  idempotency_key: z.string().min(1, "Idempotency key is required"),
});

type FormValues = z.infer<typeof formSchema>;

const inputClassName =
  "h-9 w-full rounded-md border border-input bg-background px-3 text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none";

function FieldError({ message }: { message?: string }) {
  if (!message) {
    return null;
  }
  return (
    <p role="alert" className="mt-1 text-xs font-medium text-destructive">
      {message}
    </p>
  );
}

export function SubmitRequestForm() {
  const router = useRouter();
  const submitRequest = useSubmitRequest();
  const [idempotencyKey, setIdempotencyKey] = useState("");

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      tenant_id: "t1",
      requester: "",
      capability: "net",
      vendor: "cisco_ios",
      action: "create_vlan",
      intent_json: '{"vlan_id": 42}',
      idempotency_key: "",
    },
  });

  // Assistant handoff (F7): apply a ProposedIntent prefill once, then clear it.
  const requestPrefill = useUiStore((state) => state.requestPrefill);
  const setRequestPrefill = useUiStore((state) => state.setRequestPrefill);
  useEffect(() => {
    if (!requestPrefill) {
      return;
    }
    setValue("capability", requestPrefill.capability as FormValues["capability"]);
    setValue("vendor", requestPrefill.vendor);
    setValue("action", requestPrefill.action);
    setValue("intent_json", JSON.stringify(requestPrefill.intent, null, 2));
    setRequestPrefill(null);
    toast.success("Assistant proposal applied — review and submit");
  }, [requestPrefill, setValue, setRequestPrefill]);

  // Mint the idempotency key client-side after mount (avoids SSR mismatch).
  useEffect(() => {
    const key = crypto.randomUUID();
    setIdempotencyKey(key);
    setValue("idempotency_key", key);
  }, [setValue]);

  const onSubmit = handleSubmit(async (values) => {
    let intent: Record<string, unknown>;
    try {
      intent = JSON.parse(values.intent_json) as Record<string, unknown>;
    } catch {
      toast.error("Intent is not valid JSON");
      return;
    }
    try {
      const result = await submitRequest.mutateAsync({
        tenant_id: values.tenant_id,
        requester: values.requester,
        capability: values.capability,
        vendor: values.vendor,
        action: values.action,
        intent,
        idempotency_key: values.idempotency_key,
      });
      toast.success(`Request ${result.request_id} submitted`);
      router.push(`/requests/${result.request_id}`);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Submission failed");
    }
  });

  return (
    <form
      data-testid="request-submit-form"
      onSubmit={onSubmit}
      className="glass rounded-xl p-5"
      noValidate
    >
      <h2 className="text-lg font-semibold">New provisioning request</h2>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="req-tenant" className="mb-1 block text-sm font-medium">Tenant</label>
          <input id="req-tenant" {...register("tenant_id")} className={inputClassName} />
          <FieldError message={errors.tenant_id?.message} />
        </div>
        <div>
          <label htmlFor="req-requester" className="mb-1 block text-sm font-medium">Requester</label>
          <input
            id="req-requester"
            {...register("requester")}
            placeholder="alice@example.com"
            className={inputClassName}
          />
          <FieldError message={errors.requester?.message} />
        </div>
        <div>
          <label htmlFor="req-capability" className="mb-1 block text-sm font-medium">Capability</label>
          <select id="req-capability" {...register("capability")} className={inputClassName}>
            <option value="net">NET — Network</option>
            <option value="compute">HYP — Virtualization</option>
            <option value="san">SAN — Block storage</option>
            <option value="nas">NAS — File storage</option>
            <option value="os">OS — Operating systems</option>
          </select>
          <FieldError message={errors.capability?.message} />
        </div>
        <div>
          <label htmlFor="req-vendor" className="mb-1 block text-sm font-medium">Vendor</label>
          <input id="req-vendor" {...register("vendor")} className={inputClassName} />
          <FieldError message={errors.vendor?.message} />
        </div>
        <div>
          <label htmlFor="req-action" className="mb-1 block text-sm font-medium">Action</label>
          <input id="req-action" {...register("action")} className={inputClassName} />
          <FieldError message={errors.action?.message} />
        </div>
        <div>
          <label htmlFor="req-idempotency" className="mb-1 block text-sm font-medium">
            Idempotency key
          </label>
          <input
            id="req-idempotency"
            {...register("idempotency_key")}
            readOnly
            className={`${inputClassName} font-mono text-xs`}
          />
          <p className="mt-1 text-xs text-muted-foreground">
            {idempotencyKey ? "Generated for this submission — safe to retry." : "Generating…"}
          </p>
          <FieldError message={errors.idempotency_key?.message} />
        </div>
        <div className="sm:col-span-2">
          <label htmlFor="req-intent" className="mb-1 block text-sm font-medium">
            Intent (JSON)
          </label>
          <textarea
            id="req-intent"
            {...register("intent_json")}
            rows={3}
            className="w-full rounded-md border border-input bg-background px-3 py-2 font-mono text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
          />
          <FieldError message={errors.intent_json?.message} />
        </div>
      </div>
      <Button
        type="submit"
        className="mt-5"
        data-testid="request-submit-button"
        disabled={isSubmitting || submitRequest.isPending}
      >
        {isSubmitting || submitRequest.isPending ? "Submitting…" : "Submit request"}
      </Button>
    </form>
  );
}
