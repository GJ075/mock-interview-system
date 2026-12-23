import Link from "next/link";

import { SiteHeader } from "@/components/SiteHeader";

type HealthPayload = {
  status: string;
  service: string;
  version: string;
  environment: string;
};

type HealthResult = {
  online: boolean;
  httpStatus: number | null;
  payload: HealthPayload | null;
};

const modules = [
  {
    index: "01",
    title: "用户与账号",
    description: "注册登录、三角色权限与个人中心，面试记录与成长数据按账号隔离保存。",
    href: "/me",
    entry: "进入个人中心",
  },
  {
    index: "02",
    title: "岗位与题库",
    description: "Java 后端与 Web 前端两岗位的能力模型、技能树、四类题库与知识库。",
    href: "/positions",
    entry: "查看岗位与知识库",
  },
  {
    index: "03",
    title: "模拟面试",
    description: "按岗位组卷，支持文字与语音作答、AI 多轮追问、计时提醒、断点续面与回放。",
    href: "/interview",
    entry: "开始模拟面试",
  },
  {
    index: "04",
    title: "智能评估",
    description: "内容四维与表达三维评分，每项分数附引用原句的评分依据，报告可导出。",
    href: "/interview",
    entry: "查看评估报告",
  },
  {
    index: "05",
    title: "闭环反馈",
    description: "跨场次短板诊断、学习资源推荐、练习计划、成长曲线与复测对比。",
    href: "/feedback",
    entry: "查看闭环反馈",
  },
  {
    index: "06",
    title: "系统管理",
    description: "岗位题库维护、数据统计、模型配置、审计日志与数据删除。",
    href: "/admin",
    entry: "进入系统管理",
  },
];

