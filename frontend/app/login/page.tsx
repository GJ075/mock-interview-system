"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import { api, ApiError } from "@/lib/api";
import { setStoredToken } from "@/lib/auth";

const inputClass =
  "mt-2 w-full rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-4 py-3 text-sm text-[#17231e] outline-none transition placeholder:text-[#9a9f98] focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15";

export default function LoginPage() {
  const router = useRouter();
  const [account, setAccount] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const result = await api.login(account.trim(), password);
      setStoredToken(result.access_token);
      router.replace("/me");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "登录失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[640px]" />
      <div className="pointer-events-none absolute -right-24 top-32 h-80 w-80 rounded-full bg-[#dce8de] blur-3xl" />
      <div className="pointer-events-none absolute -left-24 top-[430px] h-64 w-64 rounded-full bg-[#f0d9cc] blur-3xl" />

      <div className="relative">
        <SiteHeader />

        <main className="mx-auto grid max-w-6xl gap-12 px-6 py-10 lg:grid-cols-[1.05fr_0.95fr] lg:items-center lg:px-10 lg:py-16">
          <section>
            <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
              <span className="h-px w-9 bg-[#a24c2f]" />
              STAGE 1 · IDENTITY
            </div>
            <h1 className="mt-6 font-display text-5xl leading-[1.16] tracking-tight text-[#17231e] sm:text-6xl">
              欢迎回来，
              <br />
              <span className="text-[#2d6a55]">继续你的练习。</span>
            </h1>
            <p className="mt-6 max-w-lg text-[15px] leading-8 text-[#526158]">
              登录后可进入个人中心，查看并维护专业、班级、技能标签与求职意向。学生、教师、管理员三种角色使用同一入口，权限由服务端校验。
            </p>

            <div className="mt-8 max-w-lg rounded-xl border border-[#173f33]/10 bg-[#fbf9f4]/80 p-5">
              <p className="text-[11px] font-semibold tracking-[0.18em] text-[#7b877f]">
                演示账号（邮箱）
              </p>
              <div className="mt-3 grid gap-2 font-mono text-xs text-[#33473d] sm:grid-cols-3">
                <span>student@example.com</span>
                <span>teacher@example.com</span>
                <span>admin@example.com</span>
              </div>
              <p className="mt-3 text-xs leading-6 text-[#78847c]">
                对应密码与角色说明见仓库 README；也可用学号 2023010101 登录学生账号。
              </p>
            </div>
          </section>

          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-7 shadow-paper backdrop-blur sm:p-9">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                  SIGN IN
                </p>
                <h2 className="mt-2 font-display text-3xl text-[#17231e]">账号登录</h2>
              </div>
              <span className="rounded-full bg-[#dce8de] px-3 py-1 text-[11px] font-medium text-[#23604d]">
                JWT 会话
              </span>
            </div>

            <form className="mt-7 space-y-5" onSubmit={handleSubmit}>
              <label className="block text-sm font-medium text-[#33473d]">
                邮箱或学号
                <input
                  className={inputClass}
                  type="text"
                  id="account"
                  name="account"
                  autoComplete="username"
                  placeholder="student@example.com 或 2023010101"
                  value={account}
                  onChange={(event) => setAccount(event.target.value)}
                  required
                />
              </label>

              <label className="block text-sm font-medium text-[#33473d]">
                密码
                <input
                  className={inputClass}
                  type="password"
                  id="password"
                  name="password"
                  autoComplete="current-password"
                  placeholder="请输入密码"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
              </label>

              {error && (
                <p
                  role="alert"
                  className="rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]"
                >
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-sm bg-[#173f33] px-5 py-3.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? "正在登录…" : "登录并进入个人中心"}
              </button>
            </form>

            <p className="mt-6 text-center text-sm text-[#637068]">
              还没有账号？
              <Link href="/register" className="ml-1 font-medium text-[#23604d] hover:underline">
                注册学生账号
              </Link>
            </p>
          </section>
        </main>
      </div>
    </div>
  );
}
