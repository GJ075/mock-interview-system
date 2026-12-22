"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { api, ApiError, UserRole } from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const linkClass =
  "hidden rounded-sm px-3 py-2 text-[#4e5e55] transition hover:bg-[#173f33]/5 hover:text-[#173f33] sm:inline-flex";

/**
 * 导航按登录态/角色显示：
 * - 未登录：首页、岗位库、登录、注册
 * - 学生：+ 模拟面试、闭环反馈、个人中心、退出
 * - 教师：+ 教师汇总（个人中心内本班汇总）
 * - 管理员：+ 系统管理
 * 登录态确认前只渲染公共项，避免闪现无权限入口。
 */
export function SiteHeader() {
  const router = useRouter();
  const [checked, setChecked] = useState(false);
  const [role, setRole] = useState<UserRole | null>(null);

  useEffect(() => {
    let cancelled = false;
    const token = getStoredToken();
    if (!token) {
      setRole(null);
      setChecked(true);
      return;
    }
    api
      .me(token)
      .then((me) => {
        if (!cancelled) {
          setRole(me.role);
        }
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
        }
        setRole(null);
      })
      .finally(() => {
        if (!cancelled) {
          setChecked(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function handleLogout() {
    clearStoredToken();
    setRole(null);
    router.replace("/login");
  }

  const loggedIn = checked && role !== null;

  return (
    <header className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-6 py-6 lg:px-10">
      <Link href="/" className="flex items-center gap-3">
        <span className="grid h-11 w-11 place-items-center rounded-sm bg-[#173f33] font-display text-xl text-[#f5f1e8] shadow-paper">
          面
        </span>
        <span>
          <span className="block text-[11px] font-semibold tracking-[0.22em] text-[#173f33]">
            MOCK INTERVIEW LAB
          </span>
          <span className="mt-0.5 block text-xs text-[#5d6b63]">
            大学生模拟面试智能评估与闭环反馈系统
          </span>
        </span>
      </Link>

      <nav className="flex items-center gap-2 text-sm" aria-label="主导航">
        <Link href="/" className={linkClass}>
          首页
        </Link>
        <Link href="/positions" className={linkClass}>
          岗位库
        </Link>
        {loggedIn && (
          <>
            <Link href="/interview" className={linkClass}>
              模拟面试
            </Link>
            <Link href="/feedback" className={linkClass}>
              闭环反馈
            </Link>
            {role === "teacher" && (
              <Link href="/me#class-summary" className={linkClass}>
                教师汇总
              </Link>
            )}
            {role === "admin" && (
              <Link href="/admin" className={linkClass}>
                系统管理
              </Link>
            )}
            <Link
              href="/me"
              className="rounded-sm px-3 py-2 font-medium text-[#223c31] transition hover:bg-[#173f33]/5"
            >
              个人中心
            </Link>
            <button
              type="button"
              onClick={handleLogout}
              className="rounded-sm border border-[#173f33]/20 px-3 py-2 font-medium text-[#33473d] transition hover:bg-[#173f33]/5"
            >
              退出
            </button>
          </>
        )}
        {checked && !loggedIn && (
          <>
            <Link
              href="/login"
              className="rounded-sm px-3 py-2 font-medium text-[#223c31] transition hover:bg-[#173f33]/5"
            >
              登录
            </Link>
            <Link
              href="/register"
              className="rounded-sm bg-[#173f33] px-4 py-2 font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
            >
              注册
            </Link>
          </>
        )}
      </nav>
    </header>
  );
}
