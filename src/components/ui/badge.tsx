import { type HTMLAttributes, forwardRef } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva("inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium", {
  variants: {
    variant: {
      default: "bg-brand-100 text-brand-700",
      gray: "bg-slate-100 text-slate-600",
      green: "bg-emerald-100 text-emerald-700",
      yellow: "bg-amber-100 text-amber-700",
      red: "bg-red-100 text-red-700",
      blue: "bg-blue-100 text-blue-700",
    },
  },
  defaultVariants: { variant: "default" },
});

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export const Badge = forwardRef<HTMLSpanElement, BadgeProps>(
  ({ className, variant, ...p }, ref) => (
    <span ref={ref} className={cn(badgeVariants({ variant }), className)} {...p} />
  )
);
Badge.displayName = "Badge";
