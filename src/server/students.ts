"use server";
import { z } from "zod";
import { prisma } from "@/lib/prisma";
import { requireUser } from "@/lib/auth";
import { revalidatePath } from "next/cache";

const StudentInput = z.object({
  name: z.string().min(1),
  gender: z.enum(["MALE", "FEMALE", "OTHER"]).optional(),
  birthDate: z.string().optional(),
  phone: z.string().optional(),
  guardianName: z.string().optional(),
  guardianPhone: z.string().optional(),
  guardianRelation: z.string().optional(),
  height: z.number().optional(),
  weight: z.number().optional(),
  note: z.string().optional(),
});

export async function createStudent(form: FormData) {
  const user = await requireUser();
  const raw = {
    name: form.get("name") as string,
    gender: (form.get("gender") as string) || undefined,
    birthDate: (form.get("birthDate") as string) || undefined,
    phone: (form.get("phone") as string) || undefined,
    guardianName: (form.get("guardianName") as string) || undefined,
    guardianPhone: (form.get("guardianPhone") as string) || undefined,
    guardianRelation: (form.get("guardianRelation") as string) || undefined,
    height: form.get("height") ? Number(form.get("height")) : undefined,
    weight: form.get("weight") ? Number(form.get("weight")) : undefined,
    note: (form.get("note") as string) || undefined,
  };
  const data = StudentInput.parse(raw);
  const student = await prisma.student.create({
    data: {
      ...data,
      birthDate: data.birthDate ? new Date(data.birthDate) : null,
      gender: data.gender as any,
    },
  });
  // 同步创建一条线索（来源待补充）
  await prisma.lead.create({
    data: {
      ownerId: user.id,
      name: student.name,
      phone: student.guardianPhone ?? student.phone ?? "",
      source: "OTHER",
      status: "WON",
      studentId: student.id,
    },
  });
  revalidatePath("/students");
  return student;
}

export async function updateStudent(id: string, form: FormData) {
  await requireUser();
  const data: any = {};
  for (const key of ["name", "phone", "guardianName", "guardianPhone", "guardianRelation", "note"]) {
    const v = form.get(key);
    if (v !== null && v !== "") data[key] = v;
  }
  if (form.get("birthDate")) data.birthDate = new Date(form.get("birthDate") as string);
  if (form.get("height")) data.height = Number(form.get("height"));
  if (form.get("weight")) data.weight = Number(form.get("weight"));
  if (form.get("gender")) data.gender = form.get("gender");
  await prisma.student.update({ where: { id }, data });
  revalidatePath(`/students/${id}`);
  revalidatePath("/students");
}

export async function addCommunication(studentId: string, direction: string, content: string) {
  const user = await requireUser();
  await prisma.communication.create({
    data: { studentId, coachId: user.id, direction, content },
  });
  revalidatePath(`/students/${studentId}`);
}

export async function addGrowthRecord(studentId: string, form: FormData) {
  await requireUser();
  await prisma.growthRecord.create({
    data: {
      studentId,
      type: (form.get("type") as string) || "METRIC",
      metricKey: (form.get("metricKey") as string) || null,
      metricValue: form.get("metricValue") ? Number(form.get("metricValue")) : null,
      mediaUrl: (form.get("mediaUrl") as string) || null,
      note: (form.get("note") as string) || null,
    },
  });
  revalidatePath(`/students/${studentId}`);
}
