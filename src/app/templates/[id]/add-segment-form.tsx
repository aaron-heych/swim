"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea, Field } from "@/components/ui/input";
import { Dialog } from "@/components/ui/dialog";
import { addSegment } from "@/server/templates";

const segmentTypes: Record<string, string> = {
  WARMUP: "热身",
  MAIN: "主项练习",
  DRILL: "技术分解",
  GAME: "游戏/竞赛",
  RELAX: "放松",
  SUMMARY: "总结",
  SAFETY: "安全节点",
  BREATHING: "呼吸强化",
  KICK: "腿部专项",
  ARM: "手臂专项",
};

export function AddSegmentForm({ templateLessonId, lessonOrder }: { templateLessonId: string; lessonOrder: number }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)}>+ 添加环节</Button>
      <Dialog open={open} onOpenChange={setOpen} title={`第${lessonOrder}节课 · 添加环节（乐高块）`}>
        <form action={addSegment.bind(null, templateLessonId)} className="space-y-3" onSubmit={() => setOpen(false)}>
          <div className="grid grid-cols-2 gap-3">
            <Field label="环节类型">
              <Select name="type" defaultValue="MAIN">
                {Object.entries(segmentTypes).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </Select>
            </Field>
            <Field label="建议时长(分钟)">
              <Input name="durationMin" type="number" placeholder="如 10" />
            </Field>
          </div>
          <Field label="环节名称 *">
            <Input name="name" required placeholder="如：水中行走游戏" />
          </Field>
          <Field label="详细说明">
            <Textarea name="content" placeholder="练习要点、组织方式、口令等" />
          </Field>
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input type="checkbox" name="isCore" className="rounded" />
            标记为核心/安全节点（引用后不可删改）
          </label>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>取消</Button>
            <Button type="submit">添加</Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
