import { prisma } from "@/lib/prisma";
import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/input";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/table";
import { formatDateTime, percent } from "@/lib/utils";
import { loanEquipment, returnEquipment } from "@/server/crm";

export default async function EquipmentPage() {
  let coachId: string | null = null;
  try { coachId = (await requireUser()).id; } catch {}

  const monthStart = new Date(new Date().setDate(1));
  monthStart.setHours(0, 0, 0, 0);

  const [equipment, loans, monthLessons] = await Promise.all([
    prisma.equipment.findMany({ include: { venue: { select: { name: true } } } }),
    prisma.equipmentLoan.findMany({
      include: { equipment: { select: { name: true } } },
      orderBy: { loanedAt: "desc" },
      take: 30,
    }),
    prisma.lesson.findMany({
      where: { coachId: coachId ?? undefined, status: "COMPLETED", startAt: { gte: monthStart } },
      include: { enrollment: { select: { priceCents: true, classType: true } } },
    }),
  ]);

  const totalLessons = monthLessons.length;
  const revenueCents = monthLessons.reduce((a, l) => a + (l.enrollment.priceCents / l.enrollment.totalLessons || 0), 0);
  const privateCount = monthLessons.filter((l) => l.enrollment.classType === "PRIVATE").length;
  const fillRate = totalLessons ? Math.round((privateCount / totalLessons) * 100) : 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">教具库存与工作量</h1>
        <p className="text-sm text-slate-500">教具领用记录 · 教练工作量统计 · 课提核对</p>
      </div>

      {/* 工作量统计 */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {[
          { label: "本月课时", value: totalLessons },
          { label: "耗课金额", value: `¥${(revenueCents / 100).toFixed(0)}` },
          { label: "私教占比", value: `${fillRate}%` },
          { label: "满班率", value: `${fillRate}%` },
        ].map((s) => (
          <Card key={s.label}>
            <CardContent className="p-5">
              <div className="text-sm text-slate-500">{s.label}</div>
              <div className="mt-1 text-2xl font-bold text-slate-900">{s.value}</div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {/* 教具库存 */}
        <Card>
          <CardHeader><CardTitle>教具库存</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <THead><TR><TH>名称</TH><TH>总数</TH><TH>可用</TH><TH>使用率</TH></TR></THead>
              <TBody>
                {equipment.map((e) => {
                  const used = e.total - e.available;
                  return (
                    <TR key={e.id}>
                      <TD className="font-medium">{e.name}</TD>
                      <TD>{e.total}</TD>
                      <TD><span className={e.available < 3 ? "text-amber-600 font-medium" : ""}>{e.available}</span></TD>
                      <TD>
                        <div className="flex items-center gap-2">
                          <div className="h-1.5 w-16 rounded bg-slate-100">
                            <div className="h-1.5 rounded bg-brand-500" style={{ width: percent(used, e.total) }} />
                          </div>
                          <span className="text-xs text-slate-400">{percent(used, e.total)}</span>
                        </div>
                      </TD>
                    </TR>
                  );
                })}
              </TBody>
            </Table>

            <form action={loanEquipment} className="mt-4 grid grid-cols-3 gap-2">
              <Select name="equipmentId">
                {equipment.map((e) => (
                  <option key={e.id} value={e.id}>{e.name}（可用{e.available}）</option>
                ))}
              </Select>
              <Input name="quantity" type="number" defaultValue={1} min={1} />
              <Button type="submit">领用</Button>
            </form>
          </CardContent>
        </Card>

        {/* 领用记录 */}
        <Card>
          <CardHeader><CardTitle>领用记录</CardTitle></CardHeader>
          <CardContent>
            <div className="space-y-2">
              {loans.map((l) => (
                <div key={l.id} className="flex items-center justify-between rounded border p-2 text-sm">
                  <div>
                    <span className="font-medium">{l.equipment.name}</span> × {l.quantity}
                    <span className="ml-2 text-slate-400">{formatDateTime(l.loanedAt)}</span>
                  </div>
                  {l.returnedAt ? (
                    <Badge variant="green">已归还</Badge>
                  ) : (
                    <form action={returnEquipment.bind(null, l.id)}>
                      <Button size="sm" type="submit" variant="outline">归还</Button>
                    </form>
                  )}
                </div>
              ))}
              {loans.length === 0 && <p className="text-sm text-slate-400">暂无领用记录</p>}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
