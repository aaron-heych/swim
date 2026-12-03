"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea, Field } from "@/components/ui/input";
import { Dialog } from "@/components/ui/dialog";
import { addCommunication, addGrowthRecord } from "@/server/students";
import { useActionState } from "react";

export function AddCommunicationForm({ studentId }: { studentId: string }) {
  const [open, setOpen] = useState(false);
  const [content, setContent] = useState("");
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)}>+ 记录沟通</Button>
      <Dialog open={open} onOpenChange={setOpen} title="记录家校沟通">
        <form
          action={async () => {
            await addCommunication(studentId, "FROM_COACH", content);
            setContent("");
            setOpen(false);
          }}
          className="space-y-3"
        >
          <Field label="沟通内容">
            <Textarea value={content} onChange={(e) => setContent(e.target.value)} placeholder="如：今天敢跳水了，建议家长多鼓励" required />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>取消</Button>
            <Button type="submit">保存</Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}

export function AddGrowthForm({ studentId }: { studentId: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)}>+ 记录成长</Button>
      <Dialog open={open} onOpenChange={setOpen} title="添加成长档案记录">
        <form action={addGrowthRecord.bind(null, studentId)} className="space-y-3" onSubmit={() => setOpen(false)}>
          <div className="grid grid-cols-2 gap-3">
            <Field label="类型">
              <Select name="type" defaultValue="METRIC">
                <option value="METRIC">测评数据</option>
                <option value="PHOTO">照片</option>
                <option value="VIDEO">视频</option>
              </Select>
            </Field>
            <Field label="指标名">
              <Input name="metricKey" placeholder="如 fiftyMeterTime" />
            </Field>
            <Field label="数值">
              <Input name="metricValue" type="number" step="0.01" placeholder="如 52.3" />
            </Field>
            <Field label="媒体URL">
              <Input name="mediaUrl" placeholder="照片/视频地址" />
            </Field>
          </div>
          <Field label="备注">
            <Textarea name="note" placeholder="如：蹬壁滑行距离进步明显" />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>取消</Button>
            <Button type="submit">保存</Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
