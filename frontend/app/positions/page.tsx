"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import {
  api,
  ApiError,
  CompetencyDimension,
  KnowledgeSearchResponse,
  Position,
  PositionOverview,
  SkillTreeNode,
  SkillTree,
} from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const QUESTION_LABELS: Record<string, string> = {
  tech: "技术知识",
  project: "项目深挖",
  scenario: "场景题",
  behavior: "行为题",
};

type InterviewTemplate = {
  default_question_count?: number;
  default_duration_minutes?: number;
  category_ratios?: Record<string, number>;
  interviewer_styles?: string[];
};

function formatWeight(weight: number): string {
  return `${Number((weight * 100).toFixed(1))}%`;
}

function TreeBranch({ node, depth = 0 }: { node: SkillTreeNode; depth?: number }) {
  return (
    <li>
      <div
        className={`flex items-center gap-2.5 rounded-sm px-2 py-1.5 ${
          depth === 0 ? "bg-[#edf2ec]" : ""
        }`}
      >
        <span
          className={`h-1.5 w-1.5 shrink-0 rounded-full ${
            depth === 0 ? "bg-[#2d6a55]" : "bg-[#b6ada0]"
          }`}
        />
        <span
          className={`min-w-0 flex-1 text-sm ${
            depth === 0 ? "font-semibold text-[#1f352b]" : "text-[#3f5148]"
          }`}
        >
          {node.name}
        </span>
        <span className="shrink-0 font-mono text-[10px] text-[#87938b]">
          {formatWeight(node.weight)}
        </span>
      </div>
      {node.children.length > 0 && (
        <ul className="ml-3 mt-1.5 space-y-1 border-l border-[#173f33]/12 pl-3">
          {node.children.map((child) => (
            <TreeBranch key={child.id} node={child} depth={depth + 1} />
          ))}
        </ul>
      )}
    </li>
  );
}

