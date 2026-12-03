import Link from "next/link";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatDateTime } from "@/lib/utils";

const statusColor: Record<string, any> = {
  SCHEDULED: "gray", CONFIRMED: "blue", ONGOING: "yellow", COMPLETED: "green", CANCELLED: "red", NO_SHOW: "red",
};

export default async function SchedulePage() {
  const now = new Date();
  const weekStart = new Date(now);
  weekStart.setDate(now.getDate() - now.getDay());
  weekStart.setHours(0, 0, 0, 0);
  const weekEnd = new Date(weekStart);
  weekEnd.setDate(weekStart.getDate() + 7);

  const lessons = await prisma.lesson.findMany({
    where: { startAt: { gte: weekStart, lt: weekEnd } },
    include: {
      enrollment: { include: { student: { select: { name: true } }, template: { select: { name: true } } } },
      lane: { select: { name: true } },
    },
    orderBy: { startAt: "asc" },
  });

  const days = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
  const byDay: Record<number, typeof lessons> = {};
  for (const l of lessons) {
    const d = new Date(l.startAt).getDay();
    (byDay[d] ??= []).push(l);
  }

  const pendingLeaves = await prisma.leaveRequest.findMany({
    where: { status: "PENDING" },
    include: { student: { select: { name: true } } },
    orderBy: { requestedAt: "desc" },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">排课课表</h1>
        <p className="text-sm text-slate-500">本周 · 泳道/教练/学员三维视图 · 小班自动校验师生比</p>
      </div>

      {pendingLeaves.length > 0 && (
        <Card className="border-amber-200 bg-amber-50">
          <CardHeader><CardTitle className="text-amber-800">待审批请假（{pendingLeaves.length}）</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {pendingLeaves.map((lr) => (
              <div key={lr.id} className="flex items-center justify-between rounded bg-white p-2 text-sm">
                <span>{lr.student.name} · {lr.reason} · {formatDateTime(lr.requestedAt)}</span>
                <div className="flex gap-2">
                  <form action={async () => { "use server"; const { handleLeave } = await import("@/server/lessons"); await handleLeave(lr.id, "APPROVED"); }}>
                    <Button size="sm" type="submit">批准</Button>
                  </form>
                  <form action={async () => { "use server"; const { handleLeave } = await import("@/server/lessons"); await handleLeave(lr.id, "REJECTED"); }}>
                    <Button size="sm" variant="outline" type="submit">驳回</Button>
                  </form>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-7">
        {days.map((day, i) => (
          <Card key={day} className="min-h-[200px]">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-normal text-slate-500">
                {day} · {new Date(weekStart.getTime() + i * 86400000).toLocaleDateString("zh-CN", { month: "2-digit", day: "2-digit" })}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {(byDay[i] ?? []).map((l) => (
                <Link
                  key={l.id}
                  href={`/lessons/${l.id}`}
                  className="block rounded-md border border-slate-200 p-2 transition-colors hover:border-brand-300 hover:bg-brand-50"
                >
                  <div className="text-xs font-medium text-slate-900">
                    {new Date(l.startAt).toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })}
                  </div>
                  <div className="mt-1 text-sm font-medium text-slate-900">{l.enrollment.student.name}</div>
                  <div className="text-xs text-slate-500">{l.enrollment.template.name}</div>
                  <div className="mt-1 flex items-center gap-1">
                    <Badge variant={statusColor[l.status]}>{l.status}</Badge>
                    {l.lane && <Badge variant="gray">{l.lane.name}</Badge>}
                  </div>
                </Link>
              ))}
              {(byDay[i] ?? []).length === 0 && <p className="text-xs text-slate-300">无课</p>}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
