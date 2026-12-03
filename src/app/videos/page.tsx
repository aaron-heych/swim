import Link from "next/link";
import { prisma } from "@/lib/prisma";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/input";
import { Table, THead, TBody, TR, TH, TD } from "@/components/ui/table";
import { formatDate } from "@/lib/utils";
import { uploadVideo } from "@/server/videos";
import { UploadForm } from "./upload-form";

export default async function VideosPage({ searchParams }: { searchParams: { studentId?: string } }) {
  const [videos, students] = await Promise.all([
    prisma.video.findMany({
      include: { student: { select: { name: true } }, _count: { select: { annotations: true } } },
      orderBy: { createdAt: "desc" },
    }),
    prisma.student.findMany({ select: { id: true, name: true }, orderBy: { name: "asc" } }),
  ]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">视频分析</h1>
        <p className="text-sm text-slate-500">上传学员动作视频 · 帧步进标注 · 修改意见 · 前后对比</p>
      </div>

      <Card>
        <CardHeader><CardTitle>上传视频</CardTitle></CardHeader>
        <CardContent>
          <UploadForm students={students} defaultStudentId={searchParams.studentId} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>视频列表</CardTitle></CardHeader>
        <CardContent>
          <Table>
            <THead><TR><TH>标题</TH><TH>学员</TH><TH>标注数</TH><TH>上传时间</TH><TH></TH></TR></THead>
            <TBody>
              {videos.map((v) => (
                <TR key={v.id}>
                  <TD className="font-medium text-slate-900">{v.title}</TD>
                  <TD>{v.student.name}</TD>
                  <TD>{v._count.annotations}</TD>
                  <TD className="text-slate-400">{formatDate(v.createdAt)}</TD>
                  <TD>
                    <Link href={`/videos/${v.id}`}>
                      <Button variant="ghost" size="sm">分析</Button>
                    </Link>
                  </TD>
                </TR>
              ))}
              {videos.length === 0 && <TR><TD colSpan={5} className="py-6 text-center text-slate-400">暂无视频</TD></TR>}
            </TBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
