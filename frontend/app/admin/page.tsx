"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AdminNav } from "@/components/AdminNav";
import { SiteHeader } from "@/components/SiteHeader";
import {
  AdminStatsResponse,
  api,
  ApiError,
  AuditLogListResponse,
  ModelConfigItem,
  ModelConfigResponse,
  User,
} from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const PROVIDER_LABEL: Record<string, string> = {
  deepseek: "DeepSeek（开场/追问/内容评分）",
  embedding: "Embedding（知识库检索 RAG）",
  asr: "ASR（语音转写）",
};

type ConfigDraft = {
  model_name: string;
  base_url: string;
  quota: string;
  degradeText: string;
  is_active: boolean;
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
        second: "2-digit",
        hour12: false,
      });
}

function formatNumber(value: number | null | undefined, digits = 1): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—";
}

function toDraft(item: ModelConfigItem): ConfigDraft {
  return {
    model_name: item.model_name,
    base_url: item.base_url ?? "",
    quota: item.quota === null || item.quota === undefined ? "" : String(item.quota),
    degradeText: JSON.stringify(item.degrade_policy ?? {}, null, 2),
    is_active: item.is_active,
  };
}

function runtimeSummary(item: ModelConfigItem): string {
  const runtime = item.runtime ?? {};
  if (item.provider === "deepseek") {
    return `configured=${String(runtime.configured)} · model=${String(runtime.model ?? "—")} · base_url=${String(runtime.base_url || "—")} · temperature=${String(runtime.temperature ?? "—")}`;
  }
  if (item.provider === "embedding") {
    return `mode=${String(runtime.mode ?? "—")} · model_id=${String(runtime.model_id ?? "—")} · base_url=${String(runtime.base_url || "—")} · dim=${String(runtime.dim ?? "—")}`;
  }
  return `mode=${String(runtime.mode ?? "—")} · enabled=${String(runtime.enabled)} · provider=${String(runtime.provider ?? "—")} · model=${String(runtime.model ?? "—")}`;
}

