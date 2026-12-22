import Link from "next/link";

export function SiteHeader() {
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
        <Link
          href="/"
          className="hidden rounded-sm px-3 py-2 text-[#4e5e55] transition hover:bg-[#173f33]/5 hover:text-[#173f33] sm:inline-flex"
        >
          首页
        </Link>
        <Link
          href="/positions"
          className="hidden rounded-sm px-3 py-2 text-[#4e5e55] transition hover:bg-[#173f33]/5 hover:text-[#173f33] sm:inline-flex"
        >
          岗位库
        </Link>
        <Link
          href="/interview"
          className="hidden rounded-sm px-3 py-2 text-[#4e5e55] transition hover:bg-[#173f33]/5 hover:text-[#173f33] sm:inline-flex"
        >
          模拟面试
        </Link>
        <Link
          href="/feedback"
          className="hidden rounded-sm px-3 py-2 text-[#4e5e55] transition hover:bg-[#173f33]/5 hover:text-[#173f33] sm:inline-flex"
        >
          闭环反馈
        </Link>
        <Link
          href="/admin"
          className="hidden rounded-sm px-3 py-2 text-[#4e5e55] transition hover:bg-[#173f33]/5 hover:text-[#173f33] sm:inline-flex"
        >
          系统管理
        </Link>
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
      </nav>
    </header>
  );
}
