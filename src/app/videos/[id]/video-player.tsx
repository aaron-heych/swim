"use client";
import { useRef, useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input, Textarea, Field } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { addAnnotation, deleteAnnotation, saveCoachFeedback, setCompareVideo } from "@/server/videos";
import { formatDateTime } from "@/lib/utils";

type Annotation = {
  id: string;
  timeSec: number;
  x: number | null;
  y: number | null;
  label: string;
  note: string | null;
  createdAt: Date;
};

export function VideoPlayer({
  videoId,
  url,
  annotations,
  coachFeedback,
  compareUrl,
  otherVideos,
}: {
  videoId: string;
  url: string;
  annotations: Annotation[];
  coachFeedback: string | null;
  compareUrl: string | null;
  otherVideos: { id: string; title: string }[];
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const compareRef = useRef<HTMLVideoElement>(null);
  const [time, setTime] = useState(0);
  const [label, setLabel] = useState("");
  const [note, setNote] = useState("");
  const [feedback, setFeedback] = useState(coachFeedback ?? "");
  const [compareId, setCompareId] = useState("");

  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;
    const onTime = () => setTime(v.currentTime);
    v.addEventListener("timeupdate", onTime);
    return () => v.removeEventListener("timeupdate", onTime);
  }, []);

  const seekTo = (t: number) => {
    if (videoRef.current) videoRef.current.currentTime = t;
  };

  const stepFrame = (delta: number) => {
    if (videoRef.current) videoRef.current.currentTime += delta;
  };

  const syncCompare = () => {
    if (compareRef.current && videoRef.current) {
      compareRef.current.currentTime = videoRef.current.currentTime;
    }
  };

  return (
    <div className="space-y-4">
      {/* 视频区域 */}
      <div className="grid gap-3 md:grid-cols-2">
        <div>
          <video
            ref={videoRef}
            src={url}
            controls
            className="w-full rounded-lg bg-black"
            style={{ aspectRatio: "16/9" }}
          />
          <div className="mt-2 flex items-center gap-2">
            <Button size="sm" variant="outline" onClick={() => stepFrame(-1 / 30)}>◀ 帧</Button>
            <Button size="sm" variant="outline" onClick={() => stepFrame(1 / 30)}>帧 ▶</Button>
            <span className="text-sm text-slate-500">当前 {time.toFixed(2)}s</span>
          </div>
        </div>
        {compareUrl && (
          <div>
            <video
              ref={compareRef}
              src={compareUrl}
              controls
              className="w-full rounded-lg bg-black"
              style={{ aspectRatio: "16/9" }}
            />
            <Button size="sm" variant="outline" className="mt-2" onClick={syncCompare}>
              同步对比时间点
            </Button>
          </div>
        )}
      </div>

      {/* 添加标注 */}
      <div className="rounded-lg border p-4">
        <h3 className="mb-3 font-medium text-slate-900">在当前帧添加标注</h3>
        <form
          action={async (fd: FormData) => {
            fd.set("timeSec", time.toString());
            await addAnnotation(videoId, fd);
            setLabel("");
            setNote("");
          }}
          className="grid gap-2 md:grid-cols-3"
        >
          <Input
            name="label"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder="标注内容，如：换气时机偏晚"
            required
          />
          <Input
            name="note"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="修改建议（可选）"
          />
          <Button type="submit">在 {time.toFixed(2)}s 添加标注</Button>
        </form>
      </div>

      {/* 标注列表 */}
      <div className="space-y-2">
        <h3 className="font-medium text-slate-900">标注列表（{annotations.length}）</h3>
        {annotations
          .slice()
          .sort((a, b) => a.timeSec - b.timeSec)
          .map((a) => (
            <div key={a.id} className="flex items-start gap-3 rounded-md border p-3">
              <Button size="sm" variant="outline" onClick={() => seekTo(a.timeSec)}>
                {a.timeSec.toFixed(2)}s
              </Button>
              <div className="flex-1">
                <div className="font-medium text-slate-900">{a.label}</div>
                {a.note && <p className="mt-1 text-sm text-slate-500">{a.note}</p>}
              </div>
              <form action={deleteAnnotation.bind(null, videoId, a.id)}>
                <Button size="sm" type="submit" variant="ghost" className="text-red-500">删除</Button>
              </form>
            </div>
          ))}
        {annotations.length === 0 && <p className="text-sm text-slate-400">暂无标注，播放视频后在关键帧添加</p>}
      </div>

      {/* 教练修改意见 */}
      <div className="rounded-lg border p-4">
        <h3 className="mb-3 font-medium text-slate-900">教练修改意见（推送给学员）</h3>
        <Textarea
          value={feedback}
          onChange={(e) => setFeedback(e.target.value)}
          placeholder="整体动作评价与修改建议，如：换气时抬头过高，建议侧转头，保持一只耳朵在水中"
          className="min-h-[100px]"
        />
        <div className="mt-2 flex justify-end">
          <form action={saveCoachFeedback.bind(null, videoId, feedback)}>
            <Button type="submit">保存修改意见</Button>
          </form>
        </div>
      </div>

      {/* 设置对比视频 */}
      <div className="rounded-lg border p-4">
        <h3 className="mb-3 font-medium text-slate-900">前后对比视频</h3>
        <div className="flex gap-2">
          <Select value={compareId} onChange={(e) => setCompareId(e.target.value)} className="flex-1">
            <option value="">选择对比视频</option>
            {otherVideos.map((v) => (
              <option key={v.id} value={v.id}>{v.title}</option>
            ))}
          </Select>
          {compareId && (
            <form action={setCompareVideo.bind(null, videoId, compareId)}>
              <Button type="submit">设为对比</Button>
            </form>
          )}
        </div>
        {compareUrl && <Badge variant="green" className="mt-2">已设置对比视频</Badge>}
      </div>
    </div>
  );
}
