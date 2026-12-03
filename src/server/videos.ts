"use server";
import { prisma } from "@/lib/prisma";
import { requireUser } from "@/lib/auth";
import { revalidatePath } from "next/cache";
import { writeFileSync, mkdirSync } from "fs";
import { join } from "path";
import { randomUUID } from "crypto";

// 上传视频（接收 base64，写入本地 uploads 目录；生产请替换为 OSS/S3）
export async function uploadVideo(form: FormData) {
  await requireUser();
  const studentId = form.get("studentId") as string;
  const title = form.get("title") as string;
  const file = form.get("file") as File;

  if (!file) throw new Error("未选择文件");
  const buf = Buffer.from(await file.arrayBuffer());
  const uploadDir = process.env.UPLOAD_DIR ?? "./uploads";
  mkdirSync(uploadDir, { recursive: true });
  const ext = file.name.split(".").pop() ?? "mp4";
  const filename = `${randomUUID()}.${ext}`;
  writeFileSync(join(uploadDir, filename), buf);
  const url = `/uploads/${filename}`;

  const video = await prisma.video.create({
    data: {
      studentId,
      title,
      url,
    },
  });
  revalidatePath("/videos");
  return video;
}

// 添加标注
export async function addAnnotation(videoId: string, form: FormData) {
  await requireUser();
  await prisma.videoAnnotation.create({
    data: {
      videoId,
      timeSec: Number(form.get("timeSec")),
      x: form.get("x") ? Number(form.get("x")) : null,
      y: form.get("y") ? Number(form.get("y")) : null,
      label: form.get("label") as string,
      note: (form.get("note") as string) || null,
    },
  });
  revalidatePath(`/videos/${videoId}`);
}

// 删除标注
export async function deleteAnnotation(videoId: string, annotationId: string) {
  await requireUser();
  await prisma.videoAnnotation.delete({ where: { id: annotationId } });
  revalidatePath(`/videos/${videoId}`);
}

// 保存教练修改意见
export async function saveCoachFeedback(videoId: string, feedback: string) {
  await requireUser();
  await prisma.video.update({ where: { id: videoId }, data: { coachFeedback: feedback } });
  revalidatePath(`/videos/${videoId}`);
}

// 设置对比视频（前后对比）
export async function setCompareVideo(videoId: string, compareId: string) {
  await requireUser();
  await prisma.video.update({ where: { id: videoId }, data: { compareVideoId: compareId } });
  revalidatePath(`/videos/${videoId}`);
}
