"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import { api, ApiError } from "@/lib/api";

const inputClass =
  "mt-2 w-full rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-4 py-3 text-sm text-[#17231e] outline-none transition placeholder:text-[#9a9f98] focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15";

function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block text-sm font-medium text-[#33473d]">
      {label}
      {hint && <span className="ml-2 text-xs font-normal text-[#87938b]">{hint}</span>}
      {children}
    </label>
  );
}

export default function RegisterPage() {
  const [form, setForm] = useState({
    name: "",
    email: "",
    studentNo: "",
    major: "",
    grade: "",
    className: "",
    password: "",
    confirmPassword: "",
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  function update(field: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (form.password.length < 8) {
      setError("密码至少需要 8 位");
      return;
    }
    if (form.password !== form.confirmPassword) {
      setError("两次输入的密码不一致");
      return;
    }

    setLoading(true);
    try {
      await api.register({
        email: form.email.trim(),
        password: form.password,
        name: form.name.trim(),
        student_no: form.studentNo.trim() || null,
        major: form.major.trim() || null,
        grade: form.grade.trim() || null,
        class_name: form.className.trim() || null,
      });
      setSuccess(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "注册失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[640px]" />
      <div className="pointer-events-none absolute -right-24 top-24 h-80 w-80 rounded-full bg-[#dce8de] blur-3xl" />

      <div className="relative">
        <SiteHeader />

        <main className="mx-auto grid max-w-6xl gap-10 px-6 py-8 lg:grid-cols-[0.78fr_1.22fr] lg:items-start lg:px-10 lg:py-12">
          <section className="pt-2 lg:sticky lg:top-8">
            <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
              <span className="h-px w-9 bg-[#a24c2f]" />
              NEW ACCOUNT
            </div>
            <h1 className="mt-5 font-display text-5xl leading-[1.16] tracking-tight text-[#17231e]">
              创建你的
              <br />
              <span className="text-[#2d6a55]">练习档案。</span>
            </h1>
            <p className="mt-6 text-[15px] leading-8 text-[#526158]">
              公开注册仅创建学生账号。密码将以 bcrypt 加盐哈希保存，服务端不会存储明文密码；教师与管理员账号由系统初始化配置。
            </p>

            <ul className="mt-7 space-y-3 text-sm text-[#4e5e55]">
              {[
                "邮箱必填，学号可选但不可重复",
                "登录支持邮箱或学号",
                "登录后可在个人中心完善技能标签与求职意向",
              ].map((item) => (
                <li key={item} className="flex items-start gap-2.5">
                  <span className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-full bg-[#dce8de] text-[9px] font-bold text-[#23604d]">
                    ✓
                  </span>
                  {item}
                </li>
              ))}
            </ul>
          </section>

          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-7 shadow-paper backdrop-blur sm:p-9">
            {success ? (
              <div className="py-8 text-center">
                <div className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-[#dce8de] text-xl text-[#23604d]">
                  ✓
                </div>
                <h2 className="mt-5 font-display text-3xl text-[#17231e]">注册成功</h2>
                <p className="mx-auto mt-3 max-w-md text-sm leading-7 text-[#637068]">
                  学生账号已创建并写入数据库。现在可以使用邮箱或学号登录，进入个人中心完善资料。
                </p>
                <Link
                  href="/login"
                  className="mt-7 inline-flex items-center gap-2 rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
                >
                  前往登录
                  <span aria-hidden="true">→</span>
                </Link>
              </div>
            ) : (
              <>
                <div>
                  <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                    REGISTER
                  </p>
                  <h2 className="mt-2 font-display text-3xl text-[#17231e]">学生账号注册</h2>
                </div>

                <form className="mt-7 space-y-5" onSubmit={handleSubmit}>
                  <div className="grid gap-5 sm:grid-cols-2">
                    <Field label="姓名">
                      <input
                        className={inputClass}
                        id="name"
                        name="name"
                        autoComplete="name"
                        value={form.name}
                        onChange={(event) => update("name", event.target.value)}
                        placeholder="请输入姓名"
                        maxLength={64}
                        required
                      />
                    </Field>
                    <Field label="邮箱">
                      <input
                        className={inputClass}
                        type="email"
                        id="email"
                        name="email"
                        value={form.email}
                        onChange={(event) => update("email", event.target.value)}
                        placeholder="name@example.com"
                        autoComplete="email"
                        required
                      />
                    </Field>
                    <Field label="学号" hint="选填">
                      <input
                        className={inputClass}
                        id="student_no"
                        name="student_no"
                        value={form.studentNo}
                        onChange={(event) => update("studentNo", event.target.value)}
                        placeholder="例如 2023010102"
                        maxLength={32}
                      />
                    </Field>
                    <Field label="专业" hint="选填">
                      <input
                        className={inputClass}
                        id="major"
                        name="major"
                        value={form.major}
                        onChange={(event) => update("major", event.target.value)}
                        placeholder="例如 软件工程"
                        maxLength={100}
                      />
                    </Field>
                    <Field label="年级" hint="选填">
                      <input
                        className={inputClass}
                        id="grade"
                        name="grade"
                        value={form.grade}
                        onChange={(event) => update("grade", event.target.value)}
                        placeholder="例如 2023"
                        maxLength={20}
                      />
                    </Field>
                    <Field label="班级" hint="选填">
                      <input
                        className={inputClass}
                        id="class_name"
                        name="class_name"
                        value={form.className}
                        onChange={(event) => update("className", event.target.value)}
                        placeholder="例如 软件2301"
                        maxLength={64}
                      />
                    </Field>
                  </div>

                  <div className="grid gap-5 sm:grid-cols-2">
                    <Field label="密码" hint="至少 8 位">
                      <input
                        className={inputClass}
                        type="password"
                        id="password"
                        name="password"
                        value={form.password}
                        onChange={(event) => update("password", event.target.value)}
                        placeholder="请输入密码"
                        autoComplete="new-password"
                        minLength={8}
                        maxLength={72}
                        required
                      />
                    </Field>
                    <Field label="确认密码">
                      <input
                        className={inputClass}
                        type="password"
                        id="confirm_password"
                        name="confirm_password"
                        value={form.confirmPassword}
                        onChange={(event) => update("confirmPassword", event.target.value)}
                        placeholder="再次输入密码"
                        autoComplete="new-password"
                        minLength={8}
                        maxLength={72}
                        required
                      />
                    </Field>
                  </div>

                  {error && (
                    <p
                      role="alert"
                      className="rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]"
                    >
                      {error}
                    </p>
                  )}

                  <div className="flex flex-col gap-4 pt-1 sm:flex-row sm:items-center sm:justify-between">
                    <button
                      type="submit"
                      disabled={loading}
                      className="rounded-sm bg-[#173f33] px-6 py-3.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {loading ? "正在创建…" : "创建学生账号"}
                    </button>
                    <p className="text-sm text-[#637068]">
                      已有账号？
                      <Link href="/login" className="ml-1 font-medium text-[#23604d] hover:underline">
                        直接登录
                      </Link>
                    </p>
                  </div>
                </form>
              </>
            )}
          </section>
        </main>
      </div>
    </div>
  );
}
