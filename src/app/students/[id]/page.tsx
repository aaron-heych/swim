import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/table";
import { ageFromBirth, formatDate, formatDateTime, percent } from "@/lib/utils";
import { AddCommunicationForm, AddGrowthForm } from "./forms";

export default async function StudentDetailPage({ params }: { params: { id: string } }) {
  const student = await prisma.student.findUnique({
    where: { id: params.id },
    include: {
      enrollments: {
        include: {
          template: { select: { name: true, stroke: true } },
          lessons: { select: { id: true, order: true, startAt: true, status: true }, orderBy: { order: "asc" } },
        },
        orderBy: { createdAt: "desc" },
      },
      growthRecords: { orderBy: { recordedAt: "desc" }, take: 20 },
      communications: { orderBy: { createdAt: "desc" }, take: 30 },
      trialAssessments: { orderBy: { createdAt: "desc" } },
    },
  });
  if (!student) notFound();

  const active = student.enrollments.filter((e) => e.status === "ACTIVE");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link href="/students" className="text-sm text-slate-500 hover:text-slate-700">← 返回学员列表</Link>
        <Link href={`/videos?studentId=${student.id}`}>
          <Button variant="outline" size="sm">上传/分析视频</Button>
        </Link>
      </div>

      {/* 档案头 */}
      <Card>
        <CardContent className="flex items-start justify-between p-6">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">{student.name}</h1>
            <div className="mt-2 flex flex-wrap gap-4 text-sm text-slate-500">
              <span>{ageFromBirth(student.birthDate) ? `${ageFromBirth(student.birthDate)}岁` : "年龄未知"}</span>
              <span>{student.gender === "MALE" ? "男" : student.gender === "FEMALE" ? "女" : ""}</span>
              {student.height && <span>{student.height}cm</span>}
              {student.weight && <span>{student.weight}kg</span>}
              {student.guardianName && <span>家长：{student.guardianName}（{student.guardianRelation}）{student.guardianPhone}</span>}
            </div>
            {student.note && <p className="mt-2 text-sm text-amber-600">⚠ {student.note}</p>}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        {/* 报名与课时 */}
        <Card>
          <CardHeader><CardTitle>报名与课时</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {student.enrollments.length === 0 && <p className="text-sm text-slate-400">暂无报名记录</p>}
            {student.enrollments.map((e) => {
              const remaining = e.totalLessons - e.usedLessons;
              return (
                <div key={e.id} className="rounded-md border p-3">
                  <div className="flex items-center justify-between">
                    <div className="font-medium text-slate-900">{e.template.name}</div>
                    <Badge variant={e.status === "ACTIVE" ? "green" : "gray"}>{e.status}</Badge>
                  </div>
                  <div className="mt-2 flex items-center gap-3 text-sm text-slate-500">
                    <span>已上 {e.usedLessons}/{e.totalLessons}</span>
                    <span>剩余 <b className={remaining < 3 ? "text-amber-600" : "text-slate-700"}>{remaining}</b></span>
                    <span>进度 {percent(e.usedLessons, e.totalLessons)}</span>
                  </div>
                  <div className="mt-2 h-1.5 w-full rounded bg-slate-100">
                    <div className="h-1.5 rounded bg-brand-500" style={{ width: percent(e.usedLessons, e.totalLessons) }} />
                  </div>
                </div>
              );
            })}
          </CardContent>
        </Card>

        {/* 试课评估 */}
        <Card>
          <CardHeader><CardTitle>试课评估</CardTitle></CardHeader>
          <CardContent>
            {student.trialAssessments.length === 0 ? (
              <p className="text-sm text-slate-400">暂无试课评估记录</p>
            ) : (
              <div className="space-y-2">
                {student.trialAssessments.map((t) => (
                  <div key={t.id} className="rounded-md border p-3 text-sm">
                    <div className="flex justify-between">
                      <span>水性{t.waterComfort} · 胆量{t.courage} · 协调{t.coordination} · 听从{t.compliance}</span>
                      <span className="text-slate-400">{formatDate(t.createdAt)}</span>
                    </div>
                    {t.suggestion && <p className="mt-1 text-brand-700">建议：{t.suggestion}</p>}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* 成长档案 */}
      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <CardTitle>成长档案</CardTitle>
          <AddGrowthForm studentId={student.id} />
        </CardHeader>
        <CardContent>
          <Table>
            <THead>
              <TR><TH>类型</TH><TH>指标</TH><TH>数值</TH><TH>备注</TH><TH>时间</TH></TR>
            </THead>
            <TBody>
              {student.growthRecords.map((g) => (
                <TR key={g.id}>
                  <TD><Badge variant="gray">{g.type}</Badge></TD>
                  <TD>{g.metricKey ?? "-"}</TD>
                  <TD>{g.metricValue ?? "-"}</TD>
                  <TD className="text-slate-500">{g.note ?? "-"}</TD>
                  <TD className="text-slate-400">{formatDate(g.recordedAt)}</TD>
                </TR>
              ))}
              {student.growthRecords.length === 0 && (
                <TR><TD colSpan={5} className="py-6 text-center text-slate-400">暂无记录</TD></TR>
              )}
            </TBody>
          </Table>
        </CardContent>
      </Card>

      {/* 家校沟通 */}
      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <CardTitle>家校沟通</CardTitle>
          <AddCommunicationForm studentId={student.id} />
        </CardHeader>
        <CardContent className="space-y-2">
          {student.communications.map((c) => (
            <div key={c.id} className={`flex ${c.direction === "FROM_COACH" ? "justify-end" : "justify-start"}`}>
              <div className={`max-w-[70%] rounded-lg px-3 py-2 text-sm ${c.direction === "FROM_COACH" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-700"}`}>
                <div>{c.content}</div>
                <div className={`mt-1 text-[10px] ${c.direction === "FROM_COACH" ? "text-brand-100" : "text-slate-400"}`}>
                  {c.direction === "FROM_COACH" ? "教练" : "家长"} · {formatDateTime(c.createdAt)}
                </div>
              </div>
            </div>
          ))}
          {student.communications.length === 0 && <p className="text-sm text-slate-400">暂无沟通记录</p>}
        </CardContent>
      </Card>
    </div>
  );
}
