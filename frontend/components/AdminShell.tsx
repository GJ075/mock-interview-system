"use client";

import Link from "next/link";
import { ReactNode, useEffect, useState } from "react";

import { AdminNav } from "@/components/AdminNav";
import { SiteHeader } from "@/components/SiteHeader";
import { api, ApiError, User } from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

type AdminShellProps = {
  title: string;
  eyebrow?: string;
  description?: string;
  children: (context: { token: string; me: User }) => ReactNode;
};

export function AdminShell({ title, eyebrow = "CONTENT MANAGEMENT", description, children }: AdminShellProps) {
  const [token, setToken] = useState<string | null>(null);
  const [me, setMe] = useState<User | null>(null);
  const [checked, setChecked] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const storedToken = getStoredToken();
    if (!storedToken) {
      setChecked(true);
      return;
    }
    setToken(storedToken);
    let cancelled = false;
    api
      .me(storedToken)
      .then((profile) => {
        if (cancelled) return;
        setMe(profile);
        if (profile.role !== "admin") {
          setError("仅管理员账号可访问内容管理。");
        }
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
        } else {
          setError(err instanceof ApiError ? err.message : "加载管理员信息失败");
        }
      })
      .finally(() => {
        if (!cancelled) setChecked(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const shell = (content: ReactNode) => (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[520px]" />
      <div className="pointer-events-none absolute -right-24 top-24 h-80 w-80 rounded-full bg-[#dce8de] blur-3xl" />
      <div className="relative">
        <SiteHeader />
        <main className="mx-auto max-w-6xl px-6 pb-16 lg:px-10">{content}</main>
      </div>
    </div>
  );

  if (!checked) {
    return shell(
      <div className="mt-10 rounded-2xl border border-[#173f33]/10 bg-[#fbf9f4]/80 p-10 text-center text-sm text-[#637068]">
        正在校验管理员权限…
      </div>,
    );
  }

  if (!token) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">登录后访问内容管理</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">内容管理页面仅管理员账号可访问。</p>
        <Link href="/login" className="mt-6 inline-flex rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee]">
          前往登录
        </Link>
      </section>,
    );
  }

  if (!me || me.role !== "admin") {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">无权访问内容管理</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">{error ?? "仅管理员账号可访问内容管理。"}</p>
        <Link href="/me" className="mt-6 inline-flex rounded-sm bg-[#173f33] px-5 py-3 text-sm font-medium text-[#f8f5ee]">
          返回个人中心
        </Link>
      </section>,
    );
  }

  return shell(
    <div className="py-8 lg:py-10">
      <AdminNav />
      <header className="mb-6 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8">
        <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
          <span className="h-px w-9 bg-[#a24c2f]" />
          {eyebrow}
        </div>
        <h1 className="mt-3 font-display text-3xl text-[#17231e] sm:text-4xl">{title}</h1>
        {description && <p className="mt-3 max-w-3xl text-sm leading-7 text-[#637068]">{description}</p>}
        <p className="mt-2 text-xs text-[#87938b]">管理员：{me.name}（{me.email}）</p>
      </header>
      {children({ token, me })}
    </div>,
  );
}
