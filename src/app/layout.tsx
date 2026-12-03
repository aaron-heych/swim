import type { Metadata } from "next";
import "./globals.css";
import { AppSidebar } from "@/components/app-sidebar";
import { getSession } from "@/lib/auth";

export const metadata: Metadata = {
  title: "泳教通 - 游泳教练 SaaS",
  description: "面向游泳教练的教学管理、安全合规、家校沟通与销售辅助平台",
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const session = await getSession().catch(() => null);
  return (
    <html lang="zh-CN">
      <body>
        <div className="flex min-h-screen">
          <AppSidebar
            coachName={session?.user.name ?? "未登录"}
            role={session?.user.role}
          />
          <main className="flex-1 overflow-x-hidden">
            <div className="mx-auto max-w-6xl p-6">{children}</div>
          </main>
        </div>
      </body>
    </html>
  );
}
