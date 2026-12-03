"use server";
import { prisma } from "@/lib/prisma";
import { requireUser } from "@/lib/auth";
import { revalidatePath } from "next/cache";

// 创建课程模板（乐高式课程包）
export async function createTemplate(form: FormData) {
  const user = await requireUser();
  const name = form.get("name") as string;
  const stroke = form.get("stroke") as string;
  const level = Number(form.get("level"));
  const totalLessons = Number(form.get("totalLessons"));
  const goal = form.get("goal") as string;
  const description = (form.get("description") as string) || null;

  const template = await prisma.courseTemplate.create({
    data: {
      name,
      stroke: stroke as any,
      level,
      totalLessons,
      goal,
      description,
      visibility: "PRIVATE",
      isStandard: false,
      authorId: user.id,
    },
  });
  revalidatePath("/templates");
  return template;
}

// 为模板的某节课添加环节（乐高块）
export async function addSegment(templateLessonId: string, form: FormData) {
  await requireUser();
  const count = await prisma.templateSegment.count({ where: { templateLessonId } });
  await prisma.templateSegment.create({
    data: {
      templateLessonId,
      type: (form.get("type") as string) as any,
      name: form.get("name") as string,
      content: (form.get("content") as string) || null,
      durationMin: form.get("durationMin") ? Number(form.get("durationMin")) : null,
      isCore: form.get("isCore") === "on",
      order: count,
    },
  });
  revalidatePath("/templates");
}

// 教练引用标准模板，生成自己的私有副本（可拖拽替换环节）
export async function forkTemplate(templateId: string) {
  const user = await requireUser();
  const src = await prisma.courseTemplate.findUnique({
    where: { id: templateId },
    include: { lessons: { include: { segments: true } } },
  });
  if (!src) throw new Error("模板不存在");
  const forked = await prisma.courseTemplate.create({
    data: {
      name: `${src.name}（副本）`,
      stroke: src.stroke,
      level: src.level,
      totalLessons: src.totalLessons,
      goal: src.goal,
      description: src.description,
      visibility: "PRIVATE",
      isStandard: false,
      authorId: user.id,
      lessons: {
        create: src.lessons.map((l) => ({
          order: l.order,
          title: l.title,
          objective: l.objective,
          segments: {
            create: l.segments.map((s) => ({
              type: s.type,
              name: s.name,
              content: s.content,
              durationMin: s.durationMin,
              isCore: s.isCore,
              order: s.order,
            })),
          },
        })),
      },
    },
  });
  revalidatePath("/templates");
  return forked;
}

// 替换环节（乐高式：把"游戏"换成"蹬边比赛"）。核心/安全节点不可删改。
export async function replaceSegment(segmentId: string, form: FormData) {
  await requireUser();
  const seg = await prisma.templateSegment.findUnique({ where: { id: segmentId } });
  if (seg?.isCore) throw new Error("核心/安全节点不可修改");
  await prisma.templateSegment.update({
    where: { id: segmentId },
    data: {
      type: (form.get("type") as string) as any,
      name: form.get("name") as string,
      content: (form.get("content") as string) || null,
      durationMin: form.get("durationMin") ? Number(form.get("durationMin")) : null,
    },
  });
  revalidatePath("/templates");
}

export async function deleteSegment(segmentId: string) {
  await requireUser();
  const seg = await prisma.templateSegment.findUnique({ where: { id: segmentId } });
  if (seg?.isCore) throw new Error("核心/安全节点不可删除");
  await prisma.templateSegment.delete({ where: { id: segmentId } });
  revalidatePath("/templates");
}

// 报名：把模板实例化到学员（生成 Enrollment + 占位 Lesson）
export async function enrollStudent(form: FormData) {
  const user = await requireUser();
  const studentId = form.get("studentId") as string;
  const templateId = form.get("templateId") as string;
  const totalLessons = Number(form.get("totalLessons"));
  const priceCents = Number(form.get("priceCents"));
  const classType = form.get("classType") as string;

  const template = await prisma.courseTemplate.findUnique({
    where: { id: templateId },
    include: { lessons: { include: { segments: true }, orderBy: { order: "asc" } } },
  });
  if (!template) throw new Error("模板不存在");

  const enrollment = await prisma.enrollment.create({
    data: {
      studentId,
      templateId,
      coachId: user.id,
      classType: classType as any,
      totalLessons,
      priceCents,
      validFrom: new Date(),
      status: "ACTIVE",
      lessons: {
        create: template.lessons.slice(0, totalLessons).map((tl) => ({
          order: tl.order,
          startAt: new Date(),
          endAt: new Date(),
          status: "SCHEDULED",
          segments: {
            create: tl.segments.map((s) => ({
              type: s.type,
              name: s.name,
              content: s.content,
              durationMin: s.durationMin,
              order: s.order,
            })),
          },
        })),
      },
    },
  });
  revalidatePath("/students");
  revalidatePath(`/students/${studentId}`);
  return enrollment;
}
