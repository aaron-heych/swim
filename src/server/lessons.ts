"use server";
import { prisma } from "@/lib/prisma";
import { requireUser } from "@/lib/auth";
import { revalidatePath } from "next/cache";

// 排课：把已排课的 lesson 安排到具体时间/泳道
export async function scheduleLesson(form: FormData) {
  const user = await requireUser();
  const lessonId = form.get("lessonId") as string;
  const startAt = new Date(form.get("startAt") as string);
  const durationMin = Number(form.get("durationMin") || 60);
  const laneId = (form.get("laneId") as string) || null;

  const lesson = await prisma.lesson.findUnique({ where: { id: lessonId }, include: { enrollment: true } });
  if (!lesson) throw new Error("课时不存在");

  // 小班师生比校验
  const ct = lesson.enrollment.classType;
  if (ct === "SMALL") {
    const sameSlot = await prisma.lesson.count({
      where: { startAt, coachId: user.id, status: { in: ["SCHEDULED", "CONFIRMED"] } },
    });
    if (sameSlot >= 8) throw new Error("小班师生比超限（最多1:8）");
  }

  await prisma.lesson.update({
    where: { id: lessonId },
    data: {
      startAt,
      endAt: new Date(startAt.getTime() + durationMin * 60000),
      laneId,
      status: "SCHEDULED",
    },
  });
  revalidatePath("/schedule");
  revalidatePath("/lessons");
}

// 学员预约（小程序端调用，此处供教练代约）
export async function confirmLesson(lessonId: string) {
  await requireUser();
  await prisma.lesson.update({ where: { id: lessonId }, data: { status: "CONFIRMED" } });
  revalidatePath("/schedule");
}

// 签到打卡
export async function signIn(lessonId: string, studentId: string) {
  await requireUser();
  await prisma.attendance.upsert({
    where: { lessonId_studentId: { lessonId, studentId } },
    update: { status: "SIGNED_IN", signInAt: new Date() },
    create: { lessonId, studentId, status: "SIGNED_IN", signInAt: new Date() },
  });
  revalidatePath(`/lessons/${lessonId}`);
}

export async function signOut(lessonId: string, studentId: string) {
  await requireUser();
  await prisma.attendance.upsert({
    where: { lessonId_studentId: { lessonId, studentId } },
    update: { status: "SIGNED_OUT", signOutAt: new Date() },
    create: { lessonId, studentId, status: "SIGNED_OUT", signOutAt: new Date() },
  });
  revalidatePath(`/lessons/${lessonId}`);
}

export async function markAttendance(lessonId: string, studentId: string, status: string) {
  await requireUser();
  await prisma.attendance.upsert({
    where: { lessonId_studentId: { lessonId, studentId } },
    update: { status: status as any },
    create: { lessonId, studentId, status: status as any },
  });
  revalidatePath(`/lessons/${lessonId}`);
}

// 保存课后教案记录 + 评价
export async function saveLessonRecord(lessonId: string, form: FormData) {
  const user = await requireUser();
  const data = {
    warmupNote: (form.get("warmupNote") as string) || null,
    mainNote: (form.get("mainNote") as string) || null,
    gameNote: (form.get("gameNote") as string) || null,
    relaxNote: (form.get("relaxNote") as string) || null,
    summaryNote: (form.get("summaryNote") as string) || null,
    rating: form.get("rating") ? Number(form.get("rating")) : null,
    evaluation: (form.get("evaluation") as string) || null,
    homework: (form.get("homework") as string) || null,
  };
  await prisma.lessonRecord.upsert({
    where: { lessonId },
    update: data,
    create: { lessonId, ...data },
  });
  // 标记课时完成 + 增加已用课时
  await prisma.lesson.update({ where: { id: lessonId }, data: { status: "COMPLETED" } });
  const lesson = await prisma.lesson.findUnique({ where: { id: lessonId }, select: { enrollmentId: true } });
  if (lesson) {
    await prisma.enrollment.update({
      where: { id: lesson.enrollmentId },
      data: { usedLessons: { increment: 1 } },
    });
  }
  revalidatePath(`/lessons/${lessonId}`);
  revalidatePath("/lessons");
}

// 标记环节完成
export async function toggleSegmentDone(segmentId: string, done: boolean) {
  await requireUser();
  await prisma.lessonSegment.update({ where: { id: segmentId }, data: { done } });
  revalidatePath("/lessons");
}

// 请假审批
export async function handleLeave(leaveId: string, status: string, makeupLessonId?: string) {
  await requireUser();
  await prisma.leaveRequest.update({
    where: { id: leaveId },
    data: { status, handledAt: new Date(), makeupLessonId },
  });
  revalidatePath("/schedule");
}
