"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Users,
  BookTemplate,
  CalendarDays,
  ShieldCheck,
  Target,
  Film,
  Boxes,
  GraduationCap,
} from "lucide-react";
import { cn } from "@/lib/utils";

const nav = [
  { href: "/", label: "工作台", icon: LayoutDashboard },
  { href: "/students", label: "学员管理", icon: Users },
  { href: "/templates", label: "课程模板库", icon: BookTemplate },
  { href: "/schedule", label: "排课课表", icon: CalendarDays },
  { href: "/lessons", label: "课时教案", icon: GraduationCap },
  { href: "/videos", label: "视频分析", icon: Film },
  { href: "/safety", label: "安全合规", icon: ShieldCheck },
  { href: "/leads", label: "线索与续费", icon: Target },
  { href: "/equipment", label: "教具库存", icon: Boxes },
];

export function AppSidebar({ coachName = "教练", role }: { coachName?: string; role?: string }) {
  const pathname = usePathname();
  return (
    <aside className="flex h-screen w-60 flex-col border-r border-slate-200 bg-white">
      <div className="flex h-14 items-center gap-2 border-b px-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white">
          <GraduationCap className="h-5 w-5" />
        </div>
        <div>
          <div className="text-sm font-semibold text-slate-900">泳教通</div>
          <div className="text-[10px] text-slate-400">Swim Coach SaaS</div>
        </div>
      </div>
      <nav className="flex-1 space-y-1 overflow-y-auto p-3">
        {nav.map((item) => {
          const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors",
                active ? "bg-brand-50 text-brand-700 font-medium" : "text-slate-600 hover:bg-slate-100"
              )}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="border-t p-4">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-200 text-xs font-medium text-slate-600">
            {coachName.slice(0, 1)}
          </div>
          <div className="min-w-0">
            <div className="truncate text-sm font-medium text-slate-700">{coachName}</div>
            <div className="text-[10px] text-slate-400">{role ?? "教练"}</div>
          </div>
        </div>
      </div>
    </aside>
  );
}
