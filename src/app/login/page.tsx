"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { login } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErr("");
    setLoading(true);
    const fd = new FormData(e.currentTarget);
    const user = await login(fd.get("phone") as string, fd.get("password") as string);
    setLoading(false);
    if (!user) return setErr("手机号或密码错误");
    router.push("/");
    router.refresh();
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50">
      <div className="w-full max-w-sm rounded-lg border bg-white p-8 shadow-sm">
        <div className="mb-6 text-center">
          <h1 className="text-2xl font-bold text-slate-900">泳教通</h1>
          <p className="mt-1 text-sm text-slate-500">游泳教练 SaaS 管理平台</p>
        </div>
        <form onSubmit={onSubmit} className="space-y-4">
          <Field label="手机号">
            <Input name="phone" required placeholder="13800000001" defaultValue="13800000001" />
          </Field>
          <Field label="密码">
            <Input name="password" type="password" required placeholder="123456" defaultValue="123456" />
          </Field>
          {err && <p className="text-sm text-red-600">{err}</p>}
          <Button type="submit" className="w-full" disabled={loading}>
            {loading ? "登录中..." : "登录"}
          </Button>
        </form>
        <p className="mt-4 text-center text-xs text-slate-400">
          种子账号：王教练 13800000001 / 李教练 13800000002，密码 123456
        </p>
      </div>
    </div>
  );
}
