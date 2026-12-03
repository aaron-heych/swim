import { type HTMLAttributes, forwardRef } from "react";
import { cn } from "@/lib/utils";

export const Table = forwardRef<HTMLTableElement, HTMLAttributes<HTMLTableElement>>(
  ({ className, ...p }, ref) => (
    <div className="w-full overflow-auto">
      <table ref={ref} className={cn("w-full caption-bottom text-sm", className)} {...p} />
    </div>
  )
);
Table.displayName = "Table";

export const THead = forwardRef<HTMLTableSectionElement, HTMLAttributes<HTMLTableSectionElement>>(
  ({ className, ...p }, ref) => (
    <thead ref={ref} className={cn("[&_tr]:border-b bg-slate-50", className)} {...p} />
  )
);
THead.displayName = "THead";

export const TBody = forwardRef<HTMLTableSectionElement, HTMLAttributes<HTMLTableSectionElement>>(
  ({ className, ...p }, ref) => (
    <tbody ref={ref} className={cn("[&_tr:last-child]:border-0", className)} {...p} />
  )
);
TBody.displayName = "TBody";

export const TR = forwardRef<HTMLTableRowElement, HTMLAttributes<HTMLTableRowElement>>(
  ({ className, ...p }, ref) => (
    <tr ref={ref} className={cn("border-b transition-colors hover:bg-slate-50/50", className)} {...p} />
  )
);
TR.displayName = "TR";

export const TH = forwardRef<HTMLTableCellElement, HTMLAttributes<HTMLTableCellElement>>(
  ({ className, ...p }, ref) => (
    <th ref={ref} className={cn("h-10 px-3 text-left align-middle font-medium text-slate-500", className)} {...p} />
  )
);
TH.displayName = "TH";

export const TD = forwardRef<HTMLTableCellElement, HTMLAttributes<HTMLTableCellElement>>(
  ({ className, ...p }, ref) => (
    <td ref={ref} className={cn("p-3 align-middle", className)} {...p} />
  )
);
TD.displayName = "TD";
