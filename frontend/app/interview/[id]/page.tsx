"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import { api, ApiError, DecisionInfo, SessionDetail } from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const CATEGORY_LABEL: Record<string, string> = {
  tech: "技术知识",
  project: "项目深挖",
  scenario: "场景题",
  behavior: "行为题",
};

const DIFFICULTY_LABEL: Record<string, string> = {
  easy: "简单",
  medium: "适中",
  hard: "困难",
};

function formatClock(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const minutes = Math.floor(safe / 60);
  const seconds = safe % 60;
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

export default function InterviewSessionPage() {
  const params = useParams<{ id: string }>();
  const sessionId = Number(params.id);
  const [token, setToken] = useState<string | null>(null);
  const [checkedAuth, setCheckedAuth] = useState(false);
  const [session, setSession] = useState<SessionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [answer, setAnswer] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [lastDecision, setLastDecision] = useState<DecisionInfo | null>(null);
  const [sessionRemaining, setSessionRemaining] = useState(0);
  const [questionRemaining, setQuestionRemaining] = useState(0);

  function syncTimers(detail: SessionDetail) {
    setSessionRemaining(detail.status === "in_progress" ? detail.remaining_seconds : 0);
    setQuestionRemaining(detail.current_turn?.question_remaining_seconds ?? 0);
  }

  useEffect(() => {
    const storedToken = getStoredToken();
    if (!storedToken || !Number.isInteger(sessionId) || sessionId < 1) {
      setCheckedAuth(true);
      setLoading(false);
      return;
    }
    setToken(storedToken);
    let cancelled = false;

    api
      .session(storedToken, sessionId)
      .then((detail) => {
        if (cancelled) {
          return;
        }
        setSession(detail);
        syncTimers(detail);
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
        } else {
          setError(err instanceof ApiError ? err.message : "加载面试失败");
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
  }, [sessionId]);

  useEffect(() => {
    if (!session || session.status !== "in_progress") {
      return;
    }
    const timer = window.setInterval(() => {
      setSessionRemaining((value) => Math.max(0, value - 1));
      setQuestionRemaining((value) => Math.max(0, value - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [session?.id, session?.status, session?.current_turn?.id]);

  async function refreshSession(authToken: string) {
    try {
      const detail = await api.session(authToken, sessionId);
      setSession(detail);
      syncTimers(detail);
      return detail;
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      }
      throw err;
    }
  }

  async function handleRefresh() {
    if (!token || submitting) {
      return;
    }
    setError(null);
    try {
      await refreshSession(token);
      setNotice("已同步最新面试状态");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "刷新状态失败");
    }
  }

  async function handleNextOnly() {
    if (!token || submitting) {
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const result = await api.nextStep(token, sessionId);
      setSession(result.session);
      syncTimers(result.session);
      setLastDecision(result.decision);
      setNotice(
        result.decision.action === "followup"
          ? "面试官进行了追问"
          : result.decision.action === "next"
            ? "已进入下一题"
            : "面试已完成",
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setError(err instanceof ApiError ? err.message : "继续面试失败");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !session || !answer.trim() || submitting) {
      return;
    }
    setSubmitting(true);
    setError(null);
    setNotice(null);
    setLastDecision(null);
    let answerSaved = false;
    try {
      await api.submitAnswer(token, session.id, answer.trim());
      answerSaved = true;
      const result = await api.nextStep(token, session.id);
      setSession(result.session);
      syncTimers(result.session);
      setLastDecision(result.decision);
      setAnswer("");
      setNotice(
        result.decision.action === "followup"
          ? "面试官对你的回答进行了追问"
          : result.decision.action === "next"
            ? "已进入下一题"
            : "面试已全部完成",
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
        return;
      }
      if (answerSaved) {
        setNotice("回答已保存，正在恢复下一步状态");
        try {
          await refreshSession(token);
        } catch {
          setError("回答已保存，但获取下一步失败，请点击“刷新状态”重试");
        }
      } else if (err instanceof ApiError && err.status === 409) {
        setError("当前题目状态已变化，已为你刷新到最新状态");
        try {
          await refreshSession(token);
        } catch {
          setError("当前题目状态已变化，请刷新页面重试");
        }
      } else {
        setError(err instanceof ApiError ? err.message : "提交回答失败，请稍后重试");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleFinish() {
    if (!token || !session || submitting) {
      return;
    }
    if (!window.confirm("确定要结束本场面试吗？结束后可在回放中查看全部问答。")) {
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const detail = await api.finishSession(token, session.id);
      setSession(detail);
      syncTimers(detail);
      setNotice("面试已结束");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setError(err instanceof ApiError ? err.message : "结束面试失败");
      }
    } finally {
      setSubmitting(false);
    }
  }

  const shell = (content: React.ReactNode) => (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[560px]" />
      <div className="pointer-events-none absolute -right-24 top-24 h-80 w-80 rounded-full bg-[#dce8de] blur-3xl" />
      <div className="relative">
        <SiteHeader />
        <main className="mx-auto max-w-6xl px-6 pb-16 lg:px-10">{content}</main>
      </div>
    </div>
  );

  if (!checkedAuth || loading) {
    return shell(
      <div className="mt-10 rounded-2xl border border-[#173f33]/10 bg-[#fbf9f4]/80 p-10 text-center text-sm text-[#637068]">
        正在加载面试…
      </div>,
    );
  }

  if (!token) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper sm:p-12">
        <h1 className="font-display text-3xl text-[#17231e]">登录后继续面试</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          请使用创建本场面试的学生账号登录，刷新页面后会自动恢复到当前题目。
        </p>
        <Link
          href="/login"
          className="mt-6 inline-flex rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
        >
          前往登录
        </Link>
      </section>,
    );
  }

  if (!session) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">无法打开本场面试</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          {error ?? "面试不存在或你没有访问权限。"}
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            href="/interview"
            className="rounded-sm bg-[#173f33] px-5 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
          >
            返回模拟面试
          </Link>
          <button
            type="button"
            onClick={handleRefresh}
            className="rounded-sm border border-[#173f33]/20 px-5 py-3 text-sm font-medium text-[#33473d]"
          >
            重试
          </button>
        </div>
      </section>,
    );
  }

  const degradedEvents = session.degraded_events ?? [];

  if (session.status !== "in_progress" && session.status !== "created") {
    return shell(
      <>
        <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-8 shadow-paper sm:p-10">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                INTERVIEW COMPLETED
              </p>
              <h1 className="mt-3 font-display text-4xl text-[#17231e]">本场面试已完成。</h1>
              <p className="mt-3 text-sm leading-7 text-[#637068]">
                {session.position_name} · {DIFFICULTY_LABEL[session.difficulty] ?? session.difficulty}{" "}
                难度 · {session.interviewer_style}风格
              </p>
            </div>
            <span className="rounded-full bg-[#dce8de] px-3 py-1 text-[11px] font-medium text-[#23604d]">
              已完成
            </span>
          </div>

          <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {[
              ["完成主题", `${session.completed_main_questions} / ${session.total_questions}`],
              ["追问次数", `${session.followup_count}`],
              ["整场用时", formatClock(session.elapsed_seconds)],
              ["时长时间", formatClock(session.duration_limit)],
              ["作答模式", session.mode === "text" ? "文字" : "语音"],
            ].map(([label, value]) => (
              <div key={label} className="rounded-xl bg-[#f3eee3] px-4 py-4">
                <p className="text-xs text-[#87938b]">{label}</p>
                <p className="mt-2 font-display text-2xl text-[#223c31]">{value}</p>
              </div>
            ))}
          </div>

          <p className="mt-6 rounded-xl border border-[#173f33]/10 bg-[#f7f3ea] px-4 py-3 text-sm leading-7 text-[#637068]">
            逐题评分、评分依据与综合报告将在阶段 5 生成；当前可先查看完整问答回放，复盘每道题与追问的回答。
          </p>

          <div className="mt-7 flex flex-wrap gap-3">
            <Link
              href={`/interview/${session.id}/replay`}
              className="rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
            >
              查看本场回放
            </Link>
            <Link
              href="/interview"
              className="rounded-sm border border-[#173f33]/20 px-6 py-3 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
            >
              再开始一场
            </Link>
            <Link
              href="/me"
              className="px-3 py-3 text-sm font-medium text-[#526158] transition hover:text-[#173f33]"
            >
              返回个人中心
            </Link>
          </div>
        </section>
      </>,
    );
  }

  const currentTurn = session.current_turn;
  const questionOver = Boolean(currentTurn) && questionRemaining <= 0;
  const sessionOver = sessionRemaining <= 0 || session.session_timed_out;
  const progressPercent = Math.min(
    100,
    Math.round((session.completed_main_questions / Math.max(1, session.total_questions)) * 100),
  );

  return shell(
    <div className="py-8 lg:py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
            <span className="h-px w-9 bg-[#a24c2f]" />
            SIMULATED INTERVIEW · IN PROGRESS
          </div>
          <h1 className="mt-3 font-display text-3xl text-[#17231e] sm:text-4xl">
            {session.position_name} 模拟面试
          </h1>
          <p className="mt-2 text-sm text-[#637068]">
            {DIFFICULTY_LABEL[session.difficulty] ?? session.difficulty} 难度 ·{" "}
            {session.interviewer_style}风格 · 文字作答 · 面试编号 #{session.id}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleRefresh}
            disabled={submitting}
            className="rounded-sm border border-[#173f33]/18 bg-[#fbf9f4]/80 px-4 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/35 disabled:opacity-60"
          >
            刷新状态
          </button>
          <button
            type="button"
            onClick={handleFinish}
            disabled={submitting}
            className="rounded-sm border border-[#b44b37]/30 bg-[#fbf9f4]/80 px-4 py-2.5 text-sm font-medium text-[#8f3523] transition hover:bg-[#f7e4de] disabled:opacity-60"
          >
            结束面试
          </button>
        </div>
      </div>

      {degradedEvents.length > 0 && (
        <div
          role="status"
          className="mt-5 rounded-xl border border-[#a24c2f]/25 bg-[#f8ece5] px-5 py-4 text-sm leading-7 text-[#7d4b3d]"
        >
          <p className="font-semibold text-[#5d2a1c]">当前处于降级模式</p>
          <p className="mt-1">
            {degradedEvents.map((event) => event.message).join(" ")}
          </p>
        </div>
      )}

      {lastDecision && (
        <div
          role="status"
          className="mt-5 rounded-xl border border-[#173f33]/12 bg-[#e9efe9] px-5 py-3 text-sm text-[#2f5547]"
        >
          {lastDecision.action === "followup"
            ? "面试官根据你的回答继续追问，请结合具体细节补充说明。"
            : lastDecision.action === "next"
              ? "本题已结束，进入下一题。"
              : "所有题目已完成，面试结束。"}
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_310px]">
        <div className="min-w-0 space-y-6">
          {session.opening_text && (
            <section className="rounded-2xl border border-[#173f33]/10 bg-[#f4f0e6]/85 p-5">
              <p className="text-[11px] font-semibold tracking-[0.18em] text-[#87938b]">
                面试官开场
              </p>
              <p className="mt-2 text-sm leading-7 text-[#4e5e55]">{session.opening_text}</p>
            </section>
          )}

          {currentTurn ? (
            <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-[#173f33] px-3 py-1 text-[11px] font-medium text-[#f8f5ee]">
                    第 {currentTurn.question_index + 1} / {session.total_questions} 题
                  </span>
                  {currentTurn.is_followup && (
                    <span className="rounded-full bg-[#f4ddd5] px-3 py-1 text-[11px] font-semibold text-[#95402e]">
                      追问 {currentTurn.followup_number} / 2
                    </span>
                  )}
                  <span className="rounded-full border border-[#173f33]/12 px-3 py-1 text-[11px] text-[#526158]">
                    {CATEGORY_LABEL[currentTurn.category] ?? currentTurn.category}
                  </span>
                </div>
                <span className="font-mono text-xs text-[#87938b]">
                  难度 {currentTurn.difficulty} / 5
                </span>
              </div>

              <div className="mt-6 border-l-2 border-[#2d6a55]/50 pl-5">
                <p className="whitespace-pre-line font-display text-2xl leading-[1.6] text-[#17231e]">
                  {currentTurn.question_text}
                </p>
              </div>

              <form className="mt-7" onSubmit={handleSubmit}>
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="answer_text"
                    className="text-sm font-medium text-[#33473d]"
                  >
                    你的回答
                  </label>
                  <span className="font-mono text-[11px] text-[#87938b]">
                    {answer.length} / 5000
                  </span>
                </div>
                <textarea
                  id="answer_text"
                  name="answer_text"
                  rows={9}
                  maxLength={5000}
                  value={answer}
                  onChange={(event) => setAnswer(event.target.value)}
                  placeholder="建议先给结论，再说明原因和例子；如果涉及项目，请说明你的个人贡献与结果。"
                  className="mt-2 w-full resize-y rounded-xl border border-[#173f33]/18 bg-[#fdfbf7] px-4 py-4 text-sm leading-7 text-[#17231e] outline-none transition placeholder:text-[#9a9f98] focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15"
                />

                {(questionOver || sessionOver) && (
                  <div
                    role="alert"
                    className="mt-3 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm leading-6 text-[#8f3523]"
                  >
                    {sessionOver
                      ? "整场面试时间已到：你仍可提交当前回答，提交后系统将结束本场面试并记录超时标记。"
                      : "本题作答时间已超过建议时长：可以继续提交，系统会记录本题超时标记。"}
                  </div>
                )}

                {notice && (
                  <p
                    role="status"
                    className="mt-3 rounded-sm border border-[#2d6a55]/20 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]"
                  >
                    {notice}
                  </p>
                )}
                {error && (
                  <p
                    role="alert"
                    className="mt-3 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]"
                  >
                    {error}
                  </p>
                )}

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs leading-6 text-[#87938b]">
                    提交后系统会判断追问、换题或结束；刷新页面会恢复到当前待答题。
                  </p>
                  <button
                    type="submit"
                    disabled={submitting || !answer.trim()}
                    className="rounded-sm bg-[#173f33] px-7 py-3.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {submitting ? "正在提交并生成下一步…" : "提交回答"}
                  </button>
                </div>
              </form>
            </section>
          ) : (
            <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-8 text-center shadow-paper">
              <p className="font-display text-2xl text-[#17231e]">回答已保存</p>
              <p className="mt-2 text-sm leading-7 text-[#637068]">
                当前没有待回答的题目。如果下一步尚未生成，可以点击下方按钮继续。
              </p>
              {error && (
                <p role="alert" className="mt-4 text-sm text-[#8f3523]">
                  {error}
                </p>
              )}
              <button
                type="button"
                onClick={handleNextOnly}
                disabled={submitting}
                className="mt-5 rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:opacity-60"
              >
                {submitting ? "正在生成下一步…" : "继续生成下一步"}
              </button>
            </section>
          )}
        </div>

        <aside className="space-y-4 lg:sticky lg:top-6 lg:self-start">
          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-5">
            <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
              TIMER
            </p>
            <div className="mt-4">
              <div className="flex items-baseline justify-between">
                <span className="text-xs text-[#78847c]">整场剩余</span>
                <span
                  className={`font-mono text-3xl ${
                    sessionRemaining <= 60 ? "text-[#a23f2b]" : "text-[#223c31]"
                  }`}
                >
                  {formatClock(sessionRemaining)}
                </span>
              </div>
              <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[#e7e1d5]">
                <div
                  className="h-full rounded-full bg-[#2d6a55]"
                  style={{
                    width: `${Math.min(
                      100,
                      Math.round(
                        (sessionRemaining / Math.max(1, session.duration_limit)) * 100,
                      ),
                    )}%`,
                  }}
                />
              </div>
            </div>

            <div className="mt-5 border-t border-[#173f33]/10 pt-4">
              <div className="flex items-baseline justify-between">
                <span className="text-xs text-[#78847c]">本题剩余</span>
                <span
                  className={`font-mono text-2xl ${
                    questionOver || questionRemaining <= 30
                      ? "text-[#a23f2b]"
                      : "text-[#23604d]"
                  }`}
                >
                  {currentTurn ? formatClock(questionRemaining) : "--:--"}
                </span>
              </div>
              <p className="mt-2 text-[11px] leading-5 text-[#87938b]">
                单题建议时长{" "}
                {currentTurn ? formatClock(currentTurn.per_question_limit_sec) : "--:--"}，
                超时会记录标记但不会自动丢弃回答。
              </p>
            </div>
          </section>

          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-5">
            <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
              PROGRESS
            </p>
            <div className="mt-4 flex items-end justify-between">
              <div>
                <p className="text-xs text-[#78847c]">已完成主题</p>
                <p className="mt-1 font-display text-3xl text-[#223c31]">
                  {session.completed_main_questions}
                  <span className="text-lg text-[#87938b]"> / {session.total_questions}</span>
                </p>
              </div>
              <span className="font-mono text-xs text-[#526158]">{progressPercent}%</span>
            </div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-[#e7e1d5]">
              <div
                className="h-full rounded-full bg-[#2d6a55] transition-all"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
            <dl className="mt-5 space-y-2 border-t border-[#173f33]/10 pt-4 text-xs">
              <div className="flex justify-between">
                <dt className="text-[#78847c]">本场追问</dt>
                <dd className="font-mono text-[#33473d]">{session.followup_count} 次</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#78847c]">已用时间</dt>
                <dd className="font-mono text-[#33473d]">{formatClock(session.elapsed_seconds)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#78847c]">追问上限</dt>
                <dd className="text-[#33473d]">单题最多 2 次</dd>
              </div>
            </dl>
          </section>

          <p className="px-1 text-[11px] leading-5 text-[#87938b]">
            提示：中途刷新或关闭页面后重新进入本场面试，会从当前待回答的题目和计时状态恢复。
          </p>
        </aside>
      </div>
    </div>,
  );
}