export default function AdminPage() {
  const [token, setToken] = useState<string | null>(null);
  const [checkedAuth, setCheckedAuth] = useState(false);
  const [loading, setLoading] = useState(true);
  const [me, setMe] = useState<User | null>(null);
  const [pageError, setPageError] = useState<string | null>(null);

  const [stats, setStats] = useState<AdminStatsResponse | null>(null);
  const [statsError, setStatsError] = useState<string | null>(null);
  const [configs, setConfigs] = useState<ModelConfigResponse | null>(null);
  const [configError, setConfigError] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, ConfigDraft>>({});
  const [savingProvider, setSavingProvider] = useState<string | null>(null);
  const [configNotice, setConfigNotice] = useState<string | null>(null);

  const [audit, setAudit] = useState<AuditLogListResponse | null>(null);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditError, setAuditError] = useState<string | null>(null);
  const [actionFilter, setActionFilter] = useState("");
  const [auditPage, setAuditPage] = useState(1);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    const storedToken = getStoredToken();
    if (!storedToken) {
      setCheckedAuth(true);
      setLoading(false);
      return;
    }
    setToken(storedToken);
    let cancelled = false;
    api
      .me(storedToken)
      .then((profile) => {
        if (cancelled) return;
        setMe(profile);
        if (profile.role !== "admin") {
          setPageError("仅管理员账号可访问系统管理。");
          return;
        }
        return Promise.all([
          api.adminStats(storedToken),
          api.adminModelConfig(storedToken),
          api.adminAuditLogs(storedToken, { page: 1, pageSize: 20 }),
        ]).then(([statsData, configData, auditData]) => {
          if (cancelled) return;
          setStats(statsData);
          setConfigs(configData);
          setDrafts(
            Object.fromEntries(configData.items.map((item) => [item.provider, toDraft(item)])),
          );
          setAudit(auditData);
        });
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
        } else if (err instanceof ApiError && err.status === 403) {
          setPageError(err.message);
        } else {
          setPageError(err instanceof ApiError ? err.message : "加载系统管理数据失败");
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

  async function loadAudit(activeToken: string, action: string, page: number) {
    setAuditLoading(true);
    setAuditError(null);
    try {
      const data = await api.adminAuditLogs(activeToken, {
        action: action || undefined,
        page,
        pageSize: 20,
      });
      setAudit(data);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setAuditError(err instanceof ApiError ? err.message : "加载审计日志失败");
      }
    } finally {
      setAuditLoading(false);
    }
  }

  async function handleRefreshStats() {
    if (!token || refreshing) return;
    setRefreshing(true);
    setStatsError(null);
    try {
      setStats(await api.adminStats(token));
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setStatsError(err instanceof ApiError ? err.message : "刷新统计失败");
      }
    } finally {
      setRefreshing(false);
    }
  }

  async function handleSaveConfig(provider: string) {
    if (!token || !configs || savingProvider) return;
    const draft = drafts[provider];
    if (!draft) return;
    setConfigNotice(null);
    setConfigError(null);
    let degradePolicy: Record<string, unknown>;
    try {
      const parsed = JSON.parse(draft.degradeText || "{}");
      if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
        throw new Error("not object");
      }
      degradePolicy = parsed as Record<string, unknown>;
    } catch {
      setConfigError(`${provider} 的降级策略必须是合法 JSON 对象`);
      return;
    }
    let quota: number | null = null;
    if (draft.quota.trim() !== "") {
      const parsedQuota = Number(draft.quota.trim());
      if (!Number.isInteger(parsedQuota) || parsedQuota < 0) {
        setConfigError(`${provider} 的配额必须是非负整数或留空（不限）`);
        return;
      }
      quota = parsedQuota;
    }
    setSavingProvider(provider);
    try {
      const updated = await api.updateAdminModelConfig(token, {
        items: [
          {
            provider,
            model_name: draft.model_name.trim(),
            base_url: draft.base_url.trim(),
            quota,
            degrade_policy: degradePolicy,
            is_active: draft.is_active,
          },
        ],
      });
      setConfigs(updated);
      setDrafts(
        Object.fromEntries(updated.items.map((item) => [item.provider, toDraft(item)])),
      );
      setConfigNotice(`${provider} 配置已保存并写入审计日志（密钥仍只读自 .env）。`);
      setAuditPage(1);
      await loadAudit(token, actionFilter, 1);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setConfigError(err instanceof ApiError ? err.message : "保存模型配置失败");
      }
    } finally {
      setSavingProvider(null);
    }
  }

  function updateDraft(provider: string, patch: Partial<ConfigDraft>) {
    setDrafts((current) => ({
      ...current,
      [provider]: { ...current[provider], ...patch },
    }));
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
        正在加载系统管理…
      </div>,
    );
  }

  if (!token) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">登录后访问系统管理</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          系统管理页面仅管理员账号可访问，包含数据统计、模型配置与审计日志。
        </p>
        <Link href="/login" className="mt-6 inline-flex rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee]">
          前往登录
        </Link>
      </section>,
    );
  }

  if (!me || me.role !== "admin") {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">无权访问系统管理</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          {pageError ?? "仅管理员账号可访问系统管理。"}
        </p>
        <Link href="/me" className="mt-6 inline-flex rounded-sm bg-[#173f33] px-5 py-3 text-sm font-medium text-[#f8f5ee]">
          返回个人中心
        </Link>
      </section>,
    );
  }

  return shell(
    <div className="py-8 lg:py-10">
      <AdminNav />
      <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
              <span className="h-px w-9 bg-[#a24c2f]" />
              SYSTEM ADMINISTRATION
            </div>
            <h1 className="mt-3 font-display text-3xl text-[#17231e] sm:text-4xl">
              系统管理 · 统计、模型配置与审计
            </h1>
            <p className="mt-3 text-sm leading-7 text-[#637068]">
              管理员：{me.name}（{me.email}）· 统计与审计来自真实数据库聚合；密钥只从 .env 读取，不落库、不回显明文。
            </p>
          </div>
          <button
            type="button"
            onClick={handleRefreshStats}
            disabled={refreshing}
            className="rounded-sm border border-[#173f33]/20 bg-[#fdfbf7] px-4 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40 disabled:opacity-60"
          >
            {refreshing ? "正在刷新…" : "刷新统计"}
          </button>
        </div>
        {statsError && (
          <p role="alert" className="mt-3 text-sm text-[#8f3523]">
            {statsError}
          </p>
        )}
      </section>

      <section className="mt-6 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <h2 className="font-display text-2xl text-[#17231e]">数据统计</h2>
          {stats && (
            <span className="text-[11px] text-[#87938b]">生成于 {formatDate(stats.generated_at)}</span>
          )}
        </div>
        {statsError && !stats ? (
          <p className="mt-4 text-sm text-[#8f3523]">统计加载失败：{statsError}</p>
        ) : stats ? (
          <>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl bg-[#173f33] px-5 py-4 text-[#f8f5ee]">
                <p className="text-xs text-[#c5d6cb]">注册用户</p>
                <p className="mt-1 font-display text-4xl">{stats.users.total}</p>
                <p className="mt-1 text-[11px] text-[#c5d6cb]">
                  学生 {stats.users.students} · 教师 {stats.users.teachers} · 管理员 {stats.users.admins}
                </p>
              </div>
              <div className="rounded-xl bg-[#f3eee3] px-5 py-4">
                <p className="text-xs text-[#87938b]">面试场次</p>
                <p className="mt-1 font-display text-4xl text-[#223c31]">{stats.sessions.total}</p>
                <p className="mt-1 text-[11px] text-[#87938b]">
                  已评估 {stats.sessions.by_status.evaluated ?? 0} · 进行中{" "}
                  {(stats.sessions.by_status.in_progress ?? 0) + (stats.sessions.by_status.created ?? 0)} · 文字{" "}
                  {stats.sessions.by_mode.text ?? 0} / 语音 {stats.sessions.by_mode.voice ?? 0}
                </p>
              </div>
              <div className="rounded-xl bg-[#f3eee3] px-5 py-4">
                <p className="text-xs text-[#87938b]">评估报告 / 平均总分</p>
                <p className="mt-1 font-display text-4xl text-[#223c31]">{stats.reports.count}</p>
                <p className="mt-1 text-[11px] text-[#87938b]">
                  平均总分 {formatNumber(stats.reports.avg_total_score)} · 内容{" "}
                  {formatNumber(stats.reports.avg_content_score)} · 表达{" "}
                  {formatNumber(stats.reports.avg_expression_score)}
                </p>
              </div>
              <div className="rounded-xl bg-[#f3eee3] px-5 py-4">
                <p className="text-xs text-[#87938b]">闭环反馈</p>
                <p className="mt-1 font-display text-4xl text-[#223c31]">{stats.feedback.diagnosis_count}</p>
                <p className="mt-1 text-[11px] text-[#87938b]">
                  诊断 · 计划 {stats.feedback.plan_count} · 任务 {stats.feedback.task_done}/
                  {stats.feedback.task_total} 完成 · 复测 {stats.feedback.retest_count}
                </p>
              </div>
            </div>

            <div className="mt-5 grid gap-5 lg:grid-cols-[1.1fr_0.9fr]">
              <div>
                <p className="text-xs font-semibold text-[#33473d]">岗位分布与平均分</p>
                <div className="mt-2 overflow-x-auto">
                  <table className="w-full min-w-[540px] text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#173f33]/10 text-[#87938b]">
                        <th className="py-2 pr-3 font-medium">岗位</th>
                        <th className="py-2 pr-3 font-medium">场次</th>
                        <th className="py-2 pr-3 font-medium">已评估</th>
                        <th className="py-2 pr-3 font-medium">报告数</th>
                        <th className="py-2 pr-3 font-medium">平均总分</th>
                        <th className="py-2 font-medium">平均内容分</th>
                      </tr>
                    </thead>
                    <tbody>
                      {stats.positions.map((position) => (
                        <tr key={position.position_id} className="border-b border-[#173f33]/8">
                          <td className="py-2.5 pr-3 font-semibold text-[#223c31]">{position.name}</td>
                          <td className="py-2.5 pr-3 font-mono text-[#4e5e55]">{position.session_count}</td>
                          <td className="py-2.5 pr-3 font-mono text-[#4e5e55]">{position.evaluated_count}</td>
                          <td className="py-2.5 pr-3 font-mono text-[#4e5e55]">{position.report_count}</td>
                          <td className="py-2.5 pr-3 font-mono text-[#4e5e55]">{formatNumber(position.avg_total_score)}</td>
                          <td className="py-2.5 font-mono text-[#4e5e55]">{formatNumber(position.avg_content_score)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {Object.entries(stats.reports.grade_distribution).map(([grade, count]) => (
                    <div key={grade} className="rounded-lg bg-[#f7f3ea] px-3 py-2 text-xs">
                      <span className="text-[#87938b]">{grade}</span>
                      <span className="ml-2 font-mono font-semibold text-[#223c31]">{count}</span>
                    </div>
                  ))}
                </div>
                <p className="mt-4 text-[11px] leading-5 text-[#87938b]">
                  题库 {stats.knowledge.questions} 题 · 知识文档 {stats.knowledge.knowledge_docs} 篇 / 片段{" "}
                  {stats.knowledge.knowledge_chunks} · 资源 {stats.knowledge.resources} 条；难度分布：
                  {Object.entries(stats.sessions.by_difficulty)
                    .map(([key, value]) => `${key}=${value}`)
                    .join("，")}
                </p>
              </div>

              <div>
                <p className="text-xs font-semibold text-[#33473d]">
                  常见短板（基于 {stats.common_weaknesses.based_on_diagnoses ?? 0} 份诊断）
                </p>
                <div className="mt-2 grid gap-3 sm:grid-cols-2">
                  <div>
                    <p className="text-[11px] text-[#87938b]">高频短板技能节点</p>
                    <ul className="mt-1.5 space-y-1.5">
                      {(stats.common_weaknesses.skill_nodes ?? []).map((node, index) => (
                        <li key={node.skill_node_id} className="rounded-lg bg-[#f7f3ea] px-3 py-2 text-xs">
                          <span className="mr-1.5 font-mono text-[#a24c2f]">#{index + 1}</span>
                          <span className="font-medium text-[#223c31]">{node.skill_node_name}</span>
                          <span className="ml-2 text-[#87938b]">
                            出现 {node.count} 次 · 平均失分率 {node.avg_loss_rate.toFixed(1)}%
                          </span>
                        </li>
                      ))}
                      {(stats.common_weaknesses.skill_nodes ?? []).length === 0 && (
                        <li className="text-xs text-[#87938b]">暂无诊断记录</li>
                      )}
                    </ul>
                  </div>
                  <div>
                    <p className="text-[11px] text-[#87938b]">高频短板维度</p>
                    <ul className="mt-1.5 space-y-1.5">
                      {(stats.common_weaknesses.dimensions ?? []).map((dim) => (
                        <li key={dim.dimension} className="rounded-lg bg-[#f7f3ea] px-3 py-2 text-xs">
                          <span className="font-medium text-[#223c31]">{dim.dimension}</span>
                          <span className="ml-2 text-[#87938b]">
                            出现 {dim.count} 次 · 平均 {dim.avg_score.toFixed(1)} 分
                          </span>
                        </li>
                      ))}
                      {(stats.common_weaknesses.dimensions ?? []).length === 0 && (
                        <li className="text-xs text-[#87938b]">暂无诊断记录</li>
                      )}
                    </ul>
                  </div>
                </div>
              </div>
            </div>
          </>
        ) : (
          <p className="mt-4 text-sm text-[#78847c]">正在加载统计…</p>
        )}
      </section>

      <section className="mt-6 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
        <h2 className="font-display text-2xl text-[#17231e]">模型配置（密钥只读 .env）</h2>
        {configs && <p className="mt-2 text-xs leading-6 text-[#637068]">{configs.note}</p>}
        {configError && (
          <p role="alert" className="mt-3 text-sm text-[#8f3523]" data-testid="config-error">
            {configError}
          </p>
        )}
        {configNotice && (
          <p role="status" className="mt-3 text-sm text-[#1f5a45]" data-testid="config-notice">
            {configNotice}
          </p>
        )}
        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          {(configs?.items ?? []).map((item) => {
            const draft = drafts[item.provider] ?? toDraft(item);
            return (
              <div key={item.provider} className="rounded-xl border border-[#173f33]/10 bg-[#f7f3ea] p-4" data-testid={`model-config-${item.provider}`}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-[#223c31]">
                      {PROVIDER_LABEL[item.provider] ?? item.provider}
                    </p>
                    <p className="mt-0.5 font-mono text-[10px] text-[#87938b]">{item.provider}</p>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[10px] font-medium ${
                      item.api_key_configured
                        ? "bg-[#dce8de] text-[#1f5a45]"
                        : "bg-[#f4ddd5] text-[#95402e]"
                    }`}
                  >
                    {item.api_key_configured ? "密钥/凭据已配置" : "未配置或降级模式"}
                  </span>
                </div>
                <p className="mt-2 rounded-lg bg-[#fdfbf7] px-3 py-2 text-[11px] leading-5 text-[#637068]">
                  密钥来源：{item.key_source}<br />
                  {item.key_note}
                </p>
                <p className="mt-2 break-all rounded-lg bg-[#eaf1ea] px-3 py-2 font-mono text-[10px] leading-5 text-[#33473d]">
                  运行时：{runtimeSummary(item)}
                </p>
                <div className="mt-3 space-y-2.5 text-xs">
                  <label className="block">
                    <span className="mb-1 block text-[11px] font-medium text-[#637068]">模型名 model_name</span>
                    <input
                      value={draft.model_name}
                      onChange={(event) => updateDraft(item.provider, { model_name: event.target.value })}
                      className="w-full rounded-sm border border-[#173f33]/20 bg-[#fdfbf7] px-2.5 py-1.5 font-mono text-xs text-[#223c31]"
                    />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-[11px] font-medium text-[#637068]">接口地址 base_url</span>
                    <input
                      value={draft.base_url}
                      onChange={(event) => updateDraft(item.provider, { base_url: event.target.value })}
                      className="w-full rounded-sm border border-[#173f33]/20 bg-[#fdfbf7] px-2.5 py-1.5 font-mono text-xs text-[#223c31]"
                    />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-[11px] font-medium text-[#637068]">配额 quota（留空为不限）</span>
                    <input
                      value={draft.quota}
                      onChange={(event) => updateDraft(item.provider, { quota: event.target.value })}
                      inputMode="numeric"
                      className="w-full rounded-sm border border-[#173f33]/20 bg-[#fdfbf7] px-2.5 py-1.5 font-mono text-xs text-[#223c31]"
                    />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-[11px] font-medium text-[#637068]">降级策略 degrade_policy（JSON）</span>
                    <textarea
                      value={draft.degradeText}
                      onChange={(event) => updateDraft(item.provider, { degradeText: event.target.value })}
                      rows={4}
                      className="w-full rounded-sm border border-[#173f33]/20 bg-[#fdfbf7] px-2.5 py-1.5 font-mono text-[11px] leading-5 text-[#223c31]"
                    />
                  </label>
                  <label className="flex items-center gap-2 text-[11px] text-[#4e5e55]">
                    <input
                      type="checkbox"
                      checked={draft.is_active}
                      onChange={(event) => updateDraft(item.provider, { is_active: event.target.checked })}
                      className="accent-[#173f33]"
                    />
                    启用登记 is_active
                  </label>
                </div>
                <button
                  type="button"
                  onClick={() => handleSaveConfig(item.provider)}
                  disabled={savingProvider === item.provider}
                  className="mt-3 w-full rounded-sm bg-[#173f33] px-4 py-2 text-xs font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:opacity-60"
                >
                  {savingProvider === item.provider ? "正在保存…" : "保存该提供方配置"}
                </button>
              </div>
            );
          })}
          {!configs && <p className="text-sm text-[#78847c]">正在加载模型配置…</p>}
        </div>
      </section>

      <section className="mt-6 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl text-[#17231e]">审计日志</h2>
            {audit && (
              <p className="mt-1 text-xs text-[#637068]">
                共 {audit.total} 条 · 第 {audit.page}/{audit.pages} 页 · 覆盖操作：{audit.available_actions.length} 类
              </p>
            )}
          </div>
          <label className="text-xs text-[#637068]">
            <span className="mb-1 block font-medium">按动作筛选</span>
            <select
              value={actionFilter}
              onChange={(event) => {
                const value = event.target.value;
                setActionFilter(value);
                setAuditPage(1);
                if (token) {
                  void loadAudit(token, value, 1);
                }
              }}
              className="min-w-[220px] rounded-sm border border-[#173f33]/20 bg-[#fdfbf7] px-3 py-2 text-sm text-[#223c31]"
            >
              <option value="">全部动作</option>
              {(audit?.available_actions ?? []).map((action) => (
                <option key={action} value={action}>
                  {action}
                </option>
              ))}
            </select>
          </label>
        </div>
        {auditError && (
          <p role="alert" className="mt-3 text-sm text-[#8f3523]">
            {auditError}
          </p>
        )}
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[820px] text-left text-xs">
            <thead>
              <tr className="border-b border-[#173f33]/10 text-[#87938b]">
                <th className="py-2 pr-3 font-medium">ID</th>
                <th className="py-2 pr-3 font-medium">时间</th>
                <th className="py-2 pr-3 font-medium">操作者</th>
                <th className="py-2 pr-3 font-medium">动作</th>
                <th className="py-2 font-medium">详情（JSON）</th>
              </tr>
            </thead>
            <tbody>
              {(audit?.items ?? []).map((item) => (
                <tr key={item.id} className="border-b border-[#173f33]/8 align-top" data-testid={`audit-row-${item.id}`}>
                  <td className="py-2.5 pr-3 font-mono text-[#87938b]">#{item.id}</td>
                  <td className="py-2.5 pr-3 font-mono text-[#4e5e55]">{formatDate(item.created_at)}</td>
                  <td className="py-2.5 pr-3 text-[#4e5e55]">
                    {item.actor_name ?? (item.user_id ? `用户 #${item.user_id}` : "系统")}
                    {item.actor_role && (
                      <span className="ml-1 rounded-full bg-[#ece8dd] px-1.5 py-0.5 text-[10px] text-[#637068]">
                        {item.actor_role}
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 pr-3">
                    <span className="rounded-full bg-[#173f33] px-2 py-0.5 font-mono text-[10px] text-[#f8f5ee]">
                      {item.action}
                    </span>
                  </td>
                  <td className="max-w-[420px] py-2.5">
                    <details>
                      <summary className="cursor-pointer truncate font-mono text-[10.5px] text-[#637068]">
                        {JSON.stringify(item.detail).slice(0, 110)}
                        {JSON.stringify(item.detail).length > 110 ? "…" : ""}
                      </summary>
                      <pre className="mt-1.5 max-h-56 overflow-auto rounded-lg bg-[#f3eee3] p-2.5 font-mono text-[10px] leading-5 text-[#4e5e55]">
                        {JSON.stringify(item.detail, null, 2)}
                      </pre>
                    </details>
                  </td>
                </tr>
              ))}
              {(audit?.items ?? []).length === 0 && (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-[#87938b]">
                    {auditLoading ? "正在加载审计日志…" : "没有符合条件的审计日志"}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        {audit && (
          <div className="mt-4 flex items-center justify-between text-xs text-[#637068]">
            <button
              type="button"
              disabled={audit.page <= 1 || auditLoading}
              onClick={() => {
                const next = Math.max(1, auditPage - 1);
                setAuditPage(next);
                if (token) void loadAudit(token, actionFilter, next);
              }}
              className="rounded-sm border border-[#173f33]/20 px-4 py-2 font-medium text-[#33473d] disabled:opacity-40"
            >
              上一页
            </button>
            <span className="font-mono">
              第 {audit.page} / {audit.pages} 页
            </span>
            <button
              type="button"
              disabled={audit.page >= audit.pages || auditLoading}
              onClick={() => {
                const next = auditPage + 1;
                setAuditPage(next);
                if (token) void loadAudit(token, actionFilter, next);
              }}
              className="rounded-sm border border-[#173f33]/20 px-4 py-2 font-medium text-[#33473d] disabled:opacity-40"
            >
              下一页
            </button>
          </div>
        )}
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">数据库备份</h2>
          <p className="mt-2 text-xs leading-6 text-[#637068]">
            备份脚本使用 `pg_dump --no-owner --no-privileges | gzip` 导出 PostgreSQL 全库到
            `backups/`（已加入 .gitignore，严禁提交备份文件或 .env）。音频文件位于私有卷
            `audio_data`，需由运维单独加密备份。
          </p>
          <pre className="mt-3 overflow-x-auto rounded-lg bg-[#173f33] px-4 py-3 font-mono text-[11px] leading-6 text-[#f8f5ee]">
{`./scripts/backup_db.sh
# 恢复示例（空库或确认覆盖前执行）：
gunzip -c backups/mock_interview-YYYYMMDD-HHMMSS.sql.gz | \\
  docker compose exec -T db psql -U postgres -d mock_interview`}
          </pre>
        </div>
        <div className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">数据删除与降级安全</h2>
          <ul className="mt-3 space-y-2.5 text-xs leading-6 text-[#4e5e55]">
            <li>· 学生可在个人中心使用「删除我的面试数据」：删除本人全部面试会话、问答、评估、报告、诊断、练习计划，并同步删除私有卷中的加密音频文件；账号资料与审计日志保留。</li>
            <li>· 降级链：DeepSeek 未配置或调用失败 → 模板话术 + 规则追问 + 规则内容评分（重试 1 次后降级）；ASR 关闭或异常 → 自动切换文字作答且不保存音频；Embedding 检索失败 → 跳过 RAG、仅按参考要点评分并在报告标注。</li>
            <li>· 所有降级事件写入会话 `degraded_events` 字段并在会话、回放、报告页面明示；关键降级写入 `audit_logs`。</li>
            <li>· 教师仅可查看本班聚合人数（不含姓名、学号与个人音频）；管理员可查看任意用户资料与管理内容/配置/审计日志。</li>
          </ul>
        </div>
      </section>

      <footer className="mt-10 flex flex-wrap items-center justify-between gap-3 border-t border-[#173f33]/10 pt-5 text-xs text-[#87938b]">
        <span>大学生模拟面试智能评估与闭环反馈系统 · 阶段 8 测试与答辩准备</span>
        <Link href="/me" className="font-medium text-[#526158] hover:text-[#173f33]">
          返回个人中心
        </Link>
      </footer>
    </div>,
  );
}
