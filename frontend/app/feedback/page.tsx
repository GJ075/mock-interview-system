"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import {
  api,
  ApiError,
  DiagnosisResponse,
  GrowthRadar,
  GrowthResponse,
  GrowthSession,
  PlanResponse,
  PlanTask,
  Position,
  RecommendationsResponse,
  SessionRecord,
  User,
} from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const DIFFICULTY_LABEL: Record<string, string> = {
  easy: "简单",
  medium: "适中",
  hard: "困难",
};

function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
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

function formatDay(value: string): string {
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  const weekdays = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
  return `${value.slice(5)} ${weekdays[date.getDay()]}`;
}

function formatNumber(value: number | null | undefined, digits = 1): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—";
}

function sampleLabel(sampleTurns?: number, sampleSessions?: number): string | null {
  const parts: string[] = [];
  if (typeof sampleTurns === "number") parts.push(`样本 ${sampleTurns} 轮`);
  if (typeof sampleSessions === "number") parts.push(`${sampleSessions} 场`);
  return parts.length > 0 ? parts.join(" · ") : null;
}

function formatDelta(delta: number | null | undefined): string {
  if (typeof delta !== "number" || !Number.isFinite(delta)) return "—";
  if (delta > 0) return `+${delta.toFixed(1)}`;
  return delta.toFixed(1);
}

function GrowthLineChart({ series }: { series: GrowthSession[] }) {
  const width = 560;
  const height = 250;
  const left = 40;
  const right = 20;
  const top = 24;
  const bottom = 42;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const count = series.length;
  const xFor = (index: number) =>
    count <= 1 ? left + plotWidth / 2 : left + (index / (count - 1)) * plotWidth;
  const yFor = (score: number) => top + plotHeight - (Math.max(0, Math.min(100, score)) / 100) * plotHeight;
  const points = series.map((item, index) => `${xFor(index).toFixed(1)},${yFor(item.total_score).toFixed(1)}`).join(" ");
  const gridScores = [0, 20, 40, 60, 80, 100];

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="h-auto w-full"
      role="img"
      aria-label="历次面试总分折线图"
      data-testid="growth-line-chart"
    >
      {gridScores.map((score) => {
        const y = yFor(score);
        return (
          <g key={score}>
            <line x1={left} y1={y} x2={width - right} y2={y} stroke="#173f33" strokeOpacity={0.12} strokeWidth={1} />
            <text x={left - 8} y={y + 4} textAnchor="end" fontSize="10" className="fill-[#87938b]">
              {score}
            </text>
          </g>
        );
      })}
      {count > 1 && (
        <polyline points={points} fill="none" stroke="#173f33" strokeWidth={2.2} strokeLinejoin="round" />
      )}
      {series.map((item, index) => {
        const x = xFor(index);
        const y = yFor(item.total_score);
        return (
          <g key={item.session_id}>
            <circle cx={x} cy={y} r={4.2} fill={item.is_retest_of ? "#a24c2f" : "#173f33"} />
            <text x={x} y={y - 10} textAnchor="middle" fontSize="11" fontWeight="700" className="fill-[#223c31]">
              {item.total_score.toFixed(1)}
            </text>
            <text x={x} y={height - 24} textAnchor="middle" fontSize="10.5" className="fill-[#4e5e55]">
              #{item.session_id}
            </text>
            <text x={x} y={height - 10} textAnchor="middle" fontSize="9.5" className="fill-[#87938b]">
              {item.evaluated_at.slice(5, 10)}
            </text>
          </g>
        );
      })}
      {series.some((item) => item.is_retest_of) && (
        <g>
          <circle cx={width - 116} cy={14} r={4} fill="#a24c2f" />
          <text x={width - 108} y={18} fontSize="10" className="fill-[#637068]">
            复测场次
          </text>
        </g>
      )}
    </svg>
  );
}

