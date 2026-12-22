"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import {
  api,
  ApiError,
  Difficulty,
  InterviewerStyle,
  Position,
  SessionRecord,
} from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const DIFFICULTIES: { value: Difficulty; label: string; hint: string }[] = [
  { value: "easy", label: "简单", hint: "基础概念与常见用法" },
  { value: "medium", label: "适中", hint: "原理理解与项目结合" },
  { value: "hard", label: "困难", hint: "深挖机制、场景与权衡" },
];

const STYLES: { value: InterviewerStyle; hint: string }[] = [
  { value: "温和", hint: "引导式、鼓励表达" },
  { value: "专业", hint: "标准结构化追问" },
  { value: "严格", hint: "直接指出缺口并深挖" },
];

type TemplateShape = {
  default_question_count?: number;
  default_duration_minutes?: number;
};

function formatDate(value: string | null): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString("zh-CN", {
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      });
}

function statusMeta(status: string): { label: string; className: string } {
  if (status === "in_progress" || status === "created") {
    return { label: "进行中", className: "bg-[#dce8de] text-[#23604d]" };
  }
  if (status === "completed") {
    return { label: "已完成", className: "bg-[#e4e6f2] text-[#3e4a78]" };
  }
  if (status === "evaluated") {
    return { label: "已评估", className: "bg-[#dce8de] text-[#23604d]" };
  }
  return { label: status, className: "bg-[#f4ddd5] text-[#95402e]" };
}

