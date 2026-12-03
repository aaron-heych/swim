"use client";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/input";
import { uploadVideo } from "@/server/videos";

export function UploadForm({
  students,
  defaultStudentId,
}: {
  students: { id: string; name: string }[];
  defaultStudentId?: string;
}) {
  const formRef = useRef<HTMLFormElement>(null);
  const [fileName, setFileName] = useState("");
  return (
    <form ref={formRef} action={uploadVideo} className="grid gap-3 md:grid-cols-4">
      <Field label="学员">
        <Select name="studentId" defaultValue={defaultStudentId ?? ""} required>
          <option value="" disabled>选择学员</option>
          {students.map((s) => (
            <option key={s.id} value={s.id}>{s.name}</option>
          ))}
        </Select>
      </Field>
      <Field label="视频标题">
        <Input name="title" required placeholder="如：蛙泳换气动作" />
      </Field>
      <Field label="视频文件">
        <input
          name="file"
          type="file"
          accept="video/*"
          required
          onChange={(e) => setFileName(e.target.files?.[0]?.name ?? "")}
          className="flex h-9 w-full rounded-md border border-slate-200 bg-white px-3 py-1 text-sm file:mr-3 file:rounded file:border-0 file:bg-brand-50 file:px-2 file:text-brand-700"
        />
      </Field>
      <div className="flex items-end">
        <Button type="submit" className="w-full">上传并分析</Button>
      </div>
      {fileName && <p className="md:col-span-4 text-xs text-slate-400">已选择：{fileName}</p>}
    </form>
  );
}
