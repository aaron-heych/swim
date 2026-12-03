import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea, Select } from "@/components/ui/input";
import { formatDateTime } from "@/lib/utils";
import { signIn, signOut, markAttendance, saveLessonRecord, toggleSegmentDone } from "@/server/lessons";

const segLabel: Record<string, string> = {
  WARMUP: "热身", MAIN: "主项", DRILL: "分解", GAME: "游戏", RELAX: "放松",
  SUMMARY: "总结", SAFETY: "安全", BREATHING: "呼吸", KICK: "腿", ARM: "手",
};

export default async function LessonDetailPage({ params }: { params: { id: string } }) {
  const lesson = await prisma.lesson.findUnique({
    where: { id: params.id },
    include: {
      enrollment: { include: { student: true, template: { select: { name: true } } } },
      segments: { orderBy: { order: "asc" } },
      attendances: { include: { student: { select: { id: true, name: true } } } },
      record: true,
      safetyChecklist: true,
    },
  });
  if (!lesson) notFound();
  const student = lesson.enrollment.student;
  const att = lesson.attendances.find((a) => a.studentId === student.id);

  return (
    <div className="space-y-6">
      <Link href="/lessons" className="text-sm text-slate-500 hover:text-slate-700">← 返回课时列表</Link>

      <Card>
        <CardContent className="p-6">
          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">
                {student.name} · 第{lesson.order}节
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                {lesson.enrollment.template.name} · {formatDateTime(lesson.startAt)} - {formatDateTime(lesson.endAt)}
              </p>
            </div>
            <Badge variant={lesson.status === "COMPLETED" ? "green" : "blue"}>{lesson.status}</Badge>
          </div>
        </CardContent>
      </Card>

      {/* 签到打卡 */}
      <Card>
        <CardHeader><CardTitle>签到打卡 / 点名签退</CardTitle></CardHeader>
        <CardContent className="flex items-center gap-3">
          <span className="text-sm">学员：<b>{student.name}</b></span>
          <Badge variant={att ? "green" : "gray"}>{att?.status ?? "未签到"}</Badge>
          {att?.signInAt && <span className="text-xs text-slate-400">签到 {formatDateTime(att.signInAt)}</span>}
          <form action={signIn.bind(null, lesson.id, student.id)}>
            <Button size="sm" type="submit" variant="outline">签到</Button>
          </form>
          <form action={signOut.bind(null, lesson.id, student.id)}>
            <Button size="sm" type="submit" variant="outline">签退</Button>
          </form>
          <form action={markAttendance.bind(null, lesson.id, student.id, "ABSENT")}>
            <Button size="sm" type="submit" variant="ghost" className="text-red-500">标记缺勤</Button>
          </form>
        </CardContent>
      </Card>

      {/* 教案环节（乐高式） */}
      <Card>
        <CardHeader><CardTitle>本节教案环节</CardTitle></CardHeader>
        <CardContent className="space-y-2">
          {lesson.segments.map((s) => (
            <div key={s.id} className="flex items-start gap-3 rounded-md border p-3">
              <form action={toggleSegmentDone.bind(null, s.id, !s.done)}>
                <input type="checkbox" checked={s.done} readOnly className="mt-1 hidden" />
                <Button size="sm" type="submit" variant={s.done ? "default" : "outline"}>
                  {s.done ? "✓" : "○"}
                </Button>
              </form>
              <div className="flex-1">
                <div className="flex items-center gap-2">
                  <Badge variant="gray">{segLabel[s.type]}</Badge>
                  <span className={`font-medium ${s.done ? "text-slate-400 line-through" : "text-slate-900"}`}>{s.name}</span>
                </div>
                {s.content && <p className="mt-1 text-sm text-slate-500">{s.content}</p>}
                {s.note && <p className="mt-1 text-sm text-amber-600">课后备注：{s.note}</p>}
              </div>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* 课后教案记录 + 评价 */}
      <Card>
        <CardHeader><CardTitle>课后教案记录与评价</CardTitle></CardHeader>
        <CardContent>
          <form action={saveLessonRecord.bind(null, lesson.id)} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <Field label="热身记录"><Textarea name="warmupNote" defaultValue={lesson.record?.warmupNote ?? ""} /></Field>
              <Field label="主项记录"><Textarea name="mainNote" defaultValue={lesson.record?.mainNote ?? ""} /></Field>
              <Field label="游戏/竞赛记录"><Textarea name="gameNote" defaultValue={lesson.record?.gameNote ?? ""} /></Field>
              <Field label="放松记录"><Textarea name="relaxNote" defaultValue={lesson.record?.relaxNote ?? ""} /></Field>
            </div>
            <Field label="总结"><Textarea name="summaryNote" defaultValue={lesson.record?.summaryNote ?? ""} /></Field>
            <div className="grid grid-cols-2 gap-4">
              <Field label="评分 1-5">
                <Select name="rating" defaultValue={lesson.record?.rating?.toString() ?? ""}>
                  <option value="">未评分</option>
                  {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n} 星</option>)}
                </Select>
              </Field>
              <Field label="课后希望/作业">
                <Input name="homework" defaultValue={lesson.record?.homework ?? ""} placeholder="如：练习憋气20次" />
              </Field>
            </div>
            <Field label="教练评价（将推送给家长）">
              <Textarea name="evaluation" defaultValue={lesson.record?.evaluation ?? ""} placeholder="如：今天换气进步很大，敢于把脸埋入水中了" />
            </Field>
            <div className="flex justify-end">
              <Button type="submit">保存教案并完成本课</Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* 安全检查入口 */}
      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <CardTitle>课前安全检查</CardTitle>
          <Link href="/safety"><Button size="sm" variant="outline">前往检查清单</Button></Link>
        </CardHeader>
        <CardContent>
          {lesson.safetyChecklist ? (
            <Badge variant={lesson.safetyChecklist.checkedAt ? "green" : "yellow"}>
              {lesson.safetyChecklist.checkedAt ? "已完成" : "未完成"}
            </Badge>
          ) : (
            <Badge variant="red">未开始</Badge>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
