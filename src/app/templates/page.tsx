import Link from "next/link";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/table";

const strokeLabel: Record<string, string> = {
  WATER_ADAPT: "怕水适应",
  BREASTSTROKE: "蛙泳",
  FREESTYLE: "自由泳",
  BACKSTROKE: "仰泳",
  BUTTERFLY: "蝶泳",
  MIXED: "四式精进",
};

export default async function TemplatesPage() {
  const templates = await prisma.courseTemplate.findMany({
    include: {
      author: { select: { name: true } },
      lessons: { select: { id: true, _count: { select: { segments: true } } } },
      _count: { select: { enrollments: true } },
    },
    orderBy: [{ isStandard: "desc" }, { level: "asc" }, { createdAt: "desc" }],
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-900">课程模板库</h1>
          <p className="text-sm text-slate-500">分级进度体系 · 乐高式课程包 · 标准模板核心节点不可删改</p>
        </div>
        <Link href="/templates/new">
          <Button>+ 新建模板</Button>
        </Link>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {templates.map((t) => (
          <Card key={t.id}>
            <CardHeader>
              <div className="flex items-start justify-between">
                <CardTitle className="text-base">{t.name}</CardTitle>
                {t.isStandard ? <Badge variant="yellow">标准</Badge> : <Badge variant="gray">私有</Badge>}
              </div>
              <div className="flex flex-wrap gap-1 pt-1">
                <Badge variant="blue">{strokeLabel[t.stroke]}</Badge>
                <Badge variant="gray">L{t.level}</Badge>
                <Badge variant="green">{t.totalLessons}课时</Badge>
              </div>
            </CardHeader>
            <CardContent>
              <p className="line-clamp-2 text-sm text-slate-500">{t.goal}</p>
              <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
                <span>作者：{t.author.name}</span>
                <span>{t._count.enrollments} 人在学</span>
              </div>
              <div className="mt-3 flex gap-2">
                <Link href={`/templates/${t.id}`}>
                  <Button variant="outline" size="sm" className="flex-1">查看/编辑</Button>
                </Link>
              </div>
            </CardContent>
          </Card>
        ))}
        {templates.length === 0 && (
          <Card className="md:col-span-3">
            <CardContent className="py-10 text-center text-slate-400">
              暂无模板。可先运行 <code className="rounded bg-slate-100 px-1">npm run prisma:seed</code> 导入标准模板。
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
