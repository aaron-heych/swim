import Link from "next/link";
import { prisma } from "@/lib/prisma";
import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea, Select } from "@/components/ui/input";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/table";
import { formatDateTime, formatDate } from "@/lib/utils";
import { saveSafetyChecklist, reportEmergency, addCertification, lifeguardCheckIn, lifeguardCheckOut, resolveEmergency } from "@/server/safety";

export default async function SafetyPage() {
  let user: any = null;
  try { user = await requireUser(); } catch {}

  const todayStart = new Date(new Date().setHours(0, 0, 0, 0));
  const todayEnd = new Date(new Date().setHours(23, 59, 59, 999));

  const [todayLessons, certs, emergencies, lifeguardRecords] = await Promise.all([
    prisma.lesson.findMany({
      where: { startAt: { gte: todayStart, lt: todayEnd } },
      include: {
        enrollment: { include: { student: { select: { name: true } } } },
        safetyChecklist: true,
      },
      orderBy: { startAt: "asc" },
    }),
    prisma.certification.findMany({ where: { userId: user?.id }, orderBy: { expireAt: "asc" } }),
    prisma.emergency.findMany({ orderBy: { createdAt: "desc" }, take: 20, include: { reporter: { select: { name: true } } } }),
    prisma.lifeguardDutyRecord.findMany({ where: { offDutyAt: null }, orderBy: { onDutyAt: "desc" } }),
  ]);

  const now = new Date();
  const expiringSoon = certs.filter((c) => {
    const days = (c.expireAt.getTime() - now.getTime()) / 86400000;
    return days <= 30;
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">安全合规</h1>
        <p className="text-sm text-slate-500">高危项目留痕免责 · 救生设施完好率 100%</p>
      </div>

      {expiringSoon.length > 0 && (
        <Card className="border-red-200 bg-red-50">
          <CardHeader><CardTitle className="text-red-800">⚠ 证照即将到期（{expiringSoon.length}）</CardTitle></CardHeader>
          <CardContent className="space-y-1 text-sm">
            {expiringSoon.map((c) => (
              <div key={c.id} className="flex justify-between">
                <span>{c.type} · {c.number}</span>
                <span className="text-red-600">到期：{formatDate(c.expireAt)}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* 课前安全检查清单 */}
      <Card>
        <CardHeader><CardTitle>今日课前安全检查清单</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          {todayLessons.map((l) => (
            <div key={l.id} className="rounded-md border p-3">
              <div className="mb-2 flex items-center justify-between">
                <div>
                  <span className="font-medium text-slate-900">{l.enrollment.student.name}</span>
                  <span className="ml-2 text-sm text-slate-500">{formatDateTime(l.startAt)}</span>
                </div>
                <Badge variant={l.safetyChecklist?.checkedAt ? "green" : "red"}>
                  {l.safetyChecklist?.checkedAt ? "已确认" : "待检查"}
                </Badge>
              </div>
              <form action={saveSafetyChecklist.bind(null, l.id)} className="grid grid-cols-2 gap-2 md:grid-cols-5">
                {[
                  ["waterQuality", "水质"],
                  ["waterTemp", "水温"],
                  ["rescueEquip", "救生器材位置"],
                  ["healthCheck", "学员健康问询"],
                  ["floatGear", "浮具检查"],
                ].map(([k, label]) => (
                  <label key={k} className="flex items-center gap-2 text-sm text-slate-600">
                    <input
                      type="checkbox"
                      name={k}
                      defaultChecked={(l.safetyChecklist as any)?.[k]}
                      className="rounded"
                    />
                    {label}
                  </label>
                ))}
                <div className="col-span-full mt-2 flex items-center gap-2">
                  <Input name="note" placeholder="异常说明（可选）" defaultValue={l.safetyChecklist?.note ?? ""} className="flex-1" />
                  <Button size="sm" type="submit">确认</Button>
                </div>
              </form>
            </div>
          ))}
          {todayLessons.length === 0 && <p className="text-sm text-slate-400">今日无课</p>}
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        {/* 证照管理 */}
        <Card>
          <CardHeader><CardTitle>我的证照</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <THead><TR><TH>类型</TH><TH>编号</TH><TH>到期</TH></TR></THead>
              <TBody>
                {certs.map((c) => {
                  const days = (c.expireAt.getTime() - now.getTime()) / 86400000;
                  return (
                    <TR key={c.id}>
                      <TD>{c.type}</TD><TD>{c.number}</TD>
                      <TD><Badge variant={days < 0 ? "red" : days < 30 ? "yellow" : "green"}>{formatDate(c.expireAt)}</Badge></TD>
                    </TR>
                  );
                })}
              </TBody>
            </Table>
            <form action={addCertification} className="mt-4 grid grid-cols-2 gap-2">
              <Select name="type" defaultValue="救生员证">
                <option>救生员证</option><option>教练员证</option><option>急救证</option>
              </Select>
              <Input name="number" placeholder="证照编号" required />
              <Input name="issuedAt" type="date" required />
              <Input name="expireAt" type="date" required />
              <Button type="submit" className="col-span-2">添加证照</Button>
            </form>
          </CardContent>
        </Card>

        {/* 救生员在岗 */}
        <Card>
          <CardHeader><CardTitle>救生员在岗打卡</CardTitle></CardHeader>
          <CardContent>
            <div className="space-y-2">
              {lifeguardRecords.map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded border p-2 text-sm">
                  <span>在岗自 {formatDateTime(r.onDutyAt)}</span>
                  <form action={lifeguardCheckOut.bind(null, r.id)}>
                    <Button size="sm" type="submit">下岗打卡</Button>
                  </form>
                </div>
              ))}
              {lifeguardRecords.length === 0 && <p className="text-sm text-slate-400">当前无在岗救生员</p>}
            </div>
            <form action={lifeguardCheckIn} className="mt-3">
              <Button type="submit" variant="outline">救生员上岗打卡</Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* 应急上报 */}
      <Card>
        <CardHeader><CardTitle>应急上报</CardTitle></CardHeader>
        <CardContent>
          <form action={reportEmergency} className="grid gap-2 md:grid-cols-3">
            <Select name="type" defaultValue="CRAMP">
              <option value="CRAMP">抽筋</option>
              <option value="CHOKING">呛水</option>
              <option value="OTHER">其他</option>
            </Select>
            <Input name="lessonId" placeholder="关联课时ID（可选）" className="md:col-span-2" />
            <Textarea name="description" placeholder="情况描述与处理过程" required className="md:col-span-3" />
            <Button type="submit" variant="destructive" className="md:col-span-3">上报突发事件</Button>
          </form>
          <div className="mt-4 space-y-2">
            {emergencies.map((e) => (
              <div key={e.id} className="rounded border p-2 text-sm">
                <div className="flex justify-between">
                  <span><Badge variant="red">{e.type}</Badge> {e.description}</span>
                  <span className="text-slate-400">{formatDateTime(e.createdAt)}</span>
                </div>
                {e.resolution ? (
                  <p className="mt-1 text-emerald-600">已处理：{e.resolution}</p>
                ) : (
                  <form action={resolveEmergency.bind(null, e.id, "已现场处理")} className="mt-1">
                    <Button size="sm" type="submit" variant="outline">标记已处理</Button>
                  </form>
                )}
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
