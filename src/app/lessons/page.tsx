import Link from "next/link";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { formatDateTime } from "@/lib/utils";

const statusColor: Record<string, any> = {
  SCHEDULED: "gray", CONFIRMED: "blue", ONGOING: "yellow", COMPLETED: "green", CANCELLED: "red", NO_SHOW: "red",
};

export default async function LessonsPage() {
  const lessons = await prisma.lesson.findMany({
    include: {
      enrollment: { include: { student: { select: { id: true, name: true } }, template: { select: { name: true } } } },
      coach: { select: { name: true } },
      _count: { select: { attendances: true } },
    },
    orderBy: { startAt: "desc" },
    take: 100,
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">课时教案</h1>
        <p className="text-sm text-slate-500">结构化教案（热身/主项/游戏/放松/总结）· 课后评价 · 签到打卡</p>
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <THead>
              <TR>
                <TH>时间</TH><TH>学员</TH><TH>课程</TH><TH>第几节</TH><TH>教练</TH><TH>状态</TH><TH></TH>
              </TR>
            </THead>
            <TBody>
              {lessons.map((l) => (
                <TR key={l.id}>
                  <TD className="text-slate-500">{formatDateTime(l.startAt)}</TD>
                  <TD className="font-medium text-slate-900">{l.enrollment.student.name}</TD>
                  <TD>{l.enrollment.template.name}</TD>
                  <TD>第{l.order}节</TD>
                  <TD className="text-slate-500">{l.coach.name}</TD>
                  <TD><Badge variant={statusColor[l.status]}>{l.status}</Badge></TD>
                  <TD>
                    <Link href={`/lessons/${l.id}`}>
                      <Button variant="ghost" size="sm">教案/评价</Button>
                    </Link>
                  </TD>
                </TR>
              ))}
              {lessons.length === 0 && (
                <TR><TD colSpan={7} className="py-10 text-center text-slate-400">暂无课时，先到学员档案页报名课程包</TD></TR>
              )}
            </TBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
