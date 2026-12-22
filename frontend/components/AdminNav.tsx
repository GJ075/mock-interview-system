"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const ADMIN_LINKS = [
  { href: "/admin", label: "统计与审计" },
  { href: "/admin/positions", label: "岗位管理" },
  { href: "/admin/questions", label: "题库管理" },
  { href: "/admin/knowledge", label: "知识库管理" },
  { href: "/admin/resources", label: "资源管理" },
];

export function AdminNav() {
  const pathname = usePathname();
  return (
    <nav
      aria-label="管理后台导航"
      className="mb-6 flex flex-wrap gap-2 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-2 text-sm"
    >
      {ADMIN_LINKS.map((item) => {
        const active =
          item.href === "/admin"
            ? pathname === "/admin"
            : pathname === item.href || pathname.startsWith(`${item.href}/`);
        return (
          <Link
            key={item.href}
            href={item.href}
            className={`rounded-sm px-3.5 py-2 font-medium transition ${
              active
                ? "bg-[#173f33] text-[#f8f5ee]"
                : "text-[#4e5e55] hover:bg-[#173f33]/5 hover:text-[#173f33]"
            }`}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