function GrowthRadarChart({ radar }: { radar: GrowthRadar }) {
  const axes = radar.active_dimensions;
  const first = radar.first;
  const latest = radar.latest;
  if (axes.length < 3 || !first || !latest) {
    return (
      <div className="rounded-xl border border-dashed border-[#173f33]/15 bg-[#f7f3ea] px-4 py-8 text-center text-xs leading-6 text-[#78847c]">
        暂无可绘制的首场/最近场维度对比数据。
      </div>
    );
  }
  const width = 440;
  const height = 380;
  const cx = width / 2;
  const cy = height / 2 + 4;
  const radius = 118;
  const count = axes.length;
  const angleFor = (index: number) => -Math.PI / 2 + (index * 2 * Math.PI) / count;
  const point = (index: number, value: number | null | undefined) => {
    const raw = typeof value === "number" ? value : 0;
    const angle = angleFor(index);
    const r = (Math.max(0, Math.min(100, raw)) / 100) * radius;
    return { x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle) };
  };
  const polygon = (snapshot: Record<string, number | null>) =>
    axes
      .map((dimension, index) => {
        const p = point(index, snapshot[dimension]);
        return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
      })
      .join(" ");
  const rings = [20, 40, 60, 80, 100];

  return (
    <div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="mx-auto h-auto w-full max-w-[440px]"
        role="img"
        aria-label="首场与最近场维度雷达叠加图"
        data-testid="growth-radar"
      >
        {rings.map((ring) => (
          <polygon
            key={ring}
            points={axes.map((_, index) => {
              const p = point(index, ring);
              return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
            }).join(" ")}
            fill={ring === 100 ? "#fbf9f4" : "none"}
            stroke="#173f33"
            strokeOpacity={ring === 100 ? 0.25 : 0.12}
            strokeWidth={1}
          />
        ))}
        {axes.map((dimension, index) => {
          const outer = point(index, 100);
          const labelPos = point(index, 120);
          const anchor = Math.abs(labelPos.x - cx) < 8 ? "middle" : labelPos.x > cx ? "start" : "end";
          return (
            <g key={dimension}>
              <line x1={cx} y1={cy} x2={outer.x} y2={outer.y} stroke="#173f33" strokeOpacity={0.14} />
              <text
                x={labelPos.x}
                y={labelPos.y + 4}
                textAnchor={anchor}
                fontSize="11.5"
                fontWeight="600"
                className="fill-[#4e5e55]"
              >
                {dimension}
              </text>
            </g>
          );
        })}
        <polygon
          points={polygon(first.values)}
          fill="#a24c2f"
          fillOpacity={0.1}
          stroke="#a24c2f"
          strokeWidth={1.6}
          strokeDasharray="5 4"
          data-testid="growth-radar-first"
        />
        <polygon
          points={polygon(latest.values)}
          fill="#173f33"
          fillOpacity={0.18}
          stroke="#173f33"
          strokeWidth={2}
          data-testid="growth-radar-latest"
        />
        {axes.map((dimension, index) => {
          const p = point(index, latest.values[dimension]);
          return <circle key={`dot-${dimension}`} cx={p.x} cy={p.y} r={3.2} fill="#173f33" />;
        })}
      </svg>
      <div className="mt-2 flex flex-wrap items-center justify-center gap-5 text-[11px] text-[#637068]">
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#a24c2f]" />
          {first.label} #{first.session_id}（总分 {first.total_score.toFixed(1)}）
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#173f33]" />
          {latest.label} #{latest.session_id}（总分 {latest.total_score.toFixed(1)}）
        </span>
      </div>
      {axes.length < radar.labels.length && (
        <p className="mt-2 text-center text-[11px] leading-5 text-[#87938b]">
          首场或最近场为文字作答（无语音数据），表达 3 维未绘制；当前绘制 {axes.length} 维。
        </p>
      )}
    </div>
  );
}

