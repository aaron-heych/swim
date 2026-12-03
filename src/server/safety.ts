"use server";
import { prisma } from "@/lib/prisma";
import { requireUser } from "@/lib/auth";
import { revalidatePath } from "next/cache";

// 课前安全检查清单
export async function saveSafetyChecklist(lessonId: string, form: FormData) {
  const user = await requireUser();
  const allChecked = ["waterQuality", "waterTemp", "rescueEquip", "healthCheck", "floatGear"]
    .every((k) => form.get(k) === "on");
  await prisma.safetyChecklist.upsert({
    where: { lessonId },
    update: {
      waterQuality: form.get("waterQuality") === "on",
      waterTemp: form.get("waterTemp") === "on",
      rescueEquip: form.get("rescueEquip") === "on",
      healthCheck: form.get("healthCheck") === "on",
      floatGear: form.get("floatGear") === "on",
      checkedAt: allChecked ? new Date() : null,
      note: (form.get("note") as string) || null,
    },
    create: {
      lessonId, coachId: user.id,
      waterQuality: form.get("waterQuality") === "on",
      waterTemp: form.get("waterTemp") === "on",
      rescueEquip: form.get("rescueEquip") === "on",
      healthCheck: form.get("healthCheck") === "on",
      floatGear: form.get("floatGear") === "on",
      checkedAt: allChecked ? new Date() : null,
      note: (form.get("note") as string) || null,
    },
  });
  revalidatePath("/safety");
}

// 应急上报
export async function reportEmergency(form: FormData) {
  const user = await requireUser();
  await prisma.emergency.create({
    data: {
      reporterId: user.id,
      lessonId: (form.get("lessonId") as string) || null,
      type: (form.get("type") as string) || "OTHER",
      description: form.get("description") as string,
    },
  });
  revalidatePath("/safety");
}

export async function resolveEmergency(id: string, resolution: string) {
  await requireUser();
  await prisma.emergency.update({
    where: { id },
    data: { resolution, handledAt: new Date() },
  });
  revalidatePath("/safety");
}

// 证照管理
export async function addCertification(form: FormData) {
  const user = await requireUser();
  await prisma.certification.create({
    data: {
      userId: user.id,
      type: form.get("type") as string,
      number: form.get("number") as string,
      issuedAt: new Date(form.get("issuedAt") as string),
      expireAt: new Date(form.get("expireAt") as string),
      imageUrl: (form.get("imageUrl") as string) || null,
    },
  });
  revalidatePath("/safety");
}

// 救生员在岗打卡
export async function lifeguardCheckIn() {
  const user = await requireUser();
  await prisma.lifeguardDutyRecord.create({
    data: { userId: user.id, onDutyAt: new Date() },
  });
  revalidatePath("/safety");
}

export async function lifeguardCheckOut(recordId: string) {
  await requireUser();
  await prisma.lifeguardDutyRecord.update({
    where: { id: recordId },
    data: { offDutyAt: new Date() },
  });
  revalidatePath("/safety");
}
