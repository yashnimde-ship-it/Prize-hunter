import * as React from "react";
import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { cn } from "@/lib/utils";

/* Small shadcn-style primitives built on Radix. Kept in one file because the
   surface is small — split them out if this grows. */

export const Button = React.forwardRef<
  HTMLButtonElement,
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: "primary" | "ghost" | "outline";
    size?: "sm" | "md" | "icon";
  }
>(({ className, variant = "primary", size = "md", ...props }, ref) => (
  <button
    ref={ref}
    className={cn(
      "inline-flex items-center justify-center gap-2 rounded-full font-medium",
      "transition-all duration-150 outline-none",
      "focus-visible:ring-2 focus-visible:ring-accent/40",
      "disabled:pointer-events-none disabled:opacity-40",
      variant === "primary" &&
        "bg-ink text-canvas hover:opacity-88 active:scale-[.985]",
      variant === "outline" &&
        "border border-line bg-elevated hover:bg-surface",
      variant === "ghost" && "hover:bg-surface",
      size === "sm" && "h-8 px-3 text-[13px]",
      size === "md" && "h-10 px-4 text-sm",
      size === "icon" && "h-9 w-9",
      className,
    )}
    {...props}
  />
));
Button.displayName = "Button";

export function Card({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-line bg-elevated",
        className,
      )}
      {...props}
    />
  );
}

export function Badge({
  className,
  tone = "neutral",
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  tone?: "neutral" | "good" | "warn" | "bad" | "accent";
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[12px] font-medium",
        tone === "neutral" &&
          "bg-surface text-muted",
        tone === "good" && "bg-good/12 text-good",
        tone === "warn" && "bg-warn/14 text-warn",
        tone === "bad" && "bg-bad/12 text-bad",
        tone === "accent" &&
          "bg-accent/12 text-accent",
        className,
      )}
      {...props}
    />
  );
}

export function Tooltip({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <TooltipPrimitive.Provider delayDuration={250}>
      <TooltipPrimitive.Root>
        <TooltipPrimitive.Trigger asChild>{children}</TooltipPrimitive.Trigger>
        <TooltipPrimitive.Portal>
          <TooltipPrimitive.Content
            sideOffset={7}
            className="z-50 rounded-lg bg-ink px-2.5 py-1.5 text-[12px] text-canvas shadow-lg"
          >
            {label}
            <TooltipPrimitive.Arrow className="fill-ink" />
          </TooltipPrimitive.Content>
        </TooltipPrimitive.Portal>
      </TooltipPrimitive.Root>
    </TooltipPrimitive.Provider>
  );
}

/** Pulsing dot used in the status strip. */
export function StatusDot({ state }: { state: "idle" | "run" | "done" | "err" }) {
  return (
    <span className="relative flex h-2 w-2 shrink-0">
      {state === "run" && (
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-accent opacity-70" />
      )}
      <span
        className={cn(
          "relative inline-flex h-2 w-2 rounded-full",
          state === "idle" && "bg-muted",
          state === "run" && "bg-accent",
          state === "done" && "bg-good",
          state === "err" && "bg-bad",
        )}
      />
    </span>
  );
}