export default function InterviewSetupPage() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [checkedAuth, setCheckedAuth] = useState(false);
  const [positions, setPositions] = useState<Position[]>([]);
  const [sessions, setSessions] = useState<SessionRecord[]>([]);
  const [positionId, setPositionId] = useState<number | null>(null);
  const [difficulty, setDifficulty] = useState<Difficulty>("medium");
  const [questionCount, setQuestionCount] = useState(6);
  const [durationMinutes, setDurationMinutes] = useState(25);
  const [style, setStyle] = useState<InterviewerStyle>("专业");
  const [mode, setMode] = useState<"text" | "voice">("text");
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const storedToken = getStoredToken();
    if (!storedToken) {
      setCheckedAuth(true);
      setLoading(false);
      return;
    }

    setToken(storedToken);
    Promise.all([api.positions(storedToken), api.mySessions(storedToken)])
      .then(([positionList, sessionList]) => {
        if (cancelled) {
          return;
        }
        setPositions(positionList);
        setSessions(sessionList.items);
        if (positionList.length > 0) {
          const first = positionList[0];
          const template = (first.interview_template ?? {}) as TemplateShape;
          setPositionId(first.id);
          setQuestionCount(template.default_question_count ?? 6);
          setDurationMinutes(template.default_duration_minutes ?? 25);
        }
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
        } else {
          setError(err instanceof ApiError ? err.message : "加载面试配置失败");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setCheckedAuth(true);
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  function selectPosition(position: Position) {
    setPositionId(position.id);
    const template = (position.interview_template ?? {}) as TemplateShape;
    setQuestionCount(template.default_question_count ?? 6);
    setDurationMinutes(template.default_duration_minutes ?? 25);
  }

  async function handleStart(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !positionId || starting) {
      return;
    }
    setError(null);
    const safeCount = Math.max(1, Math.min(12, Math.round(questionCount)));
    const safeMinutes = Math.max(1, Math.min(120, Number(durationMinutes) || 25));
    setStarting(true);
    try {
      const created = await api.createSession(token, {
        position_id: positionId,
        difficulty,
        question_count: safeCount,
        duration_limit: Math.max(30, Math.round(safeMinutes * 60)),
        interviewer_style: style,
        mode,
      });
      router.push(`/interview/${created.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
        return;
      }
      setError(err instanceof ApiError ? err.message : "创建面试失败，请稍后重试");
    } finally {
      setStarting(false);
    }
  }

  const selectedPosition = positions.find((item) => item.id === positionId) ?? null;

  return (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[560px]" />
      <div className="pointer-events-none absolute -right-24 top-24 h-80 w-80 rounded-full bg-[#dce8de] blur-3xl" />

      <div className="relative">
        <SiteHeader />

        <main className="mx-auto max-w-6xl px-6 pb-16 lg:px-10">
          <section className="py-8 lg:py-12">
            <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
              <span className="h-px w-9 bg-[#a24c2f]" />
              STAGE 4 · VOICE &amp; TEXT INTERVIEW
            </div>
            <h1 className="mt-4 font-display text-4xl leading-tight text-[#17231e] sm:text-5xl">
              开始一场可追踪的练习。
            </h1>
            <p className="mt-4 max-w-2xl text-sm leading-7 text-[#637068]">
              选择岗位与难度后，系统按技能树权重和四类题配比组卷。作答过程中支持单题计时、超时提醒、多轮追问，刷新页面后会从当前题恢复。
            </p>
          </section>

          {!checkedAuth || loading ? (
            <div className="rounded-2xl border border-[#173f33]/10 bg-[#fbf9f4]/80 p-10 text-center text-sm text-[#637068]">
              正在加载面试配置…
            </div>
          ) : !token ? (
            <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper sm:p-12">
              <h2 className="font-display text-3xl text-[#17231e]">登录后开始模拟面试</h2>
              <p className="mx-auto mt-3 max-w-md text-sm leading-7 text-[#637068]">
                模拟面试记录与个人账号绑定，请先使用演示学生账号登录。
              </p>
              <Link
                href="/login"
                className="mt-6 inline-flex rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
              >
                前往登录
              </Link>
            </section>
          ) : positions.length === 0 ? (
            <section className="rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center text-sm text-[#8f3523]">
              {error ?? "岗位库暂无数据，请先执行目录种子脚本。"}
            </section>
          ) : (
            <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
              <form
                onSubmit={handleStart}
                className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8"
              >
                <div>
                  <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                    INTERVIEW CONFIG
                  </p>
                  <h2 className="mt-2 font-display text-2xl text-[#17231e]">面试配置</h2>
                </div>

                <div className="mt-6 space-y-6">
                  <div>
                    <p className="text-sm font-medium text-[#33473d]">目标岗位</p>
                    <div className="mt-3 grid gap-3 sm:grid-cols-2">
                      {positions.map((position) => {
                        const active = position.id === positionId;
                        return (
                          <button
                            key={position.id}
                            type="button"
                            onClick={() => selectPosition(position)}
                            className={`rounded-xl border p-4 text-left transition ${
                              active
                                ? "border-[#173f33]/40 bg-[#173f33] text-[#f8f5ee]"
                                : "border-[#173f33]/12 bg-[#f7f3ea] text-[#223c31] hover:border-[#173f33]/30"
                            }`}
                          >
                            <span
                              className={`font-mono text-[10px] tracking-[0.14em] ${
                                active ? "text-[#bcd6c8]" : "text-[#87938b]"
                              }`}
                            >
                              {position.code}
                            </span>
                            <span className="mt-1.5 block font-display text-xl">
                              {position.name}
                            </span>
                            <span
                              className={`mt-2 block text-xs leading-5 ${
                                active ? "text-[#d4e3da]" : "text-[#78847c]"
                              }`}
                            >
                              {position.tech_stack.slice(0, 4).join(" · ")}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <p className="text-sm font-medium text-[#33473d]">难度档位</p>
                    <div className="mt-3 grid gap-3 sm:grid-cols-3">
                      {DIFFICULTIES.map((item) => {
                        const active = difficulty === item.value;
                        return (
                          <button
                            key={item.value}
                            type="button"
                            onClick={() => setDifficulty(item.value)}
                            className={`rounded-xl border px-4 py-3 text-left transition ${
                              active
                                ? "border-[#2d6a55] bg-[#e4efe7]"
                                : "border-[#173f33]/12 bg-[#f7f3ea] hover:border-[#173f33]/25"
                            }`}
                          >
                            <span className="block text-sm font-semibold text-[#223c31]">
                              {item.label}
                            </span>
                            <span className="mt-1 block text-[11px] leading-5 text-[#78847c]">
                              {item.hint}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div className="grid gap-5 sm:grid-cols-2">
                    <label className="block text-sm font-medium text-[#33473d]">
                      题目数量
                      <span className="ml-2 text-xs font-normal text-[#87938b]">1–12 题</span>
                      <input
                        className="mt-2 w-full rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-4 py-3 text-sm outline-none focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15"
                        id="question_count"
                        name="question_count"
                        type="number"
                        min={1}
                        max={12}
                        value={questionCount}
                        onChange={(event) => setQuestionCount(Number(event.target.value))}
                        required
                      />
                    </label>
                    <label className="block text-sm font-medium text-[#33473d]">
                      整场时长
                      <span className="ml-2 text-xs font-normal text-[#87938b]">分钟</span>
                      <input
                        className="mt-2 w-full rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-4 py-3 text-sm outline-none focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15"
                        id="duration_minutes"
                        name="duration_minutes"
                        type="number"
                        min={1}
                        max={120}
                        value={durationMinutes}
                        onChange={(event) => setDurationMinutes(Number(event.target.value))}
                        required
                      />
                    </label>
                  </div>

                  <div>
                    <p className="text-sm font-medium text-[#33473d]">面试官风格</p>
                    <div className="mt-3 grid gap-3 sm:grid-cols-3">
                      {STYLES.map((item) => {
                        const active = style === item.value;
                        return (
                          <button
                            key={item.value}
                            type="button"
                            onClick={() => setStyle(item.value)}
                            className={`rounded-xl border px-4 py-3 text-left transition ${
                              active
                                ? "border-[#173f33]/35 bg-[#edf2ec]"
                                : "border-[#173f33]/12 bg-[#f7f3ea] hover:border-[#173f33]/25"
                            }`}
                          >
                            <span className="block text-sm font-semibold text-[#223c31]">
                              {item.value}
                            </span>
                            <span className="mt-1 block text-[11px] leading-5 text-[#78847c]">
                              {item.hint}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <p className="text-sm font-medium text-[#33473d]">作答模式</p>
                    <div className="mt-3 grid gap-3 sm:grid-cols-2">
                      <button
                        type="button"
                        onClick={() => setMode("text")}
                        className={`rounded-xl border p-4 text-left transition ${
                          mode === "text"
                            ? "border-[#2d6a55] bg-[#e4efe7]"
                            : "border-[#173f33]/12 bg-[#f7f3ea] hover:border-[#173f33]/25"
                        }`}
                      >
                        <span className="block text-sm font-semibold text-[#223c31]">
                          文字作答
                        </span>
                        <span className="mt-1 block text-xs leading-6 text-[#78847c]">
                          直接输入回答，不使用录音与语音特征分析。
                        </span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setMode("voice")}
                        className={`rounded-xl border p-4 text-left transition ${
                          mode === "voice"
                            ? "border-[#2d6a55] bg-[#e4efe7]"
                            : "border-[#173f33]/12 bg-[#f7f3ea] hover:border-[#173f33]/25"
                        }`}
                      >
                        <span className="block text-sm font-semibold text-[#223c31]">
                          语音作答
                          <span className="ml-2 rounded-full bg-[#e4e6f2] px-2 py-0.5 text-[10px] font-medium text-[#3e4a78]">
                            阶段 4
                          </span>
                        </span>
                        <span className="mt-1 block text-xs leading-6 text-[#78847c]">
                          录音授权后上传，自动转写与修正，并计算语速、停顿、静默率、填充词等特征；ASR 异常时自动切换文字。
                        </span>
                      </button>
                    </div>
                  </div>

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
                    disabled={starting || !selectedPosition}
                    className="w-full rounded-sm bg-[#173f33] px-6 py-3.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto"
                  >
                    {starting ? "正在组卷…" : "开始模拟面试"}
                  </button>
                </div>
              </form>

              <aside className="space-y-6">
                <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-6">
                  <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                    RECENT SESSIONS
                  </p>
                  <h2 className="mt-2 font-display text-2xl text-[#17231e]">最近面试</h2>
                  {sessions.length === 0 ? (
                    <p className="mt-4 text-sm leading-7 text-[#78847c]">
                      还没有面试记录。完成配置并开始后，进行中的面试会出现在这里，刷新或重新进入都可以继续作答。
                    </p>
                  ) : (
                    <div className="mt-4 space-y-3">
                      {sessions.slice(0, 6).map((session) => {
                        const meta = statusMeta(session.status);
                        const resumable =
                          session.status === "in_progress" || session.status === "created";
                        return (
                          <article
                            key={session.id}
                            className="rounded-xl border border-[#173f33]/10 bg-[#f7f3ea] p-4"
                          >
                            <div className="flex items-start justify-between gap-3">
                              <div className="min-w-0">
                                <p className="truncate text-sm font-semibold text-[#223c31]">
                                  {session.position_name}
                                </p>
                                <p className="mt-1 text-[11px] text-[#78847c]">
                                  #{session.id} · {session.question_count} 题 ·{" "}
                                  {formatDate(session.started_at)}
                                </p>
                              </div>
                              <span
                                className={`shrink-0 rounded-full px-2.5 py-1 text-[10px] font-medium ${meta.className}`}
                              >
                                {meta.label}
                              </span>
                            </div>
                            <Link
                              href={
                                resumable
                                  ? `/interview/${session.id}`
                                  : session.status === "evaluated"
                                    ? `/interview/${session.id}/report`
                                    : `/interview/${session.id}/replay`
                              }
                              className="mt-3 inline-flex text-xs font-medium text-[#23604d] hover:underline"
                            >
                              {resumable
                                ? "继续作答 / 断点恢复 →"
                                : session.status === "evaluated"
                                  ? "查看评估报告 →"
                                  : "查看回放 / 生成评估 →"}
                            </Link>
                          </article>
                        );
                      })}
                    </div>
                  )}
                </section>

                <section className="rounded-xl border border-[#173f33]/10 bg-[#fbf9f4]/75 p-5 text-xs leading-6 text-[#637068]">
                  <p className="font-semibold text-[#33473d]">流程说明</p>
                  <ul className="mt-2 space-y-2">
                    <li>· 组卷按技能树权重抽题，四类题按岗位配比分配。</li>
                    <li>· 每题最多 2 次追问；刷新页面会恢复到当前待答题。</li>
                    <li>· 超时会记录标记，提交后会继续进入下一题或结束。</li>
                    <li>· 语音作答需先授权录音；音频加密存储，仅本人可回放。</li>
                    <li>· 面试完成后可生成评估报告：逐题逐维评分、证据引用原句、雷达图、同岗位均值与 Markdown/PDF 导出。</li>
                    <li>· 文字作答的表达 3 维标注「无语音数据」，不编造分数；完成评估后可在「闭环反馈」查看短板诊断、练习计划、成长曲线与复测对比。</li>
                  </ul>
                </section>
              </aside>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
