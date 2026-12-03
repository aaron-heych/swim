import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { AddSegmentForm } from "./add-segment-form";
import { forkTemplate, deleteSegment } from "@/server/templates";

const segLabel: Record<string, string> = {
  WARMUP: "热身", MAIN: "主项", DRILL: "分解", GAME: "游戏", RELAX: "放松",
  SUMMARY: "总结", SAFETY: "安全", BREATHING: "呼吸", KICK: "腿", ARM: "手",
};
const segColor: Record<string, any> = {
  WARMUP: "yellow", MAIN: "blue", DRILL: "blue", GAME: "green", RELAX: "gray",
  SUMMARY: "gray", SAFETY: "red", BREATHING: "yellow", KICK: "blue", ARM: "blue",
};

export default async function TemplateDetailPage({ params }: { params: { id: string } }) {
  const t = await prisma.courseTemplate.findUnique({
    where: { id: params.id },
    include: { lessons: { include: { segments: { orderBy: { order: "asc" } } }, orderBy: { order: "asc" } } } },
  });
  if (!t) notFound();

  return (
    <div className="space-y-6">
      <Link href="/templates" className="text-sm text-slate-500 hover:text-slate-700">← 返回模板库</Link>

      <Card>
        <CardContent className="p-6">
          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">{t.name}</h1>
              <div className="mt-2 flex flex-wrap gap-2">
                <Badge variant="blue">{t.stroke}</Badge>
                <Badge variant="gray">分级 L{t.level}</Badge>
                <Badge variant="green">{t.totalLessons}课时</Badge>
                {t.isStandard ? <Badge variant="yellow">标准模板</Badge> : <Badge variant="gray">私有</Badge>}
              </div>
              <p className="mt-3 text-sm text-slate-600"><b>完成目标：</b>{t.goal}</p>
              {t.description && <p className="mt-1 text-sm text-slate-500">{t.description}</p>}
            </div>
            {t.isStandard && (
              <form action={forkTemplate.bind(null, t.id)}>
                <Button type="submit" variant="outline">引用并生成我的副本</Button>
              </form>
            )}
          </div>
        </CardContent>
      </Card>

      <div className="space-y-3">
        {t.lessons.map((lesson) => (
          <Card key={lesson.id}>
            <CardHeader className="flex-row items-center justify-between">
              <div>
                <CardTitle>第 {lesson.order} 节：{lesson.title}</CardTitle>
                {lesson.objective && <p className="mt-1 text-sm text-slate-500">目标：{lesson.objective}</p>}
              </div>
              <AddSegmentForm templateLessonId={lesson.id} lessonOrder={lesson.order} />
            </CardHeader>
            <CardContent>
              {lesson.segments.length === 0 ? (
                <p className="text-sm text-slate-400">暂无环节，点击右上角添加</p>
              ) : (
                <div className="space-y-2">
                  {lesson.segments.map((s) => (
                    <div key={s.id} className="flex items-start gap-3 rounded-md border p-3">
                      <Badge variant={segColor[s.type]}>{segLabel[s.type]}</Badge>
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-slate-900">{s.name}</span>
                          {s.isCore && <Badge variant="red">核心/安全</Badge>}
                          {s.durationMin && <span className="text-xs text-slate-400">{s.durationMin}分钟</span>}
                        </div>
                        {s.content && <p className="mt-1 text-sm text-slate-500">{s.content}</p>}
                      </div>
                      {!s.isCore && (
                        <form action={async () => { "use server"; await deleteSegment(s.id); }}>
                          <Button type="submit" size="sm" variant="ghost" className="text-red-500 hover:text-red-700">删除</Button>
                        </form>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
