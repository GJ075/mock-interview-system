"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import { api, ApiError, RetestCompareResponse } from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const DIFFICULTY_LABEL: Record<string, string> = { easy: "简单", medium: "适中", hard: "困难" };
const CATEGORY_LABEL: Record<string, string> = {
  tech: "技术知识",
  project: "项目深挖",
  scenario: "场景题",
  behavior: "行为题",
};

function formatNumber(value: number | null | undefined, digits = 1): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—";
}

function formatDelta(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  if (value > 0) return `+${value.toFixed(1)}`;
  return value.toFixed(1);
}

function deltaTone(value: number | null | undefined): string {
  if (typeof value !== "number") return "text-[#87938b]";
  if (value > 0) return "text-[#1f5a45]";
  if (value < 0) return "text-[#8f3523]";
  return "text-[#637068]";
}

function deltaBadge(value: number | null | undefined): string {
  if (typeof value !== "number") return "无对比数据";
  if (value > 0) return `↑ +${value.toFixed(1)}`;
  if (value < 0) return `↓ ${value.toFixed(1)}`;
  return "持平 0.0";
}

export default function RetestComparePage() {
  const [token, setToken] = useState<string | null>(null);
  const [checkedAuth, setCheckedAuth] = useState(false);
  const [loading, setLoading] = useState(true);
  const [compare, setCompare] = useState<RetestCompareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [preId, setPreId] = useState<number | null>(null);
  const [postId, setPostId] = useState<number | null>(null);

  useEffect(() => {
    const storedToken = getStoredToken();
    const params = new URLSearchParams(window.location.search);
    const pre = Number(params.get("pre"));
    const post = Number(params.get("post"));
    setPreId(Number.isInteger(pre) && pre > 0 ? pre : null);
    setPostId(Number.isInteger(post) && post > 0 ? post : null);
    if (!storedToken) {
      setCheckedAuth(true);
      setLoading(false);
      return;
    }
    setToken(storedToken);
    if (!Number.isInteger(pre) || pre < 1 || !Number.isInteger(post) || post < 1) {
      setError("缺少有效的 pre / post 场次参数，请从闭环反馈页选择复测对比。");
      setCheckedAuth(true);
      setLoading(false);
      return;
    }
    let cancelled = false;
    api
      .compareRetest(storedToken, pre, post)
      .then((data) => {
        if (!cancelled) setCompare(data);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
        } else {
          setError(err instanceof ApiError ? err.message : "加载复测对比失败");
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

  const shell = (content: React.ReactNode) => (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[520px]" />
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
        正在加载复测对比…
      </div>,
    );
  }

  if (!token) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">登录后查看复测对比</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">复测对比仅对本人账号开放。</p>
        <Link href="/login" className="mt-6 inline-flex rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee]">
          前往登录
        </Link>
      </section>,
    );
  }

  if (!compare) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">无法查看复测对比</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]" data-testid="compare-error">
          {error ?? "前测与后测尚未完成评估，或两场不构成复测关系。"}
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link href="/feedback" className="rounded-sm bg-[#173f33] px-5 py-3 text-sm font-medium text-[#f8f5ee]">
            返回闭环反馈
          </Link>
          {preId && postId && (
            <>
              <Link
                href={`/interview/${preId}/report`}
                className="rounded-sm border border-[#173f33]/20 px-5 py-3 text-sm font-medium text-[#33473d]"
              >
                查看前测报告
              </Link>
              <Link
                href={`/interview/${postId}`}
                className="rounded-sm border border-[#173f33]/20 px-5 py-3 text-sm font-medium text-[#33473d]"
              >
                打开后测场次
              </Link>
            </>
          )}
        </div>
      </section>,
    );
  }

  return shell(
    <div className="py-8 lg:py-10">
      <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
              <span className="h-px w-9 bg-[#a24c2f]" />
              RETEST COMPARISON
            </div>
            <h1 className="mt-3 font-display text-3xl text-[#17231e] sm:text-4xl">
              {compare.position_name} · 复测对比
            </h1>
            <p className="mt-3 text-sm leading-7 text-[#637068]">
              前测 #{compare.pre_session_id} → 后测 #{compare.post_session_id} ·{" "}
              {compare.mode === "voice" ? "语音作答" : "文字作答"} ·{" "}
              {DIFFICULTY_LABEL[compare.difficulty] ?? compare.difficulty} 难度 · {compare.question_count} 题
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              href={`/interview/${compare.pre_session_id}/report`}
              className="rounded-sm border border-[#173f33]/20 px-4 py-2 text-xs font-medium text-[#33473d]"
            >
              前测报告 #{compare.pre_session_id}
            </Link>
            <Link
              href={`/interview/${compare.post_session_id}/report`}
              className="rounded-sm border border-[#173f33]/20 px-4 py-2 text-xs font-medium text-[#33473d]"
            >
              后测报告 #{compare.post_session_id}
            </Link>
          </div>
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl bg-[#173f33] px-5 py-4 text-[#f8f5ee]" data-testid="compare-total">
            <p className="text-xs text-[#c5d6cb]">综合总分提升幅度</p>
            <p className="mt-1 font-mono text-4xl font-semibold">{formatDelta(compare.total.delta)}</p>
            <p className="mt-1 text-[11px] text-[#c5d6cb]">
              前测 {formatNumber(compare.pre_total_score)}（{compare.pre_grade}） → 后测 {formatNumber(compare.post_total_score)}（{compare.post_grade}）
            </p>
          </div>
          <div className="rounded-xl bg-[#f3eee3] px-5 py-4">
            <p className="text-xs text-[#87938b]">内容得分（4 维）</p>
            <p className={`mt-1 font-mono text-3xl font-semibold ${deltaTone(compare.content.delta)}`}>
              {formatDelta(compare.content.delta)}
            </p>
            <p className="mt-1 text-[11px] text-[#87938b]">
              前测 {formatNumber(compare.content.pre_score)} → 后测 {formatNumber(compare.content.post_score)}
            </p>
          </div>
          <div className="rounded-xl bg-[#f3eee3] px-5 py-4">
            <p className="text-xs text-[#87938b]">表达得分（3 维）</p>
            <p className={`mt-1 font-mono text-3xl font-semibold ${deltaTone(compare.expression.delta)}`}>
              {compare.expression.delta === null ? "无语音数据" : formatDelta(compare.expression.delta)}
            </p>
            <p className="mt-1 text-[11px] text-[#87938b]">
              {compare.expression.delta === null
                ? "前测或后测为文字作答，不计算表达 3 维提升幅度"
                : `前测 ${formatNumber(compare.expression.pre_score)} → 后测 ${formatNumber(compare.expression.post_score)}`}
            </p>
          </div>
        </div>
      </section>

      <section className="mt-6 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
        <h2 className="font-display text-2xl text-[#17231e]">各维度提升幅度</h2>
        <p className="mt-1 text-xs text-[#637068]">
          提升幅度 = 后测得分 − 前测得分；分数为 0–100，正值为提升、负值为下降；缺失语音数据的维度标注「无语音数据」，不计算差值也不补零。
        </p>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[620px] text-left text-xs">
            <thead>
              <tr className="border-b border-[#173f33]/10 text-[#87938b]">
                <th className="py-2.5 pr-3 font-medium">维度</th>
                <th className="py-2.5 pr-3 font-medium">类型</th>
                <th className="py-2.5 pr-3 font-medium">前测得分</th>
                <th className="py-2.5 pr-3 font-medium">后测得分</th>
                <th className="py-2.5 pr-3 font-medium">提升幅度</th>
                <th className="py-2.5 font-medium">方向</th>
              </tr>
            </thead>
            <tbody>
              {compare.dimensions.map((item) => (
                <tr key={item.dimension} className="border-b border-[#173f33]/8" data-testid={`compare-dim-${item.dimension}`}>
                  <td className="py-2.5 pr-3 font-semibold text-[#223c31]">{item.dimension}</td>
                  <td className="py-2.5 pr-3 text-[#637068]">{item.group === "content" ? "内容" : "表达"}</td>
                  <td className="py-2.5 pr-3 font-mono text-[#4e5e55]">
                    {item.pre_score === null ? "无语音数据" : formatNumber(item.pre_score)}
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-[#4e5e55]">
                    {item.post_score === null ? "无语音数据" : formatNumber(item.post_score)}
                  </td>
                  <td className={`py-2.5 pr-3 font-mono font-semibold ${deltaTone(item.delta)}`}>
                    {item.delta === null ? "—" : formatDelta(item.delta)}
                  </td>
                  <td className={`py-2.5 font-medium ${deltaTone(item.delta)}`}>{deltaBadge(item.delta)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="mt-6 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
        <h2 className="font-display text-2xl text-[#17231e]">平行题目匹配</h2>
        <p className="mt-1 text-xs text-[#637068]">
          复测优先选择同技能节点、同难度的不同题目；无同节点第二题时按同节点（难度相近）、同类别同难度、同类别（难度相近）、岗位内其他题目依次回退，下表如实记录每题的匹配方式。
        </p>
        <div className="mt-4 space-y-3">
          {compare.parallel_questions.map((pair) => (
            <article key={`${pair.pre_question_id}-${pair.post_question_id}`} className="rounded-xl border border-[#173f33]/10 bg-[#f7f3ea] p-4" data-testid="parallel-question">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-full bg-[#173f33] px-2.5 py-0.5 text-[11px] font-medium text-[#f8f5ee]">
                  {pair.match_label}
                </span>
                <span className="font-mono text-[11px] text-[#87938b]">
                  前测题 #{pair.pre_question_id} → 后测题 #{pair.post_question_id}
                </span>
              </div>
              <div className="mt-3 grid gap-3 lg:grid-cols-2">
                <div className="rounded-lg bg-[#fdfbf7] px-3.5 py-3">
                  <p className="text-[10px] font-semibold tracking-[0.14em] text-[#87938b]">前测题目</p>
                  <p className="mt-1.5 text-sm leading-6 text-[#223c31]">{pair.pre_stem}</p>
                  <p className="mt-1.5 text-[11px] text-[#78847c]">
                    {pair.pre_skill_node_name ?? "—"} · {CATEGORY_LABEL[pair.pre_category ?? ""] ?? pair.pre_category ?? "—"} · 难度{" "}
                    {pair.pre_difficulty ?? "—"}/5
                  </p>
                </div>
                <div className="rounded-lg bg-[#fdfbf7] px-3.5 py-3">
                  <p className="text-[10px] font-semibold tracking-[0.14em] text-[#87938b]">后测题目</p>
                  <p className="mt-1.5 text-sm leading-6 text-[#223c31]">{pair.post_stem}</p>
                  <p className="mt-1.5 text-[11px] text-[#78847c]">
                    {pair.post_skill_node_name ?? "—"} · {CATEGORY_LABEL[pair.post_category ?? ""] ?? pair.post_category ?? "—"} · 难度{" "}
                    {pair.post_difficulty ?? "—"}/5
                  </p>
                </div>
              </div>
            </article>
          ))}
          {compare.parallel_questions.length === 0 && (
            <p className="text-sm text-[#78847c]">后测题目计划中未记录与前测的题目对应关系。</p>
          )}
        </div>
      </section>

      <section className="mt-6 rounded-2xl border border-[#a24c2f]/25 bg-[#f8ece5] p-6">
        <h2 className="font-display text-xl text-[#7d4b3d]">结果解读说明</h2>
        <ul className="mt-3 space-y-2 text-sm leading-7 text-[#7d4b3d]">
          {compare.notes.map((note, index) => (
            <li key={index} className="flex gap-2">
              <span className="font-mono text-xs">·</span>
              <span>{note}</span>
            </li>
          ))}
        </ul>
      </section>

      <div className="mt-6 flex flex-wrap gap-3">
        <Link href="/feedback" className="rounded-sm bg-[#173f33] px-5 py-2.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]">
          返回闭环反馈
        </Link>
        <Link
          href={`/interview/${compare.post_session_id}/replay`}
          className="rounded-sm border border-[#173f33]/20 px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
        >
          查看后测回放
        </Link>
        <Link
          href={`/interview/${compare.pre_session_id}/replay`}
          className="rounded-sm border border-[#173f33]/20 px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
        >
          查看前测回放
        </Link>
      </div>

      <footer className="mt-10 flex flex-wrap items-center justify-between gap-3 border-t border-[#173f33]/10 pt-5 text-xs text-[#87938b]">
        <span>大学生模拟面试智能评估与闭环反馈系统 · 阶段 8 测试与答辩准备</span>
        <Link href="/me" className="font-medium text-[#526158] hover:text-[#173f33]">
          返回个人中心
        </Link>
      </footer>
    </div>,
  );
}
