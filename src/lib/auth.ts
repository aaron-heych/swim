import "next-auth";
import { cookies } from "next/headers";
import { prisma } from "./prisma";
import bcrypt from "bcryptjs";
import type { User } from "@prisma/client";

const SESSION_COOKIE = "sc_session";

// 极简 session：cookie 存 userId（生产请替换为 JWT / next-auth）
export async function getSession(): Promise<{ user: User } | null> {
  const c = cookies().get(SESSION_COOKIE)?.value;
  if (!c) return null;
  const user = await prisma.user.findUnique({ where: { id: c } });
  if (!user) return null;
  return { user };
}

export async function requireUser(): Promise<User> {
  const s = await getSession();
  if (!s) throw new Error("未登录");
  return s.user;
}

export async function login(phone: string, password: string): Promise<User | null> {
  const user = await prisma.user.findUnique({ where: { phone } });
  if (!user) return null;
  const ok = await bcrypt.compare(password, user.passwordHash);
  if (!ok) return null;
  cookies().set(SESSION_COOKIE, user.id, {
    httpOnly: true,
    sameSite: "lax",
    maxAge: 60 * 60 * 24 * 7,
    path: "/",
  });
  return user;
}

export async function logout() {
  cookies().delete(SESSION_COOKIE);
}

export async function hashPassword(p: string) {
  return bcrypt.hash(p, 10);
}
