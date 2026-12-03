import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { prisma } from "@/lib/prisma";
import { requireUser } from "@/lib/auth";

export default async function DashboardPage() {
  let coachName = "教练";
  let stats = { students: 0, lessonsToday: 0, activeLeads: 0, pendingSafety: 0 };
  try {
    const user = await requireUser();
    coachName = user.name;
    const [students, lessonsToday, activeLeads] = await Promise.all([
      prisma.student.count(),
      prisma.lesson.count({
        where: {
          coachId: user.id,
          startAt: { gte: new Date(new Date().setHours(0, 0, 0, 0)), lt: new Date(new Date().setHours(23, 59, 59, 999)) },
        },
      }),
      prisma.lead.count({ where: { status: { in: ["NEW", "CONTACTED", "QUOTED"] } } }),
    ]);
    stats = { students, lessonsToday, activeLeads, pendingSafety: 0 };
  } catch {
    // 未登录时展示引导
  }

  const cards = [
    { label: "在册学员", value: stats.students, hint: "全部学员" },
    { label: "今日课时", value: stats.lessonsToday, hint: "今天要上的课" },
    { label: "活跃线索", value: stats.activeLeads, hint: "待跟进" },
    { label: "待安全检查", value: stats.pendingSafety, hint: "课前未勾选" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">你好，{coachName} 👋</h1>
          <p className="text-sm text-slate-500">今天也要注意安全第一哦。</p>
        </div>
        <Link href="/students/new">
          <Button>+ 新建学员</Button>
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {cards.map((c) => (
          <Card key={c.label}>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-normal text-slate-500">{c.label}</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-bold text-slate-900">{c.value}</div>
              <div className="mt-1 text-xs text-slate-400">{c.hint}</div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>快捷入口</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-2">
            {[
              { href: "/templates", label: "课程模板库" },
              { href: "/schedule", label: "排课课表" },
              { href: "/safety", label: "课前安全检查" },
              { href: "/leads", label: "线索池" },
              { href: "/videos", label: "视频分析" },
              { href: "/equipment", label: "教具库存" },
            ].map((q) => (
              <Link key={q.href} href={q.href}>
                <Button variant="outline" className="w-full justify-start">
                  {q.label}
                </Button>
              </Link>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>待办提醒</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-slate-600">
            <p>• 学员剩余课时 &lt; 3 节的续费提醒（见线索与续费页）</p>
            <p>• 连续缺课 2 次的学员回访提醒</p>
            <p>• 救生员证/教练证到期提醒（见安全合规页）</p>
            <p>• 今日课前安全检查清单未完成项</p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
