import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "模拟面试智能评估与闭环反馈系统",
  description: "大学生模拟面试智能评估与闭环反馈系统 — 阶段 0 脚手架",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
