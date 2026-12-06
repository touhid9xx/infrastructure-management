import { cn } from "@/lib/utils";
import type { CapabilityCode } from "@/lib/mock/inventory";

const CAPABILITY_STYLES: Record<CapabilityCode, { label: string; className: string }> = {
  net: { label: "NET", className: "bg-primary text-primary-foreground" },
  compute: { label: "HYP", className: "bg-accent text-accent-foreground" },
  san: { label: "SAN", className: "bg-success text-white dark:text-emerald-950" },
  nas: { label: "NAS", className: "bg-warning text-amber-950" },
  os: { label: "OS", className: "bg-destructive text-destructive-foreground" },
};

/** Capability badges (design system §4) rendered on inventory rows. */
export function CapabilityChips({ capabilities }: { capabilities: CapabilityCode[] }) {
  return (
    <span className="flex flex-wrap gap-1.5">
      {capabilities.map((capability) => {
        const style = CAPABILITY_STYLES[capability];
        return (
          <span
            key={capability}
            data-testid="capability-chip"
            className={cn(
              "inline-flex rounded-full px-2 py-0.5 text-[11px] font-bold tracking-wide shadow-sm",
              style.className,
            )}
          >
            {style.label}
          </span>
        );
      })}
    </span>
  );
}
