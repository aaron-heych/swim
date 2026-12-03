import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { formatDate } from "@/lib/utils";
import { VideoPlayer } from "./video-player";

export default async function VideoDetailPage({ params }: { params: { id: string } }) {
  const video = await prisma.video.findUnique({
    where: { id: params.id },
    include: {
      student: { select: { id: true, name: true } },
      annotations: { orderBy: { timeSec: "asc" } },
    },
  });
  if (!video) notFound();

  const compareVideo = video.compareVideoId
    ? await prisma.video.findUnique({ where: { id: video.compareVideoId }, select: { url: true } })
    : null;

  const otherVideos = await prisma.video.findMany({
    where: { studentId: video.studentId, id: { not: video.id } },
    select: { id: true, title: true },
  });

  return (
    <div className="space-y-6">
      <Link href="/videos" className="text-sm text-slate-500 hover:text-slate-700">← 返回视频列表</Link>

      <Card>
        <CardContent className="p-6">
          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">{video.title}</h1>
              <p className="mt-1 text-sm text-slate-500">
                学员：<Link href={`/students/${video.student.id}`} className="text-brand-600 hover:underline">{video.student.name}</Link>
                · 上传于 {formatDate(video.createdAt)}
              </p>
            </div>
            {video.coachFeedback && <Badge variant="green">已有修改意见</Badge>}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-6">
          <VideoPlayer
            videoId={video.id}
            url={video.url}
            annotations={video.annotations.map((a) => ({ ...a, createdAt: new Date(a.createdAt) }))}
            coachFeedback={video.coachFeedback}
            compareUrl={compareVideo?.url ?? null}
            otherVideos={otherVideos}
          />
        </CardContent>
      </Card>
    </div>
  );
}