async function getHealth(): Promise<HealthResult> {
  const baseUrl = process.env.API_INTERNAL_URL ?? "http://localhost:8100";

  try {
    const response = await fetch(`${baseUrl}/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(2500),
    });

    if (!response.ok) {
      return { online: false, httpStatus: response.status, payload: null };
    }

    const payload = (await response.json()) as HealthPayload;
    return { online: true, httpStatus: response.status, payload };
  } catch {
    return { online: false, httpStatus: null, payload: null };
  }
}

export default async function HomePage() {
  const health = await getHealth();
  const apiDocsUrl = `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8100"}/docs`;

  return (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[720px]" />
      <div className="pointer-events-none absolute -right-32 top-24 h-96 w-96 rounded-full bg-[#dce8de] blur-3xl" />
      <div className="pointer-events-none absolute -left-24 top-[420px] h-72 w-72 rounded-full bg-[#f0d9cc] blur-3xl" />

      <div className="relative">
        <SiteHeader />

        <main className="mx-auto max-w-6xl px-6 pb-16 lg:px-10">
          <section className="grid items-end gap-12 py-12 lg:grid-cols-[1.3fr_0.7fr] lg:py-20">
            <div>
              <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
                <span className="h-px w-9 bg-[#a24c2f]" />
                MOCK INTERVIEW LAB
              </div>

              <h1 className="mt-6 font-display text-5xl leading-[1.14] tracking-tight text-[#17231e] sm:text-6xl lg:text-7xl">
                模拟面试、智能评估
                <br />
                <span className="text-[#2d6a55]">与闭环反馈。</span>
              </h1>

              <p className="mt-7 max-w-xl text-[15px] leading-8 text-[#526158]">
                面向 Java 后端与 Web 前端两个岗位的模拟面试系统：按岗位能力模型组卷，AI
                面试官多轮追问，支持文字与语音作答；面试后从内容与表达两个方面给出带依据的评分报告，
                并根据历次表现诊断短板、推荐学习资源、生成练习计划，复测时对比成长变化。
              </p>

              <div className="mt-9 flex flex-wrap items-center gap-3">
                <Link
                  className="inline-flex items-center gap-2 rounded-sm bg-[#173f33] px-5 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
                  href="/interview"
                >
                  开始模拟面试
                  <span aria-hidden="true">→</span>
                </Link>
                <Link
                  className="inline-flex items-center gap-2 rounded-sm border border-[#173f33]/20 bg-[#fbf9f4]/70 px-5 py-3 text-sm font-medium text-[#223c31] transition hover:border-[#173f33]/40 hover:bg-[#fbf9f4]"
                  href="/positions"
                >
                  岗位与知识库
                </Link>
                <Link
                  className="inline-flex items-center gap-2 rounded-sm border border-[#173f33]/20 bg-[#fbf9f4]/70 px-5 py-3 text-sm font-medium text-[#223c31] transition hover:border-[#173f33]/40 hover:bg-[#fbf9f4]"
                  href="/feedback"
                >
                  闭环反馈
                </Link>
                <a
                  className="inline-flex items-center gap-2 px-2 py-3 text-sm font-medium text-[#526158] transition hover:text-[#173f33]"
                  href={apiDocsUrl}
                  target="_blank"
                  rel="noreferrer"
                >
                  API 文档
                  <span aria-hidden="true">↗</span>
                </a>
              </div>
            </div>

            <aside className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-6 shadow-paper backdrop-blur">
              <div className="flex items-center justify-between border-b border-[#173f33]/10 pb-4">
                <p className="text-xs font-semibold tracking-[0.18em] text-[#3d5147]">
                  实时状态
                </p>
                <span className="flex items-center gap-2 text-[11px] font-medium text-[#5d6b63]">
                  <span
                    className={`h-2 w-2 rounded-full ${
                      health.online ? "animate-pulse bg-[#2d6a55]" : "bg-[#b44b37]"
                    }`}
                  />
                  {health.online ? "LIVE" : "OFFLINE"}
                </span>
              </div>

              <dl className="mt-5 space-y-4">
                <div className="flex items-baseline justify-between gap-4">
                  <dt className="text-sm text-[#5d6b63]">后端健康检查</dt>
                  <dd className="text-right">
                    <span
                      className={`text-sm font-semibold ${
                        health.online ? "text-[#23604d]" : "text-[#a23f2b]"
                      }`}
                    >
                      {health.online ? "/health 正常" : "/health 未连接"}
                    </span>
                    <span className="ml-2 font-mono text-xs text-[#7b877f]">
                      {health.httpStatus ? `HTTP ${health.httpStatus}` : "—"}
                    </span>
                  </dd>
                </div>
                <div className="flex items-baseline justify-between gap-4">
                  <dt className="text-sm text-[#5d6b63]">API 版本</dt>
                  <dd className="font-mono text-sm text-[#223c31]">
                    {health.payload?.version ?? "0.9.0"}
                  </dd>
                </div>
                <div className="flex items-baseline justify-between gap-4">
                  <dt className="text-sm text-[#5d6b63]">运行环境</dt>
                  <dd className="font-mono text-sm text-[#223c31]">
                    {health.payload?.environment ?? "development"}
                  </dd>
                </div>
              </dl>
            </aside>
          </section>

          <section aria-labelledby="modules-heading" className="pt-4">
            <div className="max-w-2xl">
              <p className="text-[11px] font-semibold tracking-[0.22em] text-[#a24c2f]">
                MODULES
              </p>
              <h2
                id="modules-heading"
                className="mt-2 font-display text-2xl text-[#17231e] sm:text-3xl"
              >
                系统功能
              </h2>
              <p className="mt-3 text-sm leading-7 text-[#637068]">
                从岗位与题库出发，完成一场模拟面试，得到智能评估报告，再进入闭环反馈针对性练习与复测。
              </p>
            </div>

            <div className="mt-8 grid gap-px overflow-hidden rounded-xl border border-[#173f33]/12 bg-[#173f33]/10 sm:grid-cols-2 lg:grid-cols-3">
              {modules.map((module) => (
                <article key={module.index} className="bg-[#f7f3ea] p-6">
                  <span className="font-display text-3xl text-[#b7b0a0]">{module.index}</span>
                  <h3 className="mt-6 text-base font-semibold text-[#1f352b]">{module.title}</h3>
                  <p className="mt-2 text-xs leading-6 text-[#637068]">{module.description}</p>
                  <Link
                    className="mt-5 inline-flex items-center gap-1.5 text-[12px] font-medium text-[#23604d] transition hover:text-[#173f33]"
                    href={module.href}
                  >
                    {module.entry}
                    <span aria-hidden="true">→</span>
                  </Link>
                </article>
              ))}
            </div>
          </section>
        </main>

        <footer className="border-t border-[#173f33]/10 bg-[#ede8dc]/60">
          <div className="mx-auto flex max-w-6xl flex-col gap-2 px-6 py-6 text-xs text-[#78847c] sm:flex-row sm:items-center sm:justify-between lg:px-10">
            <p>大学生模拟面试智能评估与闭环反馈系统</p>
            <p className="font-mono">Next.js 15 · FastAPI · PostgreSQL 16 / pgvector</p>
          </div>
        </footer>
      </div>
    </div>
  );
}
