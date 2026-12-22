"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import { TurnAudioControls } from "@/components/TurnAudioControls";
import { api, ApiError, EvaluationRecord, ReportResponse, TurnEvaluation } from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const CONTENT_DIMS = ["技术正确性", "知识深度", "逻辑严谨性", "岗位匹配度"];
const EXPRESSION_DIMS = ["语速", "清晰度", "自信度"];

function formatNumber(value: number | null | undefined, digits = 1): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—";
}

function formatPercent(value: number | null | undefined): string {
  return typeof value === "number" && Number.isFinite(value)
    ? `${(value * 100).toFixed(1)}%`
    : "—";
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

function scoreTone(score: number): string {
  if (score >= 85) return "text-[#1f5a45]";
  if (score >= 70) return "text-[#3d6b48]";
  if (score >= 55) return "text-[#8a6a2a]";
  return "text-[#8f3523]";
}

function gradeTone(grade: string): string {
  if (grade === "优秀") return "bg-[#dce8de] text-[#1f5a45]";
  if (grade === "良好") return "bg-[#e4ecd9] text-[#3d6b48]";
  if (grade === "合格") return "bg-[#f3e8cf] text-[#7c6024]";
  return "bg-[#f7e4de] text-[#8f3523]";
}

type RadarAxis = { label: string; score: number; peer: number | null };

function RadarChart({ axes }: { axes: RadarAxis[] }) {
  const width = 440;
  const height = 380;
  const cx = width / 2;
  const cy = height / 2 + 4;
  const radius = 122;
  const count = axes.length;
  if (count < 3) {
    return null;
  }
  const angleFor = (index: number) => (-Math.PI / 2) + (index * 2 * Math.PI) / count;
  const point = (index: number, value: number) => {
    const angle = angleFor(index);
    const r = (Math.max(0, Math.min(100, value)) / 100) * radius;
    return { x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle) };
  };
  const polygonPoints = (values: number[]) =>
    values
      .map((value, index) => {
        const p = point(index, value);
        return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
      })
      .join(" ");

  const rings = [20, 40, 60, 80, 100];
  const hasPeer = axes.every((axis) => typeof axis.peer === "number" && Number.isFinite(axis.peer));

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="mx-auto h-auto w-full max-w-[460px]"
      role="img"
      aria-label="能力维度雷达图"
      data-testid="radar-chart"
    >
      {rings.map((ring) => (
        <polygon
          key={ring}
          points={polygonPoints(axes.map(() => ring))}
          fill={ring === 100 ? "#fbf9f4" : "none"}
          stroke="#173f33"
          strokeOpacity={ring === 100 ? 0.25 : 0.12}
          strokeWidth={1}
        />
      ))}
      {axes.map((axis, index) => {
        const outer = point(index, 100);
        const labelPos = point(index, 122);
        const anchor =
          Math.abs(labelPos.x - cx) < 8 ? "middle" : labelPos.x > cx ? "start" : "end";
        return (
          <g key={axis.label}>
            <line
              x1={cx}
              y1={cy}
              x2={outer.x}
              y2={outer.y}
              stroke="#173f33"
              strokeOpacity={0.14}
              strokeWidth={1}
            />
            <text
              x={labelPos.x}
              y={labelPos.y + 4}
              textAnchor={anchor}
              className="fill-[#4e5e55]"
              fontSize="12"
              fontWeight="600"
            >
              {axis.label}
            </text>
          </g>
        );
      })}
      {hasPeer && (
        <polygon
          points={polygonPoints(axes.map((axis) => axis.peer as number))}
          fill="#a24c2f"
          fillOpacity={0.12}
          stroke="#a24c2f"
          strokeWidth={1.6}
          strokeDasharray="5 4"
          data-testid="radar-peer"
        />
      )}
      <polygon
        points={polygonPoints(axes.map((axis) => axis.score))}
        fill="#173f33"
        fillOpacity={0.2}
        stroke="#173f33"
        strokeWidth={2}
        data-testid="radar-self"
      />
      {axes.map((axis, index) => {
        const p = point(index, axis.score);
        return (
          <g key={`dot-${axis.label}`}>
            <circle cx={p.x} cy={p.y} r={3.6} fill="#173f33" />
            <text
              x={p.x}
              y={p.y - 8}
              textAnchor="middle"
              fontSize="10.5"
              fontWeight="700"
              className="fill-[#173f33]"
            >
              {axis.score.toFixed(0)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function formatExpressionBasis(
  basis: string | Record<string, unknown> | null | undefined,
): string | null {
  if (!basis) return null;
  if (typeof basis === "string") return basis;
  if (typeof basis.label === "string" && basis.label) return basis.label;
  const parts = Object.entries(basis)
    .filter(([, value]) => value !== null && value !== undefined && value !== "")
    .map(([key, value]) => `${key}：${typeof value === "object" ? JSON.stringify(value) : String(value)}`);
  return parts.length > 0 ? parts.join("；") : null;
}

function featureItems(turn: TurnEvaluation): [string, string][] {
  const features = turn.speech_features;
  if (!features) {
    return [];
  }
  const items: [string, string][] = [];
  if (typeof features.speech_rate_cpm === "number") {
    items.push(["语速", `${features.speech_rate_cpm.toFixed(1)} 字/分`]);
  }
  if (typeof features.pause_count === "number") {
    items.push(["停顿", `${features.pause_count} 次`]);
  }
  if (typeof features.silence_ratio === "number") {
    items.push(["静默率", formatPercent(features.silence_ratio)]);
  }
  if (typeof features.filler_ratio === "number") {
    items.push([
      "填充词",
      `${formatPercent(features.filler_ratio)}（${features.filler_count ?? 0} 次）`,
    ]);
  }
  if (typeof features.asr_confidence === "number") {
    items.push(["ASR 置信度", formatPercent(features.asr_confidence)]);
  }
  if (typeof features.duration_sec === "number") {
    items.push(["语音时长", `${features.duration_sec.toFixed(1)} 秒`]);
  }
  return items;
}

export default function InterviewReportPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const sessionId = Number(params.id);
  const [token, setToken] = useState<string | null>(null);
  const [checkedAuth, setCheckedAuth] = useState(false);
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [evaluating, setEvaluating] = useState(false);
  const [needEvaluate, setNeedEvaluate] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<"markdown" | "pdf" | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const [retestBusy, setRetestBusy] = useState(false);
  const [retestError, setRetestError] = useState<string | null>(null);
  const [reevaluating, setReevaluating] = useState(false);
  const [reevaluateError, setReevaluateError] = useState<string | null>(null);
  const [reevaluateNotice, setReevaluateNotice] = useState<string | null>(null);
  const [audioNotice, setAudioNotice] = useState<string | null>(null);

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
      .sessionReport(storedToken, sessionId)
      .then((data) => {
        if (!cancelled) {
          setReport(data);
        }
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
        } else if (err instanceof ApiError && err.code === "REPORT_NOT_FOUND") {
          setNeedEvaluate(true);
        } else {
          setError(err instanceof ApiError ? err.message : "加载评估报告失败");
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

  async function handleEvaluate() {
    if (!token || evaluating) {
      return;
    }
    setEvaluating(true);
    setError(null);
    try {
      const data = await api.evaluateSession(token, sessionId);
      setReport(data);
      setNeedEvaluate(false);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setError(err instanceof ApiError ? err.message : "生成评估报告失败");
      }
    } finally {
      setEvaluating(false);
    }
  }

  async function handleReevaluate() {
    if (!token || reevaluating) {
      return;
    }
    setReevaluating(true);
    setReevaluateError(null);
    setReevaluateNotice(null);
    try {
      const data = await api.reevaluateSession(token, sessionId);
      setReport(data);
      setNeedEvaluate(false);
      setReevaluateNotice("已重新评估，报告已更新");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setReevaluateError(err instanceof ApiError ? err.message : "重新评估失败，请稍后重试");
      }
    } finally {
      setReevaluating(false);
    }
  }

  async function handleAudioDeleted(turnId: number) {
    setAudioNotice("本题录音已删除");
    if (!token) return;
    try {
      setReport(await api.sessionReport(token, sessionId));
    } catch {
      setReport((previous) =>
        previous
          ? {
              ...previous,
              turns: previous.turns.map((turn) =>
                turn.turn_id === turnId ? { ...turn, has_audio: false } : turn,
              ),
            }
          : previous,
      );
    }
  }

  async function handleExport(format: "markdown" | "pdf") {
    if (!token || exporting) {
      return;
    }
    setExporting(format);
    setExportError(null);
    try {
      const { blob, filename } = await api.reportExport(token, sessionId, format);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 4000);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setExportError(err instanceof ApiError ? err.message : "导出报告失败");
      }
    } finally {
      setExporting(null);
    }
  }

  async function handleStartRetest() {
    if (!token || !report || retestBusy) {
      return;
    }
    setRetestBusy(true);
    setRetestError(null);
    try {
      const result = await api.createRetest(token, report.session_id);
      router.push(`/interview/${result.session.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setRetestError(err instanceof ApiError ? err.message : "创建复测场失败");
      }
    } finally {
      setRetestBusy(false);
    }
  }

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
        正在加载评估报告…
      </div>,
    );
  }

  if (!token) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">登录后查看评估报告</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          报告只对创建本场面试的学生账号开放，教师与其他账号无法查看个人评估结果。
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

  if (!report) {
    if (needEvaluate) {
      return shell(
        <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-8 text-center shadow-paper">
          <p className="text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
            EVALUATION REPORT
          </p>
          <h1 className="mt-3 font-display text-3xl text-[#17231e]">本场评估报告尚未生成</h1>
          <p className="mt-3 text-sm leading-7 text-[#637068]">
            点击下方按钮，评分引擎将逐题逐维评分：内容 4 维（技术正确性、知识深度、逻辑严谨性、岗位匹配度），
            语音作答还会计算表达 3 维（语速、清晰度、自信度），每个分数都附评分依据并引用回答原句。
          </p>
          {error && (
            <p role="alert" className="mt-4 text-sm text-[#8f3523]">
              {error}
            </p>
          )}
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <button
              type="button"
              onClick={handleEvaluate}
              disabled={evaluating}
              className="rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:opacity-60"
            >
              {evaluating ? "评分引擎正在逐题评估…" : "生成评估报告"}
            </button>
            <Link
              href={`/interview/${sessionId}/replay`}
              className="rounded-sm border border-[#173f33]/20 px-6 py-3 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
            >
              查看本场回放
            </Link>
          </div>
        </section>,
      );
    }
    return shell(
      <section className="mt-10 rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">无法查看评估报告</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          {error ?? "报告不存在或你没有访问权限。"}
        </p>
        <Link
          href={`/interview/${sessionId}`}
          className="mt-6 inline-flex rounded-sm bg-[#173f33] px-5 py-3 text-sm font-medium text-[#f8f5ee]"
        >
          返回本场面试
        </Link>
      </section>,
    );
  }

  const dims = report.dimension_scores ?? {};
  const contentScores = dims.content ?? {};
  const expressionScores = dims.expression ?? {};
  const weights = dims.weights ?? {};
  const expressionAvailable =
    typeof dims.expression_score === "number" && dims.expression_available !== false;
  const expressionBasis = formatExpressionBasis(
    dims.expression_basis ?? report.expression_basis,
  );
  const scoredExpressionDims = expressionAvailable
    ? EXPRESSION_DIMS.filter((dimension) => typeof expressionScores[dimension] === "number")
    : [];
  const activeDimensions = [...CONTENT_DIMS, ...scoredExpressionDims];
  const totalWeight = activeDimensions.reduce(
    (sum, dimension) => sum + Number(weights[dimension] ?? 0),
    0,
  );
  const normalizedPercent = (dimension: string) =>
    totalWeight > 0 ? (Number(weights[dimension] ?? 0) / totalWeight) * 100 : 0;

  const peer = report.peer_avg_snapshot ?? {};
  const peerDims = peer.dimensions ?? {};
  const radarAxes: RadarAxis[] = activeDimensions.map((dimension) => ({
    label: dimension,
    score: Number(contentScores[dimension] ?? expressionScores[dimension] ?? 0),
    peer:
      typeof peerDims[dimension] === "number" ? Number(peerDims[dimension]) : null,
  }));

  const scoring = dims.scoring ?? {};

  return shell(
    <div className="py-8 lg:py-10">
      <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
              <span className="h-px w-9 bg-[#a24c2f]" />
              EVALUATION REPORT
            </div>
            <h1 className="mt-3 font-display text-3xl text-[#17231e] sm:text-4xl">
              {report.position_name} · 评估报告
            </h1>
            <p className="mt-3 text-sm leading-7 text-[#637068]">
              编号 #{report.session_id} ·{" "}
              {report.mode === "voice" ? "语音作答" : "文字作答"} ·{" "}
              {report.difficulty === "easy"
                ? "简单"
                : report.difficulty === "hard"
                  ? "困难"
                  : "适中"}{" "}
              难度 · {report.interviewer_style}风格 · 评估于 {formatDate(report.evaluated_at)}
            </p>
          </div>
          <span
            className={`rounded-full px-3.5 py-1.5 text-xs font-semibold ${gradeTone(report.grade)}`}
            data-testid="report-grade"
          >
            等级：{report.grade}
          </span>
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl bg-[#173f33] px-5 py-4 text-[#f8f5ee]">
            <p className="text-xs text-[#c5d6cb]">综合总分</p>
            <p className="mt-1.5 font-display text-4xl" data-testid="report-total-score">
              {report.total_score.toFixed(1)}
            </p>
            <p className="mt-1 text-[11px] text-[#c5d6cb]">
              等级规则：≥85 优秀 · 70–84 良好 · 55–69 合格 · &lt;55 待提升
            </p>
          </div>
          <div className="rounded-xl bg-[#f3eee3] px-5 py-4">
            <p className="text-xs text-[#87938b]">内容得分（4 维）</p>
            <p className="mt-1.5 font-display text-3xl text-[#223c31]">
              {formatNumber(dims.content_score)}
            </p>
            <p className="mt-1 text-[11px] text-[#87938b]">
              占语音总分 70% / 文字总分 100%
            </p>
          </div>
          <div className="rounded-xl bg-[#f3eee3] px-5 py-4">
            <p className="text-xs text-[#87938b]">表达得分（3 维）</p>
            <p className="mt-1.5 font-display text-3xl text-[#223c31]">
              {expressionAvailable ? formatNumber(dims.expression_score) : "无语音数据"}
            </p>
            <p className="mt-1 text-[11px] text-[#87938b]">
              {expressionAvailable ? "占语音总分 30%" : "无语音数据，不计算表达 3 维"}
            </p>
            {expressionBasis && (
              <p className="mt-1 text-[11px] leading-5 text-[#87938b]">
                表达分依据：{expressionBasis}
              </p>
            )}
          </div>
          <div className="rounded-xl bg-[#f3eee3] px-5 py-4">
            <p className="text-xs text-[#87938b]">有效作答</p>
            <p className="mt-1.5 font-display text-3xl text-[#223c31]">
              {dims.scored_turns ?? report.turns.length} 轮
            </p>
            <p className="mt-1 text-[11px] text-[#87938b]">
              语音轮次 {dims.voice_turns ?? 0} · 追问 {dims.followup_turns ?? 0}
            </p>
          </div>
        </div>

        {report.degraded_events.length > 0 && (
          <div className="mt-4 rounded-xl border border-[#a24c2f]/25 bg-[#f8ece5] px-5 py-3 text-xs leading-6 text-[#7d4b3d]">
            <p className="font-semibold">降级与数据说明</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4">
              {report.degraded_events.map((event) => (
                <li key={`${event.stage}-${event.reason}`}>
                  [{event.stage}/{event.reason}] {event.message}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="mt-5 flex flex-wrap gap-3">
          <button
            type="button"
            onClick={handleReevaluate}
            disabled={reevaluating}
            className="rounded-sm bg-[#173f33] px-5 py-2.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:opacity-60"
          >
            {reevaluating ? "正在重新评估…" : "重新评估"}
          </button>
          <button
            type="button"
            onClick={() => handleExport("markdown")}
            disabled={exporting !== null}
            className="rounded-sm bg-[#173f33] px-5 py-2.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:opacity-60"
          >
            {exporting === "markdown" ? "正在导出 Markdown…" : "导出 Markdown 报告"}
          </button>
          <button
            type="button"
            onClick={() => handleExport("pdf")}
            disabled={exporting !== null}
            className="rounded-sm border border-[#173f33]/25 bg-[#fdfbf7] px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/45 disabled:opacity-60"
          >
            {exporting === "pdf" ? "正在导出 PDF…" : "导出 PDF 报告"}
          </button>
          <button
            type="button"
            onClick={handleStartRetest}
            disabled={retestBusy}
            className="rounded-sm border border-[#173f33]/25 bg-[#fdfbf7] px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/45 disabled:opacity-60"
          >
            {retestBusy ? "正在创建复测场…" : "基于本场开始复测"}
          </button>
          <Link
            href={`/feedback?position_id=${report.position_id}`}
            className="rounded-sm border border-[#173f33]/20 px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
          >
            查看闭环反馈
          </Link>
          <Link
            href={`/interview/${report.session_id}/replay`}
            className="rounded-sm border border-[#173f33]/20 px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
          >
            查看本场回放
          </Link>
          <Link
            href="/interview"
            className="rounded-sm border border-[#173f33]/20 px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
          >
            再开始一场
          </Link>
        </div>
        {reevaluateNotice && (
          <p role="status" className="mt-3 text-sm text-[#23604d]">
            {reevaluateNotice}
          </p>
        )}
        {reevaluateError && (
          <p role="alert" className="mt-3 text-sm text-[#8f3523]">
            {reevaluateError}
          </p>
        )}
        {audioNotice && (
          <p role="status" className="mt-3 text-sm text-[#23604d]">
            {audioNotice}
          </p>
        )}
        {exportError && (
          <p role="alert" className="mt-3 text-sm text-[#8f3523]">
            {exportError}
          </p>
        )}
        {retestError && (
          <p role="alert" className="mt-3 text-sm text-[#8f3523]">
            {retestError}
          </p>
        )}
      </section>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.05fr_0.95fr]">
        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-2xl text-[#17231e]">能力雷达图</h2>
            <div className="flex flex-wrap items-center gap-4 text-[11px] text-[#637068]">
              <span className="flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#173f33]" />
                本人
              </span>
              {radarAxes.every((axis) => axis.peer !== null) && (
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#a24c2f]" />
                  同岗位均值
                </span>
              )}
            </div>
          </div>
          <p className="mt-1.5 text-xs text-[#637068]">
            {expressionAvailable
              ? "7 维雷达：内容 4 维 + 表达 3 维（满分 100）"
              : "4 维雷达：文字作答仅展示内容 4 维，表达 3 维标注为无语音数据（不绘制）"}
          </p>
          <RadarChart axes={radarAxes} />
        </section>

        <section className="space-y-6">
          <div className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
            <h2 className="font-display text-2xl text-[#17231e]">同岗位均值对比</h2>
            {Number(peer.sample_size ?? 0) > 0 ? (
              <>
                <p className="mt-2 text-xs leading-6 text-[#637068]">
                  样本数 {peer.sample_size}（同岗位其他已完成评估的面试，快照于本次评估时生成）
                </p>
                <div className="mt-4 grid grid-cols-3 gap-2">
                  {(
                    [
                      ["总分均值", peer.total_score],
                      ["内容均值", peer.content_score],
                      ["表达均值", peer.expression_score],
                    ] as [string, number | null | undefined][]
                  ).map(([label, value]) => (
                    <div key={label} className="rounded-lg bg-[#f3eee3] px-3 py-2.5">
                      <p className="text-[10px] text-[#87938b]">{label}</p>
                      <p className="mt-1 font-mono text-sm text-[#223c31]">
                        {formatNumber(value ?? null)}
                      </p>
                    </div>
                  ))}
                </div>
                <div className="mt-4 space-y-2">
                  {radarAxes.map((axis) => (
                    <div key={axis.label} className="flex items-center justify-between text-xs">
                      <span className="text-[#4e5e55]">{axis.label}</span>
                      <span className="font-mono text-[#637068]">
                        本人 {axis.score.toFixed(1)} · 均值{" "}
                        {axis.peer !== null ? axis.peer.toFixed(1) : "—"}
                        {axis.peer !== null && (
                          <span
                            className={
                              axis.score >= axis.peer ? "ml-2 text-[#1f5a45]" : "ml-2 text-[#8f3523]"
                            }
                          >
                            {axis.score >= axis.peer ? "↑" : "↓"}
                            {Math.abs(axis.score - axis.peer).toFixed(1)}
                          </span>
                        )}
                      </span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <p className="mt-3 rounded-xl bg-[#f3eee3] px-4 py-3 text-sm leading-7 text-[#637068]">
                暂无同岗位其他已完成评估的样本（样本数 0），本场不做均值对比。随着后续同学完成评估，新生成的报告会自动加入同岗位均值。
              </p>
            )}
          </div>

          <div className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
            <h2 className="font-display text-2xl text-[#17231e]">维度得分与权重</h2>
            <p className="mt-1 text-xs text-[#637068]">
              {expressionAvailable
                ? "语音作答：内容 4 维权重 70%，表达 3 维权重 30%，按权重归一计算总分。"
                : "文字作答：内容 4 维权重归一为 100%，表达 3 维标注「无语音数据」，不编造分数。"}
            </p>
            <div className="mt-4 space-y-3">
              {activeDimensions.map((dimension) => {
                const score = Number(
                  contentScores[dimension] ?? expressionScores[dimension] ?? 0,
                );
                const isExpression = EXPRESSION_DIMS.includes(dimension);
                return (
                  <div key={dimension}>
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-[#33473d]">
                        {dimension}
                        <span className="ml-2 rounded-full bg-[#ece8dd] px-2 py-0.5 text-[10px] text-[#637068]">
                          {isExpression ? "表达" : "内容"} · 权重{" "}
                          {Math.round(Number(weights[dimension] ?? 0) * 100)}% → 归一{" "}
                          {normalizedPercent(dimension).toFixed(1)}%
                        </span>
                      </span>
                      <span className={`font-mono text-sm font-semibold ${scoreTone(score)}`}>
                        {score.toFixed(1)}
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-[#ece8dd]">
                      <div
                        className="h-full rounded-full bg-[#173f33]"
                        style={{ width: `${Math.max(0, Math.min(100, score))}%` }}
                      />
                    </div>
                  </div>
                );
              })}
              {EXPRESSION_DIMS.filter(
                (dimension) => !scoredExpressionDims.includes(dimension),
              ).map((dimension) => (
                  <div key={dimension} className="opacity-70">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-[#33473d]">
                        {dimension}
                        <span className="ml-2 rounded-full bg-[#ece8dd] px-2 py-0.5 text-[10px] text-[#637068]">
                          表达 · 权重 {Math.round(Number(weights[dimension] ?? 0) * 100)}%
                        </span>
                      </span>
                      <span className="text-[11px] text-[#87938b]">无语音数据</span>
                    </div>
                    <div className="mt-1.5 h-2 rounded-full border border-dashed border-[#173f33]/20 bg-transparent" />
                  </div>
                ))}
            </div>
            <p className="mt-4 text-[11px] leading-5 text-[#87938b]">
              {dims.expression_note}
              {expressionBasis && <> 表达分依据（expression_basis）：{expressionBasis}。</>}
              {scoring.content_models && scoring.content_models.length > 0 && (
                <>
                  {" "}
                  内容评分模型：{scoring.content_models.join("、")}；提示词版本：
                  {scoring.content_prompt_version ?? "—"}
                  {scoring.llm_fallback_used ? "（模型未配置或调用失败，采用规则降级评分，证据仍可追溯）。" : "。"}
                </>
              )}
            </p>
            {scoring.embedding_mode && (
              <div
                data-testid="rag-mode"
                className={`mt-3 rounded-lg border px-3 py-2 text-[11px] leading-5 ${
                  scoring.rag_semantic === false || scoring.rag_available === false
                    ? "border-[#a24c2f]/25 bg-[#f8ece5] text-[#7d4b3d]"
                    : "border-[#173f33]/12 bg-[#eaf1ea] text-[#33473d]"
                }`}
              >
                <p>
                  Embedding 模式：{scoring.embedding_mode}（{scoring.embedding_model ?? "—"}） · RAG 模式：
                  {scoring.rag_mode_label ?? "—"} · 相似度阈值 {scoring.min_similarity ?? "—"}
                </p>
                <p className="mt-0.5 font-medium">
                  {scoring.rag_semantic === false
                    ? "降级：哈希检索（非语义）——不视为语义 RAG，未引用检索片段。"
                    : scoring.rag_available
                      ? "语义 RAG 可用：评分依据中已引用相似度阈值以上的检索片段编号。"
                      : "语义 RAG 不可用（已降级）：评分仅依据回答原句与参考要点。"}
                </p>
              </div>
            )}
          </div>
        </section>
      </div>

      <section className="mt-6">
        <div
          data-testid="feedback-generation"
          className={`rounded-2xl border px-4 py-3 text-xs leading-6 ${
            report.feedback_generation_method === "llm"
              ? "border-[#173f33]/15 bg-[#eaf1ea] text-[#33473d]"
              : "border-[#a24c2f]/20 bg-[#f8ece5] text-[#7d4b3d]"
          }`}
        >
          {report.feedback_generation_method === "llm" ? (
            <>
              报告反馈生成方式：<strong>模型生成</strong>（{report.feedback_model ?? "—"} /{" "}
              {report.feedback_prompt_version ?? "—"}），亮点、不足与建议基于逐题证据与要点命中生成。
            </>
          ) : (
            <>
              报告反馈生成方式：<strong>模板生成</strong>（
              {report.feedback_degraded_reason === "llm_not_configured"
                ? "未配置 DeepSeek API Key，未调用模型"
                : report.feedback_degraded_reason === "llm_request_failed"
                  ? "模型生成失败并重试 1 次后降级"
                  : report.feedback_degraded_reason === "legacy_template"
                    ? "历史报告未记录生成方式"
                    : "模板生成"}
              ）。
            </>
          )}
        </div>
        <div className="mt-4 grid gap-6 lg:grid-cols-3">
          <div className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
            <h2 className="font-display text-xl text-[#1f5a45]">亮点</h2>
            <ul className="mt-3 space-y-2.5 text-sm leading-7 text-[#4e5e55]">
              {report.highlights.map((item, index) => (
                <li key={index} className="rounded-xl bg-[#eaf1ea] px-4 py-2.5">
                  {item}
                </li>
              ))}
            </ul>
          </div>
          <div className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
            <h2 className="font-display text-xl text-[#8f3523]">待提升</h2>
            <ul className="mt-3 space-y-2.5 text-sm leading-7 text-[#4e5e55]">
              {report.weaknesses.map((item, index) => (
                <li key={index} className="rounded-xl bg-[#f8ece5] px-4 py-2.5">
                  {item}
                </li>
              ))}
            </ul>
          </div>
          <div className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
            <h2 className="font-display text-xl text-[#223c31]">改进建议</h2>
            <ol className="mt-3 space-y-2.5 text-sm leading-7 text-[#4e5e55]">
              {report.suggestions.map((item, index) => (
                <li key={index} className="flex gap-2 rounded-xl bg-[#f3eee3] px-4 py-2.5">
                  <span className="font-mono text-xs text-[#87938b]">{index + 1}.</span>
                  <span>{item}</span>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      <section className="mt-8 space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <h2 className="font-display text-2xl text-[#17231e]">逐题评分与依据</h2>
          <span className="text-xs text-[#78847c]">
            共 {report.turns.length} 轮有效作答 · 每次仅评一道题的一个维度 · 证据引用回答原句
          </span>
        </div>
        {report.turns.map((turn) => {
          const features = featureItems(turn);
          return (
            <article
              key={turn.turn_id}
              className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-5 shadow-paper sm:p-6"
              data-testid={`report-turn-${turn.turn_index}`}
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-[#989184]">#{turn.turn_index + 1}</span>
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
                  {!turn.has_audio && (
                    <span className="rounded-full bg-[#ece8dd] px-2.5 py-1 text-[11px] font-medium text-[#637068]">
                      无语音数据
                    </span>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="rounded-full border border-[#173f33]/15 px-2.5 py-1 text-[#33473d]">
                    内容小计 <strong className="font-mono">{turn.content_score.toFixed(1)}</strong>
                  </span>
                  {turn.expression_score !== null ? (
                    <span className="rounded-full border border-[#173f33]/15 px-2.5 py-1 text-[#33473d]">
                      表达小计 <strong className="font-mono">{turn.expression_score.toFixed(1)}</strong>
                    </span>
                  ) : (
                    <span className="rounded-full border border-[#173f33]/15 px-2.5 py-1 text-[#637068]">
                      表达：无语音数据
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-4 grid gap-3 lg:grid-cols-2">
                <div className="rounded-xl bg-[#f4f0e6]/75 px-4 py-3.5">
                  <p className="text-[11px] font-semibold tracking-[0.16em] text-[#87938b]">
                    面试官提问
                  </p>
                  <p className="mt-1.5 whitespace-pre-line text-sm leading-7 text-[#223c31]">
                    {turn.question_text}
                  </p>
                </div>
                <div className="rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] px-4 py-3.5">
                  <p className="text-[11px] font-semibold tracking-[0.16em] text-[#87938b]">
                    考生回答
                  </p>
                  <p className="mt-1.5 whitespace-pre-line text-sm leading-7 text-[#3f5148]">
                    {turn.answer_text || "（未作答）"}
                  </p>
                </div>
              </div>

              {features.length > 0 && (
                <div className="mt-3 rounded-xl border border-[#173f33]/10 bg-[#f7f3ea] p-4">
                  <p className="text-xs font-semibold text-[#33473d]">
                    语音原始特征（表达 3 维的映射依据）
                  </p>
                  <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
                    {features.map(([label, value]) => (
                      <div key={label} className="rounded-lg bg-[#fdfbf7] px-3 py-2">
                        <p className="text-[10px] text-[#87938b]">{label}</p>
                        <p className="mt-1 font-mono text-xs text-[#223c31]">{value}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {turn.has_audio && (
                <TurnAudioControls
                  token={token}
                  sessionId={report.session_id}
                  turnId={turn.turn_id}
                  onDeleted={handleAudioDeleted}
                />
              )}

              <div className="mt-4 space-y-2.5">
                {turn.evaluations.map((evaluation: EvaluationRecord) => (
                  <div
                    key={evaluation.id}
                    className="rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] px-4 py-3"
                    data-testid={`evaluation-${turn.turn_index}-${evaluation.dimension}`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="rounded-full bg-[#173f33] px-2.5 py-0.5 text-[11px] font-medium text-[#f8f5ee]">
                          {evaluation.dimension}
                        </span>
                        <span className="font-mono text-sm font-semibold text-[#223c31]">
                          {evaluation.score.toFixed(1)} 分
                        </span>
                      </div>
                      <span className="font-mono text-[10.5px] text-[#87938b]">
                        {evaluation.model_name} · {evaluation.prompt_version} · T=
                        {evaluation.temperature}
                        {evaluation.retrieved_chunk_ids.length > 0
                          ? ` · 片段 ${evaluation.retrieved_chunk_ids.join(",")}`
                          : ""}
                      </span>
                    </div>
                    <p className="mt-2 whitespace-pre-line text-xs leading-6 text-[#4e5e55]">
                      {evaluation.evidence}
                    </p>
                  </div>
                ))}
              </div>
            </article>
          );
        })}
      </section>

      <footer className="mt-10 flex flex-wrap items-center justify-between gap-3 border-t border-[#173f33]/10 pt-5 text-xs text-[#87938b]">
        <span>
          大学生模拟面试智能评估与闭环反馈系统 · 阶段 8 测试与答辩准备
        </span>
        <Link href="/me" className="font-medium text-[#526158] hover:text-[#173f33]">
          返回个人中心
        </Link>
      </footer>
    </div>,
  );
}