export default function PositionsPage() {
  const [token, setToken] = useState<string | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [positions, setPositions] = useState<Position[]>([]);
  const [overview, setOverview] = useState<PositionOverview | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [tree, setTree] = useState<SkillTree | null>(null);
  const [competency, setCompetency] = useState<CompetencyDimension[]>([]);
  const [loadingPositions, setLoadingPositions] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchResult, setSearchResult] = useState<KnowledgeSearchResponse | null>(null);

  useEffect(() => {
    let cancelled = false;
    const storedToken = getStoredToken();

    if (!storedToken) {
      setAuthChecked(true);
      setLoadingPositions(false);
      return;
    }

    setToken(storedToken);
    Promise.all([api.positions(storedToken), api.positionOverview(storedToken)])
      .then(([list, overviewData]) => {
        if (cancelled) {
          return;
        }
        setPositions(list);
        setOverview(overviewData);
        if (list.length > 0) {
          setSelectedId(list[0].id);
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
          setError(err instanceof ApiError ? err.message : "加载岗位列表失败");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setAuthChecked(true);
          setLoadingPositions(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!token || !selectedId) {
      return;
    }
    let cancelled = false;
    setLoadingDetail(true);
    setError(null);
    setTree(null);
    setCompetency([]);
    setQuery("");
    setSearchResult(null);
    setSearchError(null);

    Promise.all([api.skillTree(token, selectedId), api.competency(token, selectedId)])
      .then(([treeData, competencyData]) => {
        if (cancelled) {
          return;
        }
        setTree(treeData);
        setCompetency(competencyData);
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
        } else {
          setError(err instanceof ApiError ? err.message : "加载岗位详情失败");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoadingDetail(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [token, selectedId]);

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !selectedId || !query.trim() || searching) {
      return;
    }

    setSearching(true);
    setSearchError(null);
    try {
      const result = await api.searchKnowledge(token, selectedId, query.trim(), 4);
      setSearchResult(result);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
        return;
      }
      setSearchError(err instanceof ApiError ? err.message : "知识检索失败");
    } finally {
      setSearching(false);
    }
  }

  const selected = positions.find((position) => position.id === selectedId) ?? null;
  const template = (selected?.interview_template ?? {}) as InterviewTemplate;
  const maxWeight = Math.max(0.01, ...competency.map((item) => item.weight));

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
              STAGE 2 · POSITION CATALOG
            </div>
            <div className="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
              <div>
                <h1 className="font-display text-4xl leading-tight text-[#17231e] sm:text-5xl">
                  岗位配置，驱动每一场面试。
                </h1>
                <p className="mt-4 max-w-2xl text-sm leading-7 text-[#637068]">
                  每个岗位由描述、技能树、7 维能力模型、四类题库、资源池与知识库共同定义。当前已配置的全部岗位汇总如下，新增岗位只需在管理端补充数据。
                </p>
              </div>
              <div className="flex flex-wrap gap-2" data-testid="position-overview-badges">
                {overview
                  ? [
                      `${overview.positions} 个岗位`,
                      `${overview.skill_nodes} 个技能节点`,
                      `${overview.questions} 道题`,
                      `${overview.knowledge_chunks} 个知识片段`,
                    ].map((item) => (
                      <span
                        key={item}
                        className="rounded-full border border-[#173f33]/12 bg-[#fbf9f4]/80 px-3 py-1.5 text-xs font-medium text-[#3d5147]"
                      >
                        {item}
                      </span>
                    ))
                  : ["正在加载真实计数…"].map((item) => (
                      <span
                        key={item}
                        className="rounded-full border border-[#173f33]/12 bg-[#fbf9f4]/80 px-3 py-1.5 text-xs font-medium text-[#3d5147]"
                      >
                        {item}
                      </span>
                    ))}
              </div>
            </div>
          </section>

          {!authChecked || loadingPositions ? (
            <div className="rounded-2xl border border-[#173f33]/10 bg-[#fbf9f4]/80 p-10 text-center text-sm text-[#637068]">
              正在加载岗位库…
            </div>
          ) : !token ? (
            <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper sm:p-12">
              <h2 className="font-display text-3xl text-[#17231e]">登录后查看岗位与知识库</h2>
              <p className="mx-auto mt-3 max-w-md text-sm leading-7 text-[#637068]">
                岗位技能树、能力模型与知识库检索接口均需登录后访问。你可以使用演示学生账号登录查看。
              </p>
              <div className="mt-6 flex flex-wrap justify-center gap-3">
                <Link
                  href="/login"
                  className="rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
                >
                  前往登录
                </Link>
                <Link
                  href="/"
                  className="rounded-sm border border-[#173f33]/20 px-6 py-3 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
                >
                  返回首页
                </Link>
              </div>
            </section>
          ) : positions.length === 0 ? (
            <section className="rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center text-sm text-[#8f3523]">
              {error ?? "岗位库暂无数据，请先执行种子导入脚本。"}
            </section>
          ) : (
            <div className="grid gap-6 lg:grid-cols-[280px_minmax(0,1fr)]">
              <aside className="space-y-3 lg:sticky lg:top-6 lg:self-start">
                <p className="px-1 text-[11px] font-semibold tracking-[0.2em] text-[#7b877f]">
                  POSITIONS · {positions.length}
                </p>
                {positions.map((position) => {
                  const active = position.id === selectedId;
                  return (
                    <button
                      key={position.id}
                      type="button"
                      onClick={() => setSelectedId(position.id)}
                      className={`w-full rounded-xl border p-4 text-left transition ${
                        active
                          ? "border-[#173f33]/35 bg-[#173f33] text-[#f8f5ee] shadow-paper"
                          : "border-[#173f33]/12 bg-[#fbf9f4]/80 text-[#223c31] hover:border-[#173f33]/30 hover:bg-[#fbf9f4]"
                      }`}
                    >
                      <span
                        className={`font-mono text-[10px] tracking-[0.14em] ${
                          active ? "text-[#bcd6c8]" : "text-[#87938b]"
                        }`}
                      >
                        {position.code}
                      </span>
                      <span className="mt-1.5 block font-display text-xl">{position.name}</span>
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
                <div className="rounded-xl border border-[#a24c2f]/20 bg-[#f8ece5] p-4 text-xs leading-6 text-[#7d4b3d]">
                  管理员可在「系统管理 → 岗位管理 / 题库管理 / 知识库管理 / 资源管理」中维护岗位、技能树、能力模型、题库、知识库与资源；仅加数据即可组卷。
                  <Link
                    href="/admin/positions"
                    className="mt-2 inline-block font-medium underline decoration-[#a24c2f]/40 underline-offset-2"
                  >
                    进入内容管理 →
                  </Link>
                </div>
              </aside>

              <div className="min-w-0 space-y-6">
                {selected && (
                  <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8">
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div>
                        <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                          POSITION OVERVIEW
                        </p>
                        <h2 className="mt-2 font-display text-3xl text-[#17231e]">
                          {selected.name}
                        </h2>
                      </div>
                      <span className="rounded-full bg-[#dce8de] px-3 py-1 text-[11px] font-medium text-[#23604d]">
                        {selected.is_active ? "启用中" : "已停用"}
                      </span>
                    </div>
                    <p className="mt-4 text-sm leading-7 text-[#526158]">{selected.description}</p>

                    <div className="mt-5 flex flex-wrap gap-2">
                      {selected.tech_stack.map((tech) => (
                        <span
                          key={tech}
                          className="rounded-full border border-[#173f33]/12 bg-[#f4f0e6] px-3 py-1 text-xs text-[#3d5147]"
                        >
                          {tech}
                        </span>
                      ))}
                    </div>

                    <div className="mt-6 grid gap-3 border-t border-[#173f33]/10 pt-5 text-xs text-[#526158] sm:grid-cols-2 lg:grid-cols-4">
                      <div className="rounded-lg bg-[#f3eee3] px-4 py-3">
                        <p className="text-[#87938b]">默认题量</p>
                        <p className="mt-1 font-display text-xl text-[#223c31]">
                          {template.default_question_count ?? 6} 题
                        </p>
                      </div>
                      <div className="rounded-lg bg-[#f3eee3] px-4 py-3">
                        <p className="text-[#87938b]">默认时长</p>
                        <p className="mt-1 font-display text-xl text-[#223c31]">
                          {template.default_duration_minutes ?? 25} 分钟
                        </p>
                      </div>
                      <div className="rounded-lg bg-[#f3eee3] px-4 py-3 sm:col-span-2">
                        <p className="text-[#87938b]">四类题配比</p>
                        <p className="mt-1 text-sm text-[#223c31]">
                          {["tech", "project", "scenario", "behavior"]
                            .filter((key) => key in (template.category_ratios ?? {}))
                            .map(
                              (key) =>
                                `${QUESTION_LABELS[key] ?? key} ${Math.round(
                                  (template.category_ratios?.[key] ?? 0) * 100,
                                )}%`,
                            )
                            .join(" / ")}
                        </p>
                      </div>
                    </div>
                  </section>
                )}

                {error && (
                  <p
                    role="alert"
                    className="rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]"
                  >
                    {error}
                  </p>
                )}

                {loadingDetail ? (
                  <div className="rounded-2xl border border-[#173f33]/10 bg-[#fbf9f4]/80 p-10 text-center text-sm text-[#637068]">
                    正在加载技能树与能力模型…
                  </div>
                ) : (
                  <div className="grid gap-6 xl:grid-cols-2">
                    <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6">
                      <div className="flex items-end justify-between gap-3">
                        <div>
                          <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                            SKILL TREE
                          </p>
                          <h2 className="mt-2 font-display text-2xl text-[#17231e]">技能树</h2>
                        </div>
                        <span className="text-xs text-[#78847c]">
                          共 {tree?.total_nodes ?? 0} 个节点
                        </span>
                      </div>
                      {tree && tree.tree.length > 0 ? (
                        <ul className="mt-5 space-y-2">
                          {tree.tree.map((node) => (
                            <TreeBranch key={node.id} node={node} />
                          ))}
                        </ul>
                      ) : (
                        <p className="mt-5 text-sm text-[#78847c]">该岗位暂无技能树节点。</p>
                      )}
                    </section>

                    <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6">
                      <div className="flex items-end justify-between gap-3">
                        <div>
                          <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                            COMPETENCY MODEL
                          </p>
                          <h2 className="mt-2 font-display text-2xl text-[#17231e]">
                            能力模型（7 维）
                          </h2>
                        </div>
                        <span className="text-xs text-[#78847c]">
                          权重合计 {formatWeight(competency.reduce((sum, item) => sum + item.weight, 0))}
                        </span>
                      </div>
                      <div className="mt-5 space-y-4">
                        {competency.map((item) => (
                          <div key={item.id}>
                            <div className="flex items-center justify-between gap-3 text-sm">
                              <span className="font-medium text-[#2a3d33]">{item.dimension}</span>
                              <span className="font-mono text-xs text-[#526158]">
                                {formatWeight(item.weight)}
                              </span>
                            </div>
                            <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-[#e7e1d5]">
                              <div
                                className="h-full rounded-full bg-[#2d6a55]"
                                style={{
                                  width: `${Math.max(6, Math.round((item.weight / maxWeight) * 100))}%`,
                                }}
                              />
                            </div>
                            <details className="group mt-1.5 text-xs text-[#78847c]">
                              <summary className="cursor-pointer list-none select-none hover:text-[#3d5147]">
                                查看 1 / 3 / 5 档行为锚点
                              </summary>
                              <div className="mt-2 space-y-1.5 rounded-lg bg-[#f3eee3] p-3 leading-6">
                                {["1", "3", "5"].map((level) => (
                                  <p key={level}>
                                    <span className="mr-1.5 font-semibold text-[#223c31]">
                                      {level} 档
                                    </span>
                                    {item.anchors[level]}
                                  </p>
                                ))}
                              </div>
                            </details>
                          </div>
                        ))}
                      </div>
                    </section>
                  </div>
                )}

                <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 sm:p-8">
                  <div className="flex flex-wrap items-end justify-between gap-3">
                    <div>
                      <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                        KNOWLEDGE RETRIEVAL
                      </p>
                      <h2 className="mt-2 font-display text-2xl text-[#17231e]">知识库检索</h2>
                    </div>
                    <span className="text-xs text-[#78847c]">
                      pgvector 余弦相似度
                      {searchResult
                        ? ` · ${searchResult.embedding_model}${searchResult.rag_semantic === false ? " · 降级：哈希检索（非语义）" : ""}`
                        : ""}
                    </span>
                  </div>

                  <form className="mt-5 flex flex-col gap-3 sm:flex-row" onSubmit={handleSearch}>
                    <input
                      className="flex-1 rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-4 py-3 text-sm text-[#17231e] outline-none transition placeholder:text-[#9a9f98] focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15"
                      id="knowledge_query"
                      name="query"
                      value={query}
                      onChange={(event) => setQuery(event.target.value)}
                      placeholder={
                        selectedId === 1
                          ? "例如：HashMap 扩容 红黑树 负载因子"
                          : "例如：Core Web Vitals LCP INP CLS"
                      }
                    />
                    <button
                      type="submit"
                      disabled={searching || !query.trim() || loadingDetail}
                      className="rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {searching ? "正在检索…" : "检索相关片段"}
                    </button>
                  </form>

                  {searchError && (
                    <p
                      role="alert"
                      className="mt-4 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]"
                    >
                      {searchError}
                    </p>
                  )}

                  {searchResult && (
                    <div className="mt-5 space-y-3">
                      <p className="rounded-lg bg-[#f3eee3] px-3.5 py-2 text-[11px] leading-5 text-[#637068]" data-testid="knowledge-rag-mode">
                        Embedding 模式：{searchResult.embedding_mode ?? "—"}（{searchResult.embedding_model}） ·
                        {searchResult.rag_mode_label ?? "—"} · 相似度阈值 {searchResult.min_similarity ?? "—"} · 过滤低于阈值候选{" "}
                        {searchResult.filtered_below_threshold ?? 0} 个
                        {searchResult.rag_semantic === false ? "（降级：哈希检索非语义，不视为语义 RAG）" : ""}
                      </p>
                      {searchResult.results.length === 0 ? (
                        <p className="rounded-xl border border-dashed border-[#173f33]/15 px-5 py-8 text-center text-sm text-[#78847c]">
                          未检索到超过相似度阈值的相关片段。请确认该岗位知识库已导入（且嵌入模型与当前 Embedding 模式匹配），并尝试更换关键词。
                        </p>
                      ) : (
                        searchResult.results.map((result) => (
                          <article
                            key={result.chunk_id}
                            className="rounded-xl border border-[#173f33]/10 bg-[#f8f4eb] p-4"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <p className="text-sm font-semibold text-[#223c31]">
                                {result.doc_title}
                                <span className="ml-2 font-normal text-xs text-[#87938b]">
                                  片段 #{result.chunk_index + 1}
                                </span>
                              </p>
                              <span className="rounded-full bg-[#dce8de] px-2.5 py-0.5 font-mono text-[11px] text-[#23604d]">
                                相似度 {result.similarity.toFixed(4)}
                              </span>
                            </div>
                            <p className="mt-2 text-xs leading-6 text-[#4e5e55]">
                              {result.content.length > 260
                                ? `${result.content.slice(0, 260)}…`
                                : result.content}
                            </p>
                            <p className="mt-2 text-[11px] text-[#989184]">来源：{result.source}</p>
                          </article>
                        ))
                      )}
                    </div>
                  )}
                </section>
              </div>
            </div>
          )}

          <footer className="mt-10 flex flex-wrap items-center justify-between gap-2 border-t border-[#173f33]/10 pt-5 text-xs text-[#78847c]">
            <span>大学生模拟面试智能评估与闭环反馈系统 · 阶段 2 岗位题库与知识库</span>
            <span className="font-mono">PostgreSQL 16 · pgvector · BGE-M3</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
