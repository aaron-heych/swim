import Link from "next/link";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/table";
import { ageFromBirth, formatDate } from "@/lib/utils";

export default async function StudentsPage() {
  const students = await prisma.student.findMany({
    include: {
      enrollments: { select: { id: true, status: true, totalLessons: true, usedLessons: true, template: { select: { name: true } } } },
    },
    orderBy: { createdAt: "desc" },
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-900">学员管理</h1>
          <p className="text-sm text-slate-500">共 {students.length} 名学员</p>
        </div>
        <Link href="/students/new">
          <Button>+ 新建学员</Button>
        </Link>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>学员列表</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <THead>
              <TR>
                <TH>姓名</TH>
                <TH>年龄</TH>
                <TH>家长/电话</TH>
                <TH>在学课程</TH>
                <TH>剩余课时</TH>
                <TH>建档</TH>
                <TH></TH>
              </TR>
            </THead>
            <TBody>
              {students.map((s) => {
                const active = s.enrollments.filter((e) => e.status === "ACTIVE");
                const remaining = active.reduce((a, e) => a + (e.totalLessons - e.usedLessons), 0);
                return (
                  <TR key={s.id}>
                    <TD className="font-medium text-slate-900">{s.name}</TD>
                    <TD>{ageFromBirth(s.birthDate) ?? "-"}岁</TD>
                    <TD>
                      <div className="text-sm">{s.guardianName ?? "-"}</div>
                      <div className="text-xs text-slate-400">{s.guardianPhone ?? s.phone ?? "-"}</div>
                    </TD>
                    <TD>
                      {active.length ? (
                        active.map((e) => (
                          <Badge key={e.id} variant="blue" className="mr-1">
                            {e.template.name}
                          </Badge>
                        ))
                      ) : (
                        <Badge variant="gray">未报名</Badge>
                      )}
                    </TD>
                    <TD>
                      <span className={remaining > 0 && remaining < 3 ? "font-medium text-amber-600" : ""}>
                        {remaining}
                      </span>
                    </TD>
                    <TD className="text-slate-500">{formatDate(s.createdAt)}</TD>
                    <TD>
                      <Link href={`/students/${s.id}`}>
                        <Button variant="ghost" size="sm">查看</Button>
                      </Link>
                    </TD>
                  </TR>
                );
              })}
              {students.length === 0 && (
                <TR>
                  <TD colSpan={7} className="py-10 text-center text-slate-400">
                    暂无学员，点击右上角新建
                  </TD>
                </TR>
              )}
            </TBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