export default function FeedbackPage() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [checkedAuth, setCheckedAuth] = useState(false);
  const [loading, setLoading] = useState(true);
  const [user, setUser] = useState<User | null>(null);
  const [positions, setPositions] = useState<Position[]>([]);
  const [positionId, setPositionId] = useState<number | null>(null);
  const [sessions, setSessions] = useState<SessionRecord[]>([]);
  const [diagnosis, setDiagnosis] = useState<DiagnosisResponse | null>(null);
  const [diagnosisError, setDiagnosisError] = useState<string | null>(null);
  const [recommendations, setRecommendations] = useState<RecommendationsResponse | null>(null);
  const [recError, setRecError] = useState<string | null>(null);
  const [plan, setPlan] = useState<PlanResponse | null>(null);
  const [planMessage, setPlanMessage] = useState<string | null>(null);
  const [growth, setGrowth] = useState<GrowthResponse | null>(null);
  const [growthError, setGrowthError] = useState<string | null>(null);
  const [feedbackLoading, setFeedbackLoading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [creatingPlan, setCreatingPlan] = useState(false);
  const [taskBusyId, setTaskBusyId] = useState<number | null>(null);
  const [retestPre, setRetestPre] = useState<number | null>(null);
  const [retestBusy, setRetestBusy] = useState(false);
  const [retestError, setRetestError] = useState<string | null>(null);

  useEffect(() => {
    const storedToken = getStoredToken();
    if (!storedToken) {
      setCheckedAuth(true);
      setLoading(false);
      return;
    }
    setToken(storedToken);
    let cancelled = false;
    Promise.all([api.me(storedToken), api.positions(storedToken), api.mySessions(storedToken)])
      .then(([me, positionList, sessionList]) => {
        if (cancelled) return;
        setUser(me);
        setPositions(positionList);
        setSessions(sessionList.items);
        const params = new URLSearchParams(window.location.search);
        const fromQuery = Number(params.get("position_id"));
        const candidate =
          positionList.find((item) => item.id === fromQuery) ??
          positionList.find((item) => item.id === me.target_position_id) ??
          positionList[0];
        setPositionId(candidate?.id ?? null);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
        } else {
          setDiagnosisError(err instanceof ApiError ? err.message : "加载闭环反馈失败");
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

  useEffect(() => {
    if (!token || !positionId) return;
    setDiagnosis(null);
    setDiagnosisError(null);
    setRecommendations(null);
    setRecError(null);
    setPlan(null);
    setPlanMessage(null);
    setGrowth(null);
    setGrowthError(null);
    setActionError(null);
    setRetestError(null);
    setRetestPre(null);
    let cancelled = false;
    setFeedbackLoading(true);
    Promise.allSettled([
      api.feedbackDiagnosis(token, positionId),
      api.feedbackRecommendations(token, positionId),
      api.feedbackPlan(token, positionId),
      api.feedbackGrowth(token, positionId),
    ])
      .then(([diagRes, recRes, planRes, growthRes]) => {
        if (cancelled) return;
        if (diagRes.status === "fulfilled") setDiagnosis(diagRes.value);
        else {
          const err = diagRes.reason;
          if (err instanceof ApiError && err.status === 401) {
            clearStoredToken();
            setToken(null);
          } else setDiagnosisError(err instanceof ApiError ? err.message : "加载短板诊断失败");
        }
        if (recRes.status === "fulfilled") setRecommendations(recRes.value);
        else setRecError(recRes.reason instanceof ApiError ? recRes.reason.message : "加载资源推荐失败");
        if (planRes.status === "fulfilled") setPlan(planRes.value);
        else if (planRes.reason instanceof ApiError && planRes.reason.code === "PLAN_NOT_FOUND")
          setPlanMessage(planRes.reason.message);
        else setPlanMessage(planRes.reason instanceof ApiError ? planRes.reason.message : "加载练习计划失败");
        if (growthRes.status === "fulfilled") setGrowth(growthRes.value);
        else setGrowthError(growthRes.reason instanceof ApiError ? growthRes.reason.message : "加载成长曲线失败");
      })
      .finally(() => {
        if (!cancelled) setFeedbackLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token, positionId]);

  useEffect(() => {
    if (!growth || growth.series.length === 0) {
      setRetestPre(null);
      return;
    }
    setRetestPre((previous) =>
      previous && growth.series.some((item) => item.session_id === previous)
        ? previous
        : growth.series[growth.series.length - 1].session_id,
    );
  }, [growth]);

  const selectedPosition = positions.find((item) => item.id === positionId) ?? null;
  const groupedTasks = useMemo(() => {
    if (!plan) return [];
    const map = new Map<string, PlanTask[]>();
    for (const task of plan.tasks) {
      const list = map.get(task.due_date) ?? [];
      list.push(task);
      map.set(task.due_date, list);
    }
    return Array.from(map.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [plan]);
  const retestSessions = useMemo(
    () =>
      sessions
        .filter((item) => item.position_id === positionId && item.is_retest_of !== null)
        .sort((a, b) => b.id - a.id),
    [sessions, positionId],
  );

  async function handleCreatePlan() {
    if (!token || !positionId || creatingPlan) return;
    setCreatingPlan(true);
    setActionError(null);
    try {
      const data = await api.createFeedbackPlan(token, positionId);
      setPlan(data);
      setPlanMessage(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setActionError(err instanceof ApiError ? err.message : "生成练习计划失败");
      }
    } finally {
      setCreatingPlan(false);
    }
  }

  async function handleRegeneratePlan() {
    if (!token || !positionId || creatingPlan) return;
    if (
      !window.confirm(
        "确定要重新生成本周练习计划吗？现有计划任务与完成进度将被新计划替换。",
      )
    ) {
      return;
    }
    setCreatingPlan(true);
    setActionError(null);
    try {
      const data = await api.createFeedbackPlan(token, positionId, true);
      setPlan(data);
      setPlanMessage(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setActionError(err instanceof ApiError ? err.message : "重新生成练习计划失败");
      }
    } finally {
      setCreatingPlan(false);
    }
  }

  async function handleToggleTask(task: PlanTask) {
    if (!token || !positionId || taskBusyId !== null) return;
    setTaskBusyId(task.id);
    setActionError(null);
    try {
      await api.updatePlanTask(token, task.id, !task.done);
      const refreshed = await api.feedbackPlan(token, positionId);
      setPlan(refreshed);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setActionError(err instanceof ApiError ? err.message : "更新任务状态失败");
      }
    } finally {
      setTaskBusyId(null);
    }
  }

  async function handleStartRetest() {
    if (!token || !retestPre || retestBusy) return;
    setRetestBusy(true);
    setRetestError(null);
    try {
      const result = await api.createRetest(token, retestPre);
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
        正在加载闭环反馈…
      </div>,
    );
  }

  if (!token) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">登录后查看闭环反馈</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          短板诊断、资源推荐、练习计划、成长曲线与复测对比仅对本人账号开放。
        </p>
        <Link href="/login" className="mt-6 inline-flex rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee]">
          前往登录
        </Link>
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
              CLOSED-LOOP FEEDBACK
            </div>
            <h1 className="mt-3 font-display text-3xl text-[#17231e] sm:text-4xl">
              {selectedPosition ? `${selectedPosition.name} · 闭环反馈` : "闭环反馈"}
            </h1>
            <p className="mt-3 text-sm leading-7 text-[#637068]">
              {user ? `${user.name} · ` : ""}
              短板诊断、资源推荐、一周练习计划、成长曲线与复测对比均基于本人真实评估记录聚合。
            </p>
          </div>
          <label className="text-xs text-[#637068]">
            <span className="mb-1.5 block font-medium">目标岗位</span>
            <select
              value={positionId ?? ""}
              onChange={(event) => setPositionId(Number(event.target.value) || null)}
              className="min-w-[220px] rounded-sm border border-[#173f33]/20 bg-[#fdfbf7] px-3 py-2 text-sm text-[#223c31]"
            >
              {positions.map((position) => (
                <option key={position.id} value={position.id}>
                  {position.name}
                </option>
              ))}
            </select>
          </label>
        </div>
        {feedbackLoading && (
          <p className="mt-4 text-xs text-[#87938b]">正在聚合最近场次的评估数据…</p>
        )}
      </section>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.05fr_0.95fr]">
        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-2xl text-[#17231e]">短板诊断</h2>
            {diagnosis && (
              <span className="text-[11px] text-[#87938b]">
                依据场次{" "}
                {diagnosis.based_on_sessions.map((sid) => (
                  <Link key={sid} href={`/interview/${sid}/report`} className="mx-0.5 font-medium text-[#23604d] hover:underline">
                    #{sid}
                  </Link>
                ))}
                · {formatDate(diagnosis.generated_at)}
              </span>
            )}
          </div>
          {diagnosisError ? (
            <div className="mt-4 rounded-xl border border-[#a24c2f]/25 bg-[#f8ece5] px-4 py-4 text-sm leading-7 text-[#7d4b3d]" data-testid="diagnosis-insufficient">
              <p className="font-semibold">暂不能生成短板诊断</p>
              <p className="mt-1">{diagnosisError}</p>
              <Link href="/interview" className="mt-3 inline-flex rounded-sm bg-[#173f33] px-4 py-2 text-xs font-medium text-[#f8f5ee]">
                去完成模拟面试
              </Link>
            </div>
          ) : diagnosis ? (
            <>
              <p className="mt-2 text-xs leading-6 text-[#637068]">{diagnosis.note}</p>
              <p className="mt-1 text-[11px] text-[#87938b]">
                诊断样本量：依据 {diagnosis.based_on_sessions.length} 场已评估面试
                {(() => {
                  const turns = diagnosis.weak_skill_nodes.reduce(
                    (sum, node) => sum + (node.sample_turns ?? node.turn_count ?? 0),
                    0,
                  );
                  return turns > 0 ? ` · 短板节点合计样本 ${turns} 轮` : "";
                })()}
                ；样本较少时结论仅供参考。
              </p>
              <div className="mt-4">
                <p className="text-xs font-semibold text-[#33473d]">失分率前 3 技能节点</p>
                <div className="mt-2 space-y-2.5">
                  {diagnosis.weak_skill_nodes.map((node, index) => (
                    <div key={node.skill_node_id} className="rounded-xl bg-[#f7f3ea] px-4 py-3" data-testid={`weak-node-${node.skill_node_id}`}>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-sm font-semibold text-[#223c31]">
                          <span className="mr-2 font-mono text-xs text-[#a24c2f]">TOP{index + 1}</span>
                          {node.skill_node_name}
                          {node.parent_name && (
                            <span className="ml-2 rounded-full bg-[#ece8dd] px-2 py-0.5 text-[10px] font-normal text-[#637068]">
                              {node.parent_name}
                            </span>
                          )}
                        </p>
                        <p className="font-mono text-sm font-semibold text-[#8f3523]">
                          失分率 {node.loss_rate.toFixed(1)}%
                        </p>
                      </div>
                      <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[#ece8dd]">
                        <div className="h-full rounded-full bg-[#a24c2f]" style={{ width: `${Math.max(0, Math.min(100, node.loss_rate))}%` }} />
                      </div>
                      <p className="mt-1.5 text-[11px] text-[#78847c]">
                        节点均分 {node.avg_score.toFixed(1)} · 已评轮次 {node.turn_count} · 涉及题目 {node.question_count} · 场次{" "}
                        {node.sessions.map((sid) => `#${sid}`).join("、")}
                        {sampleLabel(node.sample_turns, node.sample_sessions) &&
                          ` · ${sampleLabel(node.sample_turns, node.sample_sessions)}`}
                      </p>
                    </div>
                  ))}
                  {diagnosis.weak_skill_nodes.length === 0 && (
                    <p className="rounded-xl bg-[#f3eee3] px-4 py-3 text-xs text-[#637068]">近 2 场没有可归因到技能节点的内容评分。</p>
                  )}
                </div>
              </div>
              <div className="mt-4">
                <p className="text-xs font-semibold text-[#33473d]">低于均值的短板维度</p>
                <div className="mt-2 grid gap-2 sm:grid-cols-2">
                  {diagnosis.weak_dimensions.map((dim) => (
                    <div key={dim.dimension} className="rounded-xl border border-[#a24c2f]/20 bg-[#fbf4ef] px-4 py-3">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-[#223c31]">{dim.dimension}</span>
                        <span className="font-mono text-[#8f3523]">{formatDelta(dim.gap)}</span>
                      </div>
                      <p className="mt-1 text-[11px] text-[#78847c]">
                        均分 {dim.avg_score.toFixed(1)} · 本人总均值 {dim.overall_mean.toFixed(1)}
                        {dim.peer_avg !== null ? ` · 同岗位均值 ${dim.peer_avg.toFixed(1)}` : ""}
                        {sampleLabel(dim.sample_turns, dim.sample_sessions) &&
                          ` · ${sampleLabel(dim.sample_turns, dim.sample_sessions)}`}
                      </p>
                    </div>
                  ))}
                  {diagnosis.weak_dimensions.length === 0 && (
                    <p className="rounded-xl bg-[#f3eee3] px-4 py-3 text-xs text-[#637068]">各维度均衡，暂无低于均值的维度。</p>
                  )}
                </div>
              </div>
              <div className="mt-4">
                <p className="text-xs font-semibold text-[#33473d]">各维度均分（近 {diagnosis.based_on_sessions.length} 场）</p>
                <div className="mt-2 space-y-2">
                  {diagnosis.dimension_averages.map((dim) => (
                    <div key={dim.dimension} className="flex items-center justify-between text-xs">
                      <span className="w-24 shrink-0 text-[#4e5e55]">{dim.dimension}</span>
                      <div className="mx-2 h-2 flex-1 overflow-hidden rounded-full bg-[#ece8dd]">
                        <div
                          className={`h-full rounded-full ${dim.below_mean ? "bg-[#a24c2f]" : "bg-[#173f33]"}`}
                          style={{ width: `${Math.max(0, Math.min(100, dim.avg_score))}%` }}
                        />
                      </div>
                      <span className="w-40 shrink-0 text-right font-mono text-[#33473d]">
                        {dim.avg_score.toFixed(1)}
                        {dim.peer_avg !== null && ` / 均值 ${dim.peer_avg.toFixed(1)}`}
                        {sampleLabel(dim.sample_turns, dim.sample_sessions) && (
                          <span className="block text-[10px] text-[#87938b]">
                            {sampleLabel(dim.sample_turns, dim.sample_sessions)}
                          </span>
                        )}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <p className="mt-4 text-sm text-[#78847c]">{feedbackLoading ? "正在聚合…" : "暂无可展示的诊断。"}</p>
          )}
        </section>

        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">资源推荐</h2>
          {recError ? (
            <p className="mt-4 rounded-xl bg-[#f8ece5] px-4 py-3 text-sm leading-7 text-[#7d4b3d]">{recError}</p>
          ) : recommendations ? (
            <>
              <p className="mt-2 text-xs leading-6 text-[#637068]">{recommendations.note}</p>
              <div className="mt-4 space-y-3">
                {recommendations.recommendations.map((group) => (
                  <div key={group.skill_node_id} className="rounded-xl border border-[#173f33]/10 bg-[#f7f3ea] p-4" data-testid={`recommendation-${group.skill_node_id}`}>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-[#223c31]">{group.skill_node_name}</p>
                      <span className="rounded-full bg-[#f4ddd5] px-2.5 py-0.5 text-[11px] font-medium text-[#95402e]">
                        近 {recommendations.based_on_sessions.length} 场失分率 {group.loss_rate.toFixed(1)}%
                        {sampleLabel(group.sample_turns, group.sample_sessions) &&
                          ` · ${sampleLabel(group.sample_turns, group.sample_sessions)}`}
                      </span>
                    </div>
                    <div className="mt-3 space-y-2.5">
                      {group.resources.map((resource) => (
                        <div key={resource.resource_id} className="rounded-lg bg-[#fdfbf7] border border-[#173f33]/8 px-3.5 py-3">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="rounded-full bg-[#173f33] px-2 py-0.5 text-[10px] text-[#f8f5ee]">{resource.type}</span>
                            <span className="text-sm font-semibold text-[#223c31]">{resource.title}</span>
                          </div>
                          {resource.content && (
                            <p className="mt-1.5 text-xs leading-6 text-[#526158]">{resource.content}</p>
                          )}
                          <p className="mt-2 rounded-sm bg-[#f3eee3] px-3 py-2 text-xs leading-6 text-[#7d4b3d]" data-testid="recommendation-reason">
                            推荐理由：{resource.reason}
                          </p>
                          {resource.url && (
                            <a href={resource.url} target="_blank" rel="noreferrer" className="mt-2 inline-flex text-xs font-medium text-[#23604d] hover:underline">
                              打开资源 ↗
                            </a>
                          )}
                        </div>
                      ))}
                      {group.resources.length === 0 && (
                        <p className="text-xs text-[#87938b]">该节点暂未匹配到资源池条目。</p>
                      )}
                    </div>
                  </div>
                ))}
                {recommendations.recommendations.length === 0 && (
                  <p className="text-sm text-[#78847c]">暂无短板节点推荐。</p>
                )}
              </div>
            </>
          ) : (
            <p className="mt-4 text-sm text-[#78847c]">{feedbackLoading ? "正在匹配资源…" : "完成至少 2 场已评估面试后可查看推荐。"}</p>
          )}
        </section>
      </div>

      <section className="mt-6 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl text-[#17231e]">一周练习计划</h2>
            {plan && (
              <p className="mt-1 text-xs text-[#637068]">
                周期 {formatDay(plan.week_start)} ～ {formatDay(plan.week_end)} · 已完成 {plan.summary.done_count}/{plan.summary.total} · 逾期{" "}
                {plan.summary.overdue_count} 项
              </p>
            )}
          </div>
          {plan ? (
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={handleRegeneratePlan}
                disabled={creatingPlan}
                className="rounded-sm border border-[#173f33]/25 bg-[#fdfbf7] px-4 py-2 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/45 disabled:opacity-60"
              >
                {creatingPlan ? "正在重新生成…" : "重新生成周计划"}
              </button>
              <span className="font-mono text-sm font-semibold text-[#23604d]">{plan.summary.progress_percent.toFixed(1)}%</span>
              <div className="h-2 w-32 overflow-hidden rounded-full bg-[#ece8dd]">
                <div className="h-full rounded-full bg-[#173f33]" style={{ width: `${plan.summary.progress_percent}%` }} />
              </div>
            </div>
          ) : (
            <button
              type="button"
              onClick={handleCreatePlan}
              disabled={creatingPlan || !diagnosis}
              className="rounded-sm bg-[#173f33] px-5 py-2.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {creatingPlan ? "正在生成练习计划…" : "生成本周练习计划"}
            </button>
          )}
        </div>
        {actionError && (
          <p role="alert" className="mt-3 text-sm text-[#8f3523]">
            {actionError}
          </p>
        )}
        {!plan ? (
          <p className="mt-4 rounded-xl bg-[#f3eee3] px-4 py-3 text-sm leading-7 text-[#637068]">
            {planMessage ?? (diagnosis ? "点击右上角按钮生成一周任务（每天 1–2 项，绑定短板节点与资源）。" : "需先完成至少 2 场已评估面试并生成短板诊断后，才能生成一周练习计划。")}
          </p>
        ) : (
          <div className="mt-5 grid gap-3 lg:grid-cols-7">
            {groupedTasks.map(([dueDate, tasks], dayIndex) => (
              <div key={dueDate} className="rounded-xl bg-[#f7f3ea] p-3" data-testid={`plan-day-${dueDate}`}>
                <p className="text-xs font-semibold text-[#33473d]">
                  第 {dayIndex + 1} 天 · {formatDay(dueDate)}
                </p>
                <div className="mt-2 space-y-2">
                  {tasks.map((task) => (
                    <label
                      key={task.id}
                      className={`flex cursor-pointer gap-2 rounded-lg border px-2.5 py-2 text-xs leading-5 transition ${
                        task.done
                          ? "border-[#173f33]/10 bg-[#eaf1ea] text-[#637068]"
                          : task.is_overdue
                            ? "border-[#a24c2f]/25 bg-[#fbf1eb] text-[#4e5e55]"
                            : "border-[#173f33]/10 bg-[#fdfbf7] text-[#4e5e55]"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={task.done}
                        disabled={taskBusyId === task.id}
                        onChange={() => handleToggleTask(task)}
                        className="mt-1 accent-[#173f33]"
                      />
                      <span>
                        <span className={`block ${task.done ? "line-through" : "font-medium"}`}>{task.title}</span>
                        <span className="mt-1 flex flex-wrap gap-1 text-[10px] text-[#87938b]">
                          <span className="rounded-full bg-[#ece8dd] px-1.5 py-0.5">{task.skill_node_name}</span>
                          {task.resource_title && (
                            <span className="rounded-full bg-[#e4e6f2] px-1.5 py-0.5 text-[#3e4a78]">资源：{task.resource_title}</span>
                          )}
                          {task.is_overdue && (
                            <span className="rounded-full bg-[#f4ddd5] px-1.5 py-0.5 text-[#95402e]">逾期 {task.overdue_days} 天</span>
                          )}
                        </span>
                      </span>
                    </label>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">成长曲线</h2>
          {growthError ? (
            <p className="mt-4 text-sm text-[#8f3523]">{growthError}</p>
          ) : growth ? (
            <>
              <p className="mt-2 text-xs leading-6 text-[#637068]">{growth.note}</p>
              {growth.series.length === 0 ? (
                <p className="mt-4 rounded-xl bg-[#f3eee3] px-4 py-4 text-sm text-[#637068]">
                  暂无已评估场次。完成一场模拟面试并生成评估报告后，这里会显示总分折线与首场/最近场雷达对比。
                </p>
              ) : (
                <>
                  <div className="mt-3 rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] p-3">
                    <p className="px-1 text-xs font-semibold text-[#33473d]">历次综合总分折线</p>
                    <GrowthLineChart series={growth.series} />
                  </div>
                  <div className="mt-3 grid gap-3 sm:grid-cols-[1fr_auto] sm:items-center">
                    <div className="space-y-1.5">
                      {growth.series.map((item) => (
                        <Link
                          key={item.session_id}
                          href={`/interview/${item.session_id}/report`}
                          className="flex items-center justify-between rounded-lg bg-[#f7f3ea] px-3 py-2 text-xs hover:bg-[#f1ebdd]"
                        >
                          <span className="text-[#4e5e55]">
                            #{item.session_id} · {item.mode === "voice" ? "语音" : "文字"} · {item.evaluated_at.slice(0, 10)}
                            {item.is_retest_of ? ` · 复测（前测 #${item.is_retest_of}）` : ""}
                          </span>
                          <span className="font-mono font-semibold text-[#223c31]">
                            {item.total_score.toFixed(1)} · {item.grade}
                          </span>
                        </Link>
                      ))}
                    </div>
                  </div>
                  <div className="mt-4 rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] p-3">
                    <p className="px-1 text-xs font-semibold text-[#33473d]">首场 vs 最近场维度雷达叠加</p>
                    <GrowthRadarChart radar={growth.radar} />
                  </div>
                </>
              )}
            </>
          ) : (
            <p className="mt-4 text-sm text-[#78847c]">{feedbackLoading ? "正在加载成长曲线…" : "暂无成长数据。"}</p>
          )}
        </section>

        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">复测与对比</h2>
          <p className="mt-2 text-xs leading-6 text-[#637068]">
            选择一场已评估面试作为前测，系统按“同岗位、同难度档、同题量、同作答模式”创建复测场，题目优先匹配同技能节点同难度的不同题。
          </p>
          <div className="mt-4 flex flex-wrap items-end gap-3">
            <label className="text-xs text-[#637068]">
              <span className="mb-1.5 block font-medium">前测场次（已评估）</span>
              <select
                value={retestPre ?? ""}
                onChange={(event) => setRetestPre(Number(event.target.value) || null)}
                disabled={!growth || growth.series.length === 0}
                className="min-w-[240px] rounded-sm border border-[#173f33]/20 bg-[#fdfbf7] px-3 py-2 text-sm text-[#223c31] disabled:opacity-60"
              >
                {(!growth || growth.series.length === 0) && <option value="">暂无可选已评估场次</option>}
                {growth?.series.map((item) => (
                  <option key={item.session_id} value={item.session_id}>
                    #{item.session_id} · {item.mode === "voice" ? "语音" : "文字"} · 总分 {item.total_score.toFixed(1)} · {item.evaluated_at.slice(0, 10)}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              onClick={handleStartRetest}
              disabled={!retestPre || retestBusy}
              className="rounded-sm bg-[#173f33] px-5 py-2.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {retestBusy ? "正在创建复测场…" : "开始复测"}
            </button>
          </div>
          {retestError && (
            <p role="alert" className="mt-3 text-sm text-[#8f3523]">
              {retestError}
            </p>
          )}
          <div className="mt-5">
            <p className="text-xs font-semibold text-[#33473d]">本岗位复测记录</p>
            {retestSessions.length === 0 ? (
              <p className="mt-2 rounded-xl bg-[#f3eee3] px-4 py-3 text-xs leading-6 text-[#637068]">
                暂无复测记录。完成前测评估后点击“开始复测”即可创建平行复测场。
              </p>
            ) : (
              <div className="mt-2 space-y-2">
                {retestSessions.map((item) => (
                  <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[#f7f3ea] px-4 py-3 text-xs">
                    <span className="text-[#4e5e55]">
                      复测场 #{item.id}（前测 #{item.is_retest_of}）·{" "}
                      {item.status === "evaluated"
                        ? "已评估"
                        : item.status === "completed"
                          ? "已完成待评估"
                          : "进行中"}
                    </span>
                    {item.status === "evaluated" ? (
                      <Link
                        href={`/feedback/retest?pre=${item.is_retest_of}&post=${item.id}`}
                        className="font-medium text-[#23604d] hover:underline"
                      >
                        查看复测对比 →
                      </Link>
                    ) : (
                      <Link href={`/interview/${item.id}`} className="font-medium text-[#23604d] hover:underline">
                        {item.status === "completed" ? "前往生成评估 →" : "继续复测 →"}
                      </Link>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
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
