"use server";
import { prisma } from "@/lib/prisma";
import { requireUser } from "@/lib/auth";
import { revalidatePath } from "next/cache";

// 添加线索
export async function addLead(form: FormData) {
  const user = await requireUser();
  await prisma.lead.create({
    data: {
      ownerId: user.id,
      name: form.get("name") as string,
      phone: form.get("phone") as string,
      source: (form.get("source") as string) as any,
      note: (form.get("note") as string) || null,
    },
  });
  revalidatePath("/leads");
}

// 更新线索状态
export async function updateLeadStatus(id: string, status: string, lostReason?: string) {
  await requireUser();
  await prisma.lead.update({
    where: { id },
    data: { status: status as any, lostReason: status === "LOST" ? lostReason : null },
  });
  revalidatePath("/leads");
}

// 生成转介绍海报
export async function generatePoster(form: FormData) {
  const user = await requireUser();
  const poster = await prisma.poster.create({
    data: {
      coachId: user.id,
      studentId: (form.get("studentId") as string) || null,
      type: (form.get("type") as string) || "PROGRESS",
      title: form.get("title") as string,
      content: (form.get("content") as string) || null,
      qrcodeUrl: `${process.env.NEXT_PUBLIC_BASE_URL ?? ""}/r/${user.id}`,
    },
  });
  revalidatePath("/leads");
  return poster;
}

// 教具领用
export async function loanEquipment(form: FormData) {
  await requireUser();
  const equipmentId = form.get("equipmentId") as string;
  const quantity = Number(form.get("quantity"));
  const eq = await prisma.equipment.findUnique({ where: { id: equipmentId } });
  if (!eq || eq.available < quantity) throw new Error("库存不足");
  await prisma.$transaction([
    prisma.equipmentLoan.create({
      data: {
        equipmentId,
        quantity,
        lessonId: (form.get("lessonId") as string) || null,
        note: (form.get("note") as string) || null,
      },
    }),
    prisma.equipment.update({
      where: { id: equipmentId },
      data: { available: { decrement: quantity } },
    }),
  ]);
  revalidatePath("/equipment");
}

// 教具归还
export async function returnEquipment(loanId: string) {
  await requireUser();
  const loan = await prisma.equipmentLoan.findUnique({ where: { id: loanId } });
  if (!loan || loan.returnedAt) return;
  await prisma.$transaction([
    prisma.equipmentLoan.update({ where: { id: loanId }, data: { returnedAt: new Date() } }),
    prisma.equipment.update({
      where: { id: loan.equipmentId },
      data: { available: { increment: loan.quantity } },
    }),
  ]);
  revalidatePath("/equipment");
}
