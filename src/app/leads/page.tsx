import Link from "next/link";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/table";
import { formatDate } from "@/lib/utils";
import { addLead, updateLeadStatus, generatePoster } from "@/server/crm";

const sourceLabel: Record<string, string> = { DOUYIN: "抖音", REFERRAL: "转介绍", GROUND: "地推", WECHAT: "微信", OTHER: "其他" };
const statusColor: Record<string, any> = { NEW: "gray", CONTACTED: "blue", QUOTED: "yellow", WON: "green", LOST: "red" };

export default async function LeadsPage() {
  const [leads, renewals, posters] = await Promise.all([
    prisma.lead.findMany({
      include: { owner: { select: { name: true } }, student: { select: { id: true, name: true } } },
      orderBy: { createdAt: "desc" },
    }),
    // 续费/升班提醒：剩余课时<3 或 即将结课
    prisma.enrollment.findMany({
      where: { status: "ACTIVE" },
      include: { student: { select: { id: true, name: true } }, template: { select: { name: true } } },
    }),
    prisma.poster.findMany({ orderBy: { createdAt: "desc" }, take: 10 }),
  ]);

  const renewalList = renewals
    .map((e) => ({ ...e, remaining: e.totalLessons - e.usedLessons }))
    .filter((e) => e.remaining < 3 || e.usedLessons / e.totalLessons >= 0.8);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">线索与续费</h1>
        <p className="text-sm text-slate-500">轻量 CRM · 学员线索池 · 续费/升班提醒 · 转介绍海报</p>
      </div>

      {/* 续费提醒 */}
      {renewalList.length > 0 && (
        <Card className="border-amber-200 bg-amber-50">
          <CardHeader><CardTitle className="text-amber-800">续费/升班提醒（{renewalList.length}）</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {renewalList.map((e) => (
              <div key={e.id} className="flex items-center justify-between rounded bg-white p-3 text-sm">
                <div>
                  <Link href={`/students/${e.student.id}`} className="font-medium text-slate-900 hover:underline">{e.student.name}</Link>
                  <span className="ml-2 text-slate-500">{e.template.name} · 剩余 {e.remaining} 节 · 进度 {Math.round((e.usedLessons / e.totalLessons) * 100)}%</span>
                </div>
                <form action={generatePoster.bind(null, new FormData())}>
                  <input type="hidden" name="studentId" value={e.student.id} />
                  <input type="hidden" name="type" value="PROGRESS" />
                  <input type="hidden" name="title" value={`${e.student.name}的进步报告`} />
                  <Button size="sm" type="submit" variant="outline">生成进步海报促单</Button>
                </form>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        <Card className="md:col-span-2">
          <CardHeader><CardTitle>学员线索池</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <THead><TR><TH>姓名</TH><TH>电话</TH><TH>来源</TH><TH>状态</TH><TH>跟进人</TH><TH>时间</TH><TH></TH></TR></THead>
              <TBody>
                {leads.map((l) => (
                  <TR key={l.id}>
                    <TD className="font-medium text-slate-900">{l.name}</TD>
                    <TD>{l.phone}</TD>
                    <TD><Badge variant="gray">{sourceLabel[l.source]}</Badge></TD>
                    <TD><Badge variant={statusColor[l.status]}>{l.status}</Badge></TD>
                    <TD className="text-slate-500">{l.owner.name}</TD>
                    <TD className="text-slate-400">{formatDate(l.createdAt)}</TD>
                    <TD>
                      <Select defaultValue={l.status} onChange={(e) => updateLeadStatus(l.id, e.target.value)} className="h-7 text-xs">
                        <option value="NEW">新</option>
                        <option value="CONTACTED">已联系</option>
                        <option value="QUOTED">已报价</option>
                        <option value="WON">已成交</option>
                        <option value="LOST">流失</option>
                      </Select>
                    </TD>
                  </TR>
                ))}
                {leads.length === 0 && <TR><TD colSpan={7} className="py-6 text-center text-slate-400">暂无线索</TD></TR>}
              </TBody>
            </Table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>添加线索</CardTitle></CardHeader>
          <CardContent>
            <form action={addLead} className="space-y-3">
              <Field label="姓名 *"><Input name="name" required /></Field>
              <Field label="电话 *"><Input name="phone" required /></Field>
              <Field label="来源">
                <Select name="source" defaultValue="OTHER">
                  <option value="DOUYIN">抖音</option>
                  <option value="REFERRAL">转介绍</option>
                  <option value="GROUND">地推</option>
                  <option value="WECHAT">微信</option>
                  <option value="OTHER">其他</option>
                </Select>
              </Field>
              <Field label="备注"><Textarea name="note" /></Field>
              <Button type="submit" className="w-full">添加线索</Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* 转介绍海报 */}
      <Card>
        <CardHeader><CardTitle>转介绍海报</CardTitle></CardHeader>
        <CardContent>
          <form action={generatePoster} className="mb-4 grid gap-2 md:grid-cols-4">
            <Select name="type" defaultValue="EVENT">
              <option value="PROGRESS">学员进步海报</option>
              <option value="EVENT">活动海报</option>
            </Select>
            <Input name="title" placeholder="海报标题" required />
            <Input name="studentId" placeholder="学员ID（可选）" />
            <Button type="submit">生成海报</Button>
          </form>
          <div className="grid gap-3 md:grid-cols-3">
            {posters.map((p) => (
              <div key={p.id} className="rounded-lg border p-4">
                <div className="flex items-center justify-between">
                  <Badge variant="blue">{p.type}</Badge>
                  <span className="text-xs text-slate-400">扫码 {p.scanCount} 次</span>
                </div>
                <h3 className="mt-2 font-medium text-slate-900">{p.title}</h3>
                {p.content && <p className="mt-1 text-sm text-slate-500">{p.content}</p>}
                <div className="mt-3 flex h-32 items-center justify-center rounded bg-slate-100 text-xs text-slate-400">
                  二维码：{p.qrcodeUrl}
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
