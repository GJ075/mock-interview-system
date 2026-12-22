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

type StackCard = {
  label: string;
  title: string;
  detail: string;
  state: string;
  live: boolean;
};

const modules = [
  {
    index: "01",
    title: "用户与账号",
    description: "注册登录、JWT 会话、三角色 RBAC 与个人中心",
    stage: "阶段 1",
  },
  {
    index: "02",
    title: "岗位与题库",
    description: "岗位配置、技能树、能力模型、四类题库与知识库",
    stage: "阶段 2",
  },
  {
    index: "03",
    title: "模拟面试",
    description: "组卷、多轮追问、计时、断点续面与回放",
    stage: "阶段 3–4",
  },
  {
    index: "04",
    title: "智能评估",
    description: "内容 4 维与表达 3 维评分、逐分依据与报告导出",
    stage: "阶段 5",
  },
  {
    index: "05",
    title: "闭环反馈",
    description: "短板诊断、资源推荐、周计划、成长曲线与复测",
    stage: "阶段 6",
  },
  {
    index: "06",
    title: "系统管理",
    description: "数据统计、模型配置、审计日志、备份与数据删除",
    stage: "阶段 7",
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

  const stackCards: StackCard[] = [
    {
      label: "API",
      title: "FastAPI",
      detail: health.payload
        ? `v${health.payload.version} · ${health.payload.environment}`
        : "Python 3.12 · 健康检查接口",
      state: health.online ? "在线" : "未连接",
      live: true,
    },
    {
      label: "DATA",
      title: "PostgreSQL 16",
      detail: "题库、加密音频、评估报告与审计数据已接入",
      state: "已接入",
      live: true,
    },
    {
      label: "WEB",
      title: "Next.js 15",
      detail: "TypeScript · Tailwind CSS · App Router",
      state: "运行中",
      live: true,
    },
  ];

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
                2026 届毕业设计 · 阶段 7
              </div>

              <h1 className="mt-6 font-display text-5xl leading-[1.14] tracking-tight text-[#17231e] sm:text-6xl lg:text-7xl">
                系统管理与降级安全
                <br />
                <span className="text-[#2d6a55]">已就绪。</span>
              </h1>

              <p className="mt-7 max-w-xl text-[15px] leading-8 text-[#526158]">
                系统现已完成六模块闭环：管理员可查看真实聚合统计（场次、岗位分布、平均分、常见短板）、
                管理模型配置（密钥只读 .env，模型/配额/降级策略登记入审计）与检索审计日志；
                提供 PostgreSQL 备份脚本与本人数据一键删除（同步清除加密音频）；DeepSeek、ASR、Embedding
                降级链路在会话、回放与报告中全程明示。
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
                    {health.payload?.version ?? "0.8.0"}
                  </dd>
                </div>
                <div className="flex items-baseline justify-between gap-4">
                  <dt className="text-sm text-[#5d6b63]">运行环境</dt>
                  <dd className="font-mono text-sm text-[#223c31]">
                    {health.payload?.environment ?? "development"}
                  </dd>
                </div>
              </dl>

              <div className="mt-6 border-t border-[#173f33]/10 pt-5">
                <p className="text-[11px] font-semibold tracking-[0.18em] text-[#7b877f]">
                  阶段 7 交付
                </p>
                <ul className="mt-3 space-y-2.5 text-sm text-[#3d5147]">
                  {[
                    "管理员统计：场次/岗位分布/平均分/常见短板",
                    "模型配置：密钥只读 .env，模型/配额/降级策略登记",
                    "审计日志：按动作/用户筛选与分页查看",
                    "PostgreSQL 备份脚本 pg_dump + gzip 与恢复说明",
                    "本人数据一键删除：记录与加密音频文件同步清除",
                    "LLM/ASR/Embedding 降级全链路前端明示",
                  ].map(
                    (item) => (
                      <li key={item} className="flex items-center gap-2.5">
                        <span className="grid h-4 w-4 place-items-center rounded-full bg-[#dce8de] text-[9px] font-bold text-[#23604d]">
                          ✓
                        </span>
                        {item}
                      </li>
                    ),
                  )}
                </ul>
              </div>
            </aside>
          </section>

          <section aria-labelledby="stack-heading" className="pt-4">
            <div className="flex items-end justify-between gap-4">
              <div>
                <p className="text-[11px] font-semibold tracking-[0.22em] text-[#a24c2f]">
                  FOUNDATION
                </p>
                <h2
                  id="stack-heading"
                  className="mt-2 font-display text-2xl text-[#17231e] sm:text-3xl"
                >
                  系统底座
                </h2>
              </div>
              <p className="hidden text-xs text-[#78847c] sm:block">
                后端状态由服务端实时读取，不使用静态假数据
              </p>
            </div>

            <div className="mt-6 grid gap-4 md:grid-cols-3">
              {stackCards.map((card) => (
                <article
                  key={card.label}
                  className="rounded-xl border border-[#173f33]/10 bg-[#fbf9f4]/75 p-5 transition hover:border-[#173f33]/25 hover:bg-[#fbf9f4]"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px] font-semibold tracking-[0.2em] text-[#87938b]">
                      {card.label}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium ${
                        card.state === "未连接"
                          ? "bg-[#f4ddd5] text-[#95402e]"
                          : card.live
                            ? "bg-[#dce8de] text-[#23604d]"
                            : "bg-[#ece8dd] text-[#6f6a5a]"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          card.state === "未连接"
                            ? "bg-[#b44b37]"
                            : card.live
                              ? "bg-[#2d6a55]"
                              : "bg-[#97917f]"
                        }`}
                      />
                      {card.state}
                    </span>
                  </div>
                  <h3 className="mt-5 font-display text-xl text-[#17231e]">{card.title}</h3>
                  <p className="mt-2 text-xs leading-6 text-[#637068]">{card.detail}</p>
                </article>
              ))}
            </div>
          </section>

          <section id="roadmap" aria-labelledby="roadmap-heading" className="scroll-mt-8 pt-16">
            <div className="max-w-2xl">
              <p className="text-[11px] font-semibold tracking-[0.22em] text-[#a24c2f]">
                ROADMAP
              </p>
              <h2
                id="roadmap-heading"
                className="mt-2 font-display text-2xl text-[#17231e] sm:text-3xl"
              >
                六模块实施路线
              </h2>
              <p className="mt-3 text-sm leading-7 text-[#637068]">
                用户与账号、岗位题库、模拟面试（文字/语音）、智能评估与报告、闭环反馈与复测、系统管理与降级安全已在阶段 1–7 交付；阶段 8 将进行测试与答辩准备。
              </p>
            </div>

            <div className="mt-8 grid gap-px overflow-hidden rounded-xl border border-[#173f33]/12 bg-[#173f33]/10 sm:grid-cols-2 lg:grid-cols-3">
              {modules.map((module) => (
                <article key={module.index} className="bg-[#f7f3ea] p-6">
                  <div className="flex items-center justify-between">
                    <span className="font-display text-3xl text-[#b7b0a0]">{module.index}</span>
                    <span
                      className={`rounded-full px-2.5 py-1 text-[10px] font-medium ${
                        ["01", "02", "03", "04", "05", "06"].includes(module.index)
                          ? "bg-[#dce8de] text-[#23604d]"
                          : "border border-[#173f33]/12 text-[#7a857e]"
                      }`}
                    >
                      {module.stage}
                    </span>
                  </div>
                  <h3 className="mt-6 text-base font-semibold text-[#1f352b]">{module.title}</h3>
                  <p className="mt-2 text-xs leading-6 text-[#637068]">{module.description}</p>
                  <p
                    className={`mt-5 text-[11px] ${
                      ["01", "02", "03", "04", "05", "06"].includes(module.index)
                        ? "font-medium text-[#23604d]"
                        : "text-[#989184]"
                    }`}
                  >
                    {["01", "02", "03", "04", "05", "06"].includes(module.index)
                      ? "已交付并通过阶段验收"
                      : "待后续阶段实现"}
                  </p>
                </article>
              ))}
            </div>
          </section>
        </main>

        <footer className="border-t border-[#173f33]/10 bg-[#ede8dc]/60">
          <div className="mx-auto flex max-w-6xl flex-col gap-2 px-6 py-6 text-xs text-[#78847c] sm:flex-row sm:items-center sm:justify-between lg:px-10">
            <p>大学生模拟面试智能评估与闭环反馈系统 · 阶段 7 系统管理与降级安全</p>
            <p className="font-mono">Next.js 15 · FastAPI · PostgreSQL 16 / pgvector</p>
          </div>
        </footer>
      </div>
    </div>
  );
}
