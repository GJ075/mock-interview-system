"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import { TurnAudioControls } from "@/components/TurnAudioControls";
import { api, ApiError, ReplayResponse } from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const CATEGORY_LABEL: Record<string, string> = {
  tech: "技术知识",
  project: "项目深挖",
  scenario: "场景题",
  behavior: "行为题",
};

const ACTION_LABEL: Record<string, string> = {
  followup: "继续追问",
  next: "进入下一题",
  finish: "结束本场面试",
};

function formatClock(totalSeconds: number | null): string {
  if (totalSeconds === null || totalSeconds === undefined) {
    return "—";
  }
  const safe = Math.max(0, Math.floor(totalSeconds));
  return `${String(Math.floor(safe / 60)).padStart(2, "0")}:${String(safe % 60).padStart(2, "0")}`;
}

function formatDate(value: string | null): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString("zh-CN", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      });
}

function formatNumber(value: number | null | undefined, digits = 1): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—";
}

function formatPercent(value: number | null | undefined): string {
  return typeof value === "number" && Number.isFinite(value)
    ? `${(value * 100).toFixed(1)}%`
    : "—";
}

export default function InterviewReplayPage() {
  const params = useParams<{ id: string }>();
  const sessionId = Number(params.id);
  const [token, setToken] = useState<string | null>(null);
  const [checkedAuth, setCheckedAuth] = useState(false);
  const [replay, setReplay] = useState<ReplayResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function handleAudioDeleted(turnId: number) {
    setNotice("本题录音已删除");
    if (!token) return;
    try {
      setReplay(await api.sessionReplay(token, sessionId));
    } catch {
      // 刷新失败时本地置 has_audio=false，保证状态与删除结果一致
      setReplay((previous) =>
        previous
          ? {
              ...previous,
              turns: previous.turns.map((turn) =>
                turn.id === turnId ? { ...turn, has_audio: false } : turn,
              ),
            }
          : previous,
      );
    }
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
      .sessionReplay(storedToken, sessionId)
      .then((data) => {
        if (!cancelled) {
          setReplay(data);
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
          setError(err instanceof ApiError ? err.message : "加载回放失败");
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

  const shell = (content: React.ReactNode) => (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[520px]" />
      <div className="pointer-events-none absolute -right-24 top-24 h-80 w-80 rounded-full bg-[#dce8de] blur-3xl" />
      <div className="relative">
        <SiteHeader />
        <main className="mx-auto max-w-5xl px-6 pb-16 lg:px-10">{content}</main>
      </div>
    </div>
  );

  if (!checkedAuth || loading) {
    return shell(
      <div className="mt-10 rounded-2xl border border-[#173f33]/10 bg-[#fbf9f4]/80 p-10 text-center text-sm text-[#637068]">
        正在加载面试回放…
      </div>,
    );
  }

  if (!token) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">登录后查看回放</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          回放只对创建本场面试的学生账号开放，教师与其他账号无法查看个人音频或作答记录。
        </p>
        <Link
          href="/login"
          className="mt-6 inline-flex rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee]"
        >
          前往登录
        </Link>
      </section>,
    );
  }

  if (!replay) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">无法查看回放</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          {error ?? "回放不存在或你没有访问权限。"}
        </p>
        <Link
          href="/interview"
          className="mt-6 inline-flex rounded-sm bg-[#173f33] px-5 py-3 text-sm font-medium text-[#f8f5ee]"
        >
          返回模拟面试
        </Link>
      </section>,
    );
  }

  const completed = replay.status === "completed" || replay.status === "evaluated";

  return shell(
    <div className="py-8 lg:py-10">
      <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
              <span className="h-px w-9 bg-[#a24c2f]" />
              INTERVIEW REPLAY
            </div>
            <h1 className="mt-3 font-display text-3xl text-[#17231e] sm:text-4xl">
              {replay.position_name} · 面试回放
            </h1>
            <p className="mt-3 text-sm leading-7 text-[#637068]">
              编号 #{replay.session_id} ·{" "}
              {replay.difficulty === "easy"
                ? "简单"
                : replay.difficulty === "hard"
                  ? "困难"
                  : "适中"}{" "}
              难度 · {replay.interviewer_style}风格 ·{" "}
              {formatDate(replay.started_at)}
            </p>
          </div>
          <span
            className={`rounded-full px-3 py-1 text-[11px] font-medium ${
              completed ? "bg-[#dce8de] text-[#23604d]" : "bg-[#e4e6f2] text-[#3e4a78]"
            }`}
          >
            {completed ? "已完成" : "进行中"}
          </span>
        </div>

        {replay.opening_text && (
          <div className="mt-5 rounded-xl border border-[#173f33]/10 bg-[#f4f0e6]/85 px-5 py-4">
            <p className="text-[11px] font-semibold tracking-[0.18em] text-[#87938b]">
              面试官开场
            </p>
            <p className="mt-2 text-sm leading-7 text-[#4e5e55]">{replay.opening_text}</p>
          </div>
        )}

        {replay.degraded_events.length > 0 && (
          <div className="mt-4 rounded-xl border border-[#a24c2f]/25 bg-[#f8ece5] px-5 py-3 text-xs leading-6 text-[#7d4b3d]">
            本场包含降级记录：
            {replay.degraded_events.map((event) => event.message).join(" ")}
          </div>
        )}

        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {[
            ["主题数量", `${replay.question_count} 题`],
            ["问答轮次", `${replay.total_turns} 轮`],
            ["追问次数", `${replay.followup_count} 次`],
            ["整场用时", formatClock(replay.elapsed_seconds)],
            ["作答模式", replay.mode === "text" ? "文字" : "语音"],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl bg-[#f3eee3] px-4 py-3.5">
              <p className="text-xs text-[#87938b]">{label}</p>
              <p className="mt-1.5 font-display text-xl text-[#223c31]">{value}</p>
            </div>
          ))}
        </div>

        <div className="mt-5 flex flex-wrap gap-3">
          {!completed && (
            <Link
              href={`/interview/${replay.session_id}`}
              className="rounded-sm bg-[#173f33] px-5 py-2.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
            >
              继续作答
            </Link>
          )}
          <Link
            href="/interview"
            className="rounded-sm border border-[#173f33]/20 px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
          >
            返回模拟面试
          </Link>
          <Link
            href="/me"
            className="px-2 py-2.5 text-sm font-medium text-[#526158] transition hover:text-[#173f33]"
          >
            个人中心
          </Link>
        </div>
      </section>

      <section className="mt-6 space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 className="font-display text-2xl text-[#17231e]">问答流水</h2>
          {completed ? (
            <Link
              href={`/interview/${replay.session_id}/report`}
              className="rounded-sm bg-[#173f33] px-4 py-2 text-xs font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
            >
              {replay.status === "evaluated" ? "查看评估报告" : "生成评估报告"}
            </Link>
          ) : (
            <span className="text-xs text-[#78847c]">完成本场面试后可生成评估报告</span>
          )}
        </div>

        {notice && (
          <p role="status" className="mb-4 rounded-sm border border-[#2d6a55]/20 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]">
            {notice}
          </p>
        )}
        {replay.turns.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-[#173f33]/15 bg-[#fbf9f4]/70 px-6 py-10 text-center text-sm text-[#78847c]">
            本场面试暂无问答记录。
          </div>
        ) : (
          replay.turns.map((turn, index) => {
            const turnScore = turn.turn_score ?? turn.total_score;
            const decision = turn.decision as
              | { action?: string; reason?: string; source?: string }
              | null;
            return (
              <article
                key={turn.id}
                className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-5 sm:p-6"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-[#989184]">
                      #{index + 1}
                    </span>
                    <span className="rounded-full bg-[#173f33] px-2.5 py-1 text-[11px] font-medium text-[#f8f5ee]">
                      第 {turn.question_index + 1} 题
                    </span>
                    {turn.is_followup && (
                      <span className="rounded-full bg-[#f4ddd5] px-2.5 py-1 text-[11px] font-semibold text-[#95402e]">
                        追问
                      </span>
                    )}
                    {turn.is_timeout && (
                      <span className="rounded-full bg-[#f7e4de] px-2.5 py-1 text-[11px] font-medium text-[#8f3523]">
                        超时
                      </span>
                    )}
                  </div>
                  <span className="flex items-center gap-2">
                    {typeof turnScore === "number" && (
                      <span className="rounded-full border border-[#173f33]/15 px-2.5 py-1 text-[11px] font-medium text-[#33473d]">
                        本题得分{" "}
                        <strong className="font-mono">{turnScore.toFixed(1)}</strong>
                      </span>
                    )}
                    <span className="font-mono text-xs text-[#78847c]">
                      用时 {formatClock(turn.duration_sec)}
                    </span>
                  </span>
                </div>

                <div className="mt-4 rounded-xl bg-[#f4f0e6]/75 px-4 py-3.5">
                  <p className="text-[11px] font-semibold tracking-[0.16em] text-[#87938b]">
                    面试官
                  </p>
                  <p className="mt-1.5 whitespace-pre-line text-sm leading-7 text-[#223c31]">
                    {turn.question_text}
                  </p>
                </div>

                <div className="mt-3 rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] px-4 py-3.5">
                  <p className="text-[11px] font-semibold tracking-[0.16em] text-[#87938b]">
                    我的回答
                  </p>
                  <p className="mt-1.5 whitespace-pre-line text-sm leading-7 text-[#3f5148]">
                    {turn.answer_text ?? "未作答"}
                  </p>
                </div>

                {turn.has_audio && (
                  <div className="mt-3 rounded-xl border border-[#173f33]/10 bg-[#f7f3ea] p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-xs font-semibold text-[#33473d]">
                        语音转写与表达特征（原始特征值）
                      </p>
                      {turn.speech_features && (
                        <span className="text-[11px] text-[#87938b]">
                          来源：{turn.speech_features.asr_provider ?? "asr"} ·{" "}
                          {turn.speech_features.asr_model ?? "—"}
                        </span>
                      )}
                    </div>
                    {turn.asr_raw_text && turn.asr_raw_text !== turn.answer_text && (
                      <p className="mt-2 rounded-sm bg-[#efe9dc] px-3 py-2 text-xs leading-6 text-[#6b6255]">
                        原始转写：{turn.asr_raw_text}
                      </p>
                    )}
                    {turn.speech_features && (
                    <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
                      {[
                        [
                          "语速",
                          `${formatNumber(turn.speech_features.speech_rate_cpm)} 字/分`,
                        ],
                        [
                          "停顿",
                          `${formatNumber(turn.speech_features.pause_count ?? undefined, 0)} 次`,
                        ],
                        ["静默率", formatPercent(turn.speech_features.silence_ratio)],
                        ["填充词", formatPercent(turn.speech_features.filler_ratio)],
                        ["ASR 置信度", formatPercent(turn.asr_confidence)],
                        ["录音时长", `${formatNumber(turn.speech_features.duration_sec)} 秒`],
                      ].map(([label, value]) => (
                        <div key={label} className="rounded-lg bg-[#fdfbf7] px-3 py-2">
                          <p className="text-[10px] text-[#87938b]">{label}</p>
                          <p className="mt-1 font-mono text-xs text-[#223c31]">{value}</p>
                        </div>
                      ))}
                    </div>
                    )}
                    <TurnAudioControls
                      token={token}
                      sessionId={replay.session_id}
                      turnId={turn.id}
                      onDeleted={handleAudioDeleted}
                    />
                    <p className="mt-2 text-[11px] leading-5 text-[#87938b]">
                      表达 3 维（语速、清晰度、自信度）由评分引擎根据以上原始特征按固定规则映射，逐维评分与依据见评估报告。
                    </p>
                  </div>
                )}

                {turn.evaluations && turn.evaluations.length > 0 ? (
                  <div className="mt-3 rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] p-4">
                    <p className="text-xs font-semibold text-[#33473d]">
                      本题逐维得分与证据
                      {typeof turnScore === "number" && (
                        <span className="ml-2 font-mono font-medium text-[#23604d]">
                          本题得分 {turnScore.toFixed(1)}
                        </span>
                      )}
                    </p>
                    <div className="mt-2.5 space-y-2.5">
                      {turn.evaluations.map((evaluation, evalIndex) => (
                        <div
                          key={`${evaluation.dimension}-${evalIndex}`}
                          className="rounded-lg border border-[#173f33]/10 bg-[#fbf9f4] px-3.5 py-2.5"
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="rounded-full bg-[#173f33] px-2.5 py-0.5 text-[11px] font-medium text-[#f8f5ee]">
                              {evaluation.dimension}
                            </span>
                            <span className="font-mono text-sm font-semibold text-[#223c31]">
                              {typeof evaluation.score === "number"
                                ? `${evaluation.score.toFixed(1)} 分`
                                : "无语音数据"}
                            </span>
                          </div>
                          {evaluation.evidence && (
                            <p className="mt-1.5 whitespace-pre-line text-xs leading-6 text-[#4e5e55]">
                              证据：{evaluation.evidence}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  completed && (
                    <p className="mt-3 text-[11px] leading-5 text-[#87938b]">
                      本题暂无逐维评分（未评估或旧数据），生成评估报告后可查看逐题得分与证据。
                    </p>
                  )
                )}

                {decision && (
                  <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-[#78847c]">
                    <span className="rounded-full border border-[#173f33]/12 px-2.5 py-1 text-[#4e5e55]">
                      面试官决策：{ACTION_LABEL[decision.action ?? ""] ?? decision.action ?? "—"}
                    </span>
                    {decision.source && (
                      <span className="rounded-full bg-[#ece8dd] px-2.5 py-1">
                        判定来源：{decision.source === "llm" ? "LLM" : "规则降级"}
                      </span>
                    )}
                    {decision.reason && (
                      <span className="leading-6">依据：{decision.reason}</span>
                    )}
                  </div>
                )}
              </article>
            );
          })
        )}
      </section>
    </div>,
  );
}
