"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";

import { AdminShell } from "@/components/AdminShell";
import {
  api,
  ApiError,
  CompetencyDimension,
  Position,
  SkillTree,
  SkillTreeNode,
} from "@/lib/api";

const inputClass =
  "mt-1 w-full rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-3 py-2 text-sm text-[#17231e] outline-none focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15";
const primaryButton =
  "rounded-sm bg-[#173f33] px-4 py-2 text-xs font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60";
const secondaryButton =
  "rounded-sm border border-[#173f33]/20 px-3 py-1.5 text-xs font-medium text-[#33473d] transition hover:border-[#173f33]/40 disabled:opacity-50";

const DEFAULT_TEMPLATE = {
  default_question_count: 6,
  default_duration_minutes: 25,
  category_ratios: { tech: 0.4, project: 0.3, scenario: 0.2, behavior: 0.1 },
  interviewer_styles: ["温和", "严格", "专业"],
  stages: [],
};

const STANDARD_COMPETENCIES = [
  {
    dimension: "技术正确性",
    weight: 0.25,
    anchors: {
      "1": "核心概念错误或答非所问，关键术语混淆且无法自圆其说",
      "3": "主干结论正确，但细节存在错误或遗漏重要边界条件",
      "5": "概念准确无误，能指出常见误解并结合岗位场景给出正确用法",
    },
  },
  {
    dimension: "知识深度",
    weight: 0.2,
    anchors: {
      "1": "只能复述名词或结论，无法说明原因与实现机制",
      "3": "能说明基本用法和主要原理，但对边界条件与工程取舍理解有限",
      "5": "能讲清底层原理、适用边界与性能取舍，并联系实际工程案例",
    },
  },
  {
    dimension: "逻辑严谨性",
    weight: 0.15,
    anchors: {
      "1": "观点零散，缺少结论与论据，前后矛盾",
      "3": "有一定结构，但论据与结论之间存在跳步或衔接不紧",
      "5": "结论先行、分层展开、因果闭合，能主动说明前提与反例",
    },
  },
  {
    dimension: "岗位匹配度",
    weight: 0.1,
    anchors: {
      "1": "回答与目标岗位无关，无法体现岗位所需能力",
      "3": "回答方向基本匹配，但缺少岗位场景或项目证据支撑",
      "5": "紧扣岗位技能树与工程实践，能用具体项目细节证明能力",
    },
  },
  {
    dimension: "语速",
    weight: 0.1,
    anchors: {
      "1": "语速明显超出 120-220 字/分钟参考区间，明显影响信息接收",
      "3": "语速略快或略慢，基本可听清，但节奏调整不够自然",
      "5": "语速处于 120-220 字/分钟参考区间，节奏平稳，重点处有停顿强调",
    },
  },
  {
    dimension: "清晰度",
    weight: 0.1,
    anchors: {
      "1": "转写置信度低，填充词频繁，语句重复含糊，难以抓住要点",
      "3": "表达基本清楚，存在少量口头禅或句子不完整，要点可辨",
      "5": "吐字清晰、术语准确，填充词少，层次与要点清楚",
    },
  },
  {
    dimension: "自信度",
    weight: 0.1,
    anchors: {
      "1": "长时间停顿或频繁自我否定，节奏明显犹豫（行为指标推断）",
      "3": "偶有停顿和犹豫，整体能完成回答，状态略有波动",
      "5": "停顿自然、语速稳定、语气坚定，能从容面对追问（行为指标推断）",
    },
  },
];

type FlatNode = {
  id: number;
  name: string;
  parent_id: number | null;
  weight: number;
  path: string;
};

function flattenTree(nodes: SkillTreeNode[], prefix = ""): FlatNode[] {
  const result: FlatNode[] = [];
  for (const node of nodes) {
    const path = prefix ? `${prefix}/${node.name}` : node.name;
    result.push({
      id: node.id,
      name: node.name,
      parent_id: node.parent_id,
      weight: node.weight,
      path,
    });
    if (node.children.length > 0) {
      result.push(...flattenTree(node.children, path));
    }
  }
  return result;
}

function PositionsManager({ token }: { token: string }) {
  const [positions, setPositions] = useState<Position[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [tree, setTree] = useState<SkillTree | null>(null);
  const [competency, setCompetency] = useState<CompetencyDimension[]>([]);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [positionForm, setPositionForm] = useState({
    code: "",
    name: "",
    description: "",
    techStack: "",
    isActive: true,
  });
  const [nodeForm, setNodeForm] = useState({ parentId: "", name: "", weight: "0.1" });
  const [compForm, setCompForm] = useState({
    dimension: "",
    weight: "0.1",
    anchor1: "",
    anchor3: "",
    anchor5: "",
  });

  const flatNodes = useMemo(() => flattenTree(tree?.tree ?? []), [tree]);
  const selectedPosition = positions.find((item) => item.id === selectedId) ?? null;

  function handleError(err: unknown, fallback: string) {
    setError(err instanceof ApiError ? err.message : fallback);
  }

  async function loadPositions(keepSelection = true) {
    try {
      const list = await api.positions(token);
      setPositions(list);
      setSelectedId((current) => {
        if (keepSelection && current && list.some((item) => item.id === current)) {
          return current;
        }
        return list.length > 0 ? list[0].id : null;
      });
    } catch (err) {
      handleError(err, "加载岗位列表失败");
    } finally {
      setLoading(false);
    }
  }

  async function loadDetail(positionId: number) {
    setDetailLoading(true);
    try {
      const [treeData, compData] = await Promise.all([
        api.skillTree(token, positionId),
        api.competency(token, positionId),
      ]);
      setTree(treeData);
      setCompetency(compData);
    } catch (err) {
      handleError(err, "加载岗位详情失败");
    } finally {
      setDetailLoading(false);
    }
  }

  useEffect(() => {
    void loadPositions(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  useEffect(() => {
    if (!token || !selectedId) {
      setTree(null);
      setCompetency([]);
      return;
    }
    setError(null);
    setNotice(null);
    void loadDetail(selectedId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, selectedId]);

  async function handleCreatePosition(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError(null);
    setNotice(null);
    if (!positionForm.code.trim() || !positionForm.name.trim() || !positionForm.description.trim()) {
      setError("岗位编码、名称与描述均为必填项");
      return;
    }
    setBusy(true);
    try {
      const created = await api.adminCreatePosition(token, {
        code: positionForm.code.trim().toLowerCase(),
        name: positionForm.name.trim(),
        description: positionForm.description.trim(),
        tech_stack: positionForm.techStack
          .split(/[,，]/)
          .map((item) => item.trim())
          .filter(Boolean),
        interview_template: DEFAULT_TEMPLATE,
        is_active: positionForm.isActive,
      });
      setNotice(`已新建岗位「${created.name}」（${created.code}，id=${created.id}）。请继续补充技能树、能力模型与题库。`);
      setPositionForm({ code: "", name: "", description: "", techStack: "", isActive: true });
      await loadPositions(false);
      setSelectedId(created.id);
    } catch (err) {
      handleError(err, "新建岗位失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleActive(position: Position) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await api.adminUpdatePosition(token, position.id, {
        is_active: !position.is_active,
      });
      setPositions((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setNotice(`岗位「${updated.name}」已${updated.is_active ? "启用" : "停用"}。`);
    } catch (err) {
      handleError(err, "更新岗位状态失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleDeletePosition(position: Position) {
    if (busy) return;
    if (!window.confirm(`确认删除岗位「${position.name}」？其技能树、题库、知识库与资源会一并删除。`)) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.adminDeletePosition(token, position.id);
      setNotice(`岗位「${position.name}」已删除。`);
      await loadPositions(false);
    } catch (err) {
      handleError(err, "删除岗位失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleAddNode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedId || busy) return;
    setError(null);
    setNotice(null);
    const weight = Number(nodeForm.weight);
    if (!nodeForm.name.trim() || !Number.isFinite(weight) || weight <= 0) {
      setError("技能节点名称必填，权重必须大于 0");
      return;
    }
    setBusy(true);
    try {
      const created = await api.adminCreateSkillNode(token, selectedId, {
        parent_id: nodeForm.parentId ? Number(nodeForm.parentId) : null,
        name: nodeForm.name.trim(),
        weight,
      });
      setNotice(`已添加技能节点「${created.name}」（id=${created.id}）。`);
      setNodeForm({ parentId: "", name: "", weight: "0.1" });
      await loadDetail(selectedId);
    } catch (err) {
      handleError(err, "添加技能节点失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteNode(node: FlatNode) {
    if (busy) return;
    if (!window.confirm(`确认删除技能节点「${node.path}」？其下题目与资源可能一并受影响。`)) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.adminDeleteSkillNode(token, node.id);
      setNotice(`技能节点「${node.path}」已删除。`);
      if (selectedId) await loadDetail(selectedId);
    } catch (err) {
      handleError(err, "删除技能节点失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleAddStandardCompetency() {
    if (!selectedId || busy) return;
    setError(null);
    setNotice(null);
    const existing = new Set(competency.map((item) => item.dimension));
    const missing = STANDARD_COMPETENCIES.filter((item) => !existing.has(item.dimension));
    if (missing.length === 0) {
      setNotice("标准 7 维能力模型已齐全，无需重复添加。");
      return;
    }
    setBusy(true);
    try {
      for (const item of missing) {
        await api.adminCreateCompetency(token, selectedId, item);
      }
      setNotice(`已补齐标准能力维度 ${missing.length} 个，当前共 ${competency.length + missing.length} 维。`);
      await loadDetail(selectedId);
    } catch (err) {
      handleError(err, "补齐标准能力模型失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleAddCompetency(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedId || busy) return;
    setError(null);
    setNotice(null);
    const weight = Number(compForm.weight);
    if (!compForm.dimension.trim() || !Number.isFinite(weight) || weight < 0 || weight > 1) {
      setError("维度名称必填，权重需在 0 到 1 之间");
      return;
    }
    if (!compForm.anchor1.trim() || !compForm.anchor3.trim() || !compForm.anchor5.trim()) {
      setError("1/3/5 档锚点均需填写");
      return;
    }
    setBusy(true);
    try {
      const created = await api.adminCreateCompetency(token, selectedId, {
        dimension: compForm.dimension.trim(),
        weight,
        anchors: {
          "1": compForm.anchor1.trim(),
          "3": compForm.anchor3.trim(),
          "5": compForm.anchor5.trim(),
        },
      });
      setNotice(`已添加能力维度「${created.dimension}」。`);
      setCompForm({ dimension: "", weight: "0.1", anchor1: "", anchor3: "", anchor5: "" });
      await loadDetail(selectedId);
    } catch (err) {
      handleError(err, "添加能力维度失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteCompetency(item: CompetencyDimension) {
    if (busy) return;
    if (!window.confirm(`确认删除能力维度「${item.dimension}」？`)) return;
    setBusy(true);
    setError(null);
    try {
      await api.adminDeleteCompetency(token, item.id);
      setNotice(`能力维度「${item.dimension}」已删除。`);
      if (selectedId) await loadDetail(selectedId);
    } catch (err) {
      handleError(err, "删除能力维度失败");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return <p className="text-sm text-[#637068]">正在加载岗位数据…</p>;
  }

  return (
    <div className="space-y-6">
      {error && (
        <p role="alert" className="rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="rounded-sm border border-[#2d6a55]/25 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]">
          {notice}
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-[0.85fr_1.15fr]">
        <div className="space-y-6">
          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
            <h2 className="font-display text-2xl text-[#17231e]">新建岗位</h2>
            <p className="mt-1 text-xs leading-6 text-[#78847c]">
              新建岗位只需填写基础数据，默认面试模板会自动配置 6 题 / 25 分钟与四类题配比；随后在右侧补充技能树、能力模型，再到题库/知识库/资源页补充内容。
            </p>
            <form className="mt-4 space-y-3" onSubmit={handleCreatePosition}>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block text-xs font-medium text-[#33473d]">
                  岗位编码（小写字母/数字/_/-）
                  <input
                    id="position_code"
                    className={inputClass}
                    value={positionForm.code}
                    onChange={(event) => setPositionForm((f) => ({ ...f, code: event.target.value }))}
                    placeholder="例如 data_analyst"
                    required
                  />
                </label>
                <label className="block text-xs font-medium text-[#33473d]">
                  岗位名称
                  <input
                    id="position_name"
                    className={inputClass}
                    value={positionForm.name}
                    onChange={(event) => setPositionForm((f) => ({ ...f, name: event.target.value }))}
                    placeholder="例如 数据分析工程师"
                    required
                  />
                </label>
              </div>
              <label className="block text-xs font-medium text-[#33473d]">
                岗位描述
                <textarea
                  id="position_description"
                  className={inputClass}
                  rows={3}
                  value={positionForm.description}
                  onChange={(event) => setPositionForm((f) => ({ ...f, description: event.target.value }))}
                  placeholder="岗位职责与能力要求"
                  required
                />
              </label>
              <label className="block text-xs font-medium text-[#33473d]">
                技术栈标签（逗号分隔）
                <input
                  id="position_tech_stack"
                  className={inputClass}
                  value={positionForm.techStack}
                  onChange={(event) => setPositionForm((f) => ({ ...f, techStack: event.target.value }))}
                  placeholder="Python, SQL, 数据分析"
                />
              </label>
              <label className="flex items-center gap-2 text-xs text-[#4e5e55]">
                <input
                  type="checkbox"
                  checked={positionForm.isActive}
                  onChange={(event) => setPositionForm((f) => ({ ...f, isActive: event.target.checked }))}
                  className="accent-[#173f33]"
                />
                启用该岗位
              </label>
              <button type="submit" disabled={busy} className={primaryButton} data-testid="create-position-button">
                {busy ? "正在保存…" : "新建岗位"}
              </button>
            </form>
          </section>

          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-2xl text-[#17231e]">岗位列表</h2>
              <span className="text-xs text-[#87938b]">共 {positions.length} 个</span>
            </div>
            <div className="mt-3 space-y-2">
              {positions.map((position) => {
                const active = position.id === selectedId;
                return (
                  <div
                    key={position.id}
                    className={`rounded-xl border p-3 ${
                      active
                        ? "border-[#173f33]/35 bg-[#edf2ec]"
                        : "border-[#173f33]/10 bg-[#fdfbf7]"
                    }`}
                    data-testid={`position-row-${position.code}`}
                  >
                    <button
                      type="button"
                      onClick={() => setSelectedId(position.id)}
                      className="w-full text-left"
                    >
                      <span className="font-mono text-[10px] text-[#87938b]">
                        #{position.id} · {position.code}
                      </span>
                      <span className="mt-0.5 block font-display text-xl text-[#17231e]">
                        {position.name}
                      </span>
                      <span className="mt-0.5 block text-xs text-[#78847c]">
                        {position.is_active ? "启用中" : "已停用"}
                      </span>
                    </button>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleToggleActive(position)}
                        className={secondaryButton}
                      >
                        {position.is_active ? "停用" : "启用"}
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleDeletePosition(position)}
                        className="rounded-sm border border-[#b44b37]/25 px-3 py-1.5 text-xs font-medium text-[#8f3523] hover:bg-[#f7e4de] disabled:opacity-50"
                      >
                        删除
                      </button>
                    </div>
                  </div>
                );
              })}
              {positions.length === 0 && <p className="text-sm text-[#78847c]">暂无岗位。</p>}
            </div>
          </section>
        </div>

        <div className="space-y-6">
          {!selectedPosition ? (
            <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-sm text-[#78847c]">
              请先在左侧新建岗位。
            </section>
          ) : detailLoading ? (
            <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-sm text-[#78847c]">
              正在加载「{selectedPosition.name}」的技能树与能力模型…
            </section>
          ) : (
            <>
              <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">SKILL TREE</p>
                    <h2 className="mt-1 font-display text-2xl text-[#17231e]">
                      {selectedPosition.name} · 技能树
                    </h2>
                  </div>
                  <span className="text-xs text-[#78847c]">共 {flatNodes.length} 个节点</span>
                </div>

                <div className="mt-4 max-h-64 space-y-1.5 overflow-auto rounded-lg border border-[#173f33]/10 bg-[#fdfbf7] p-3">
                  {flatNodes.map((node) => (
                    <div
                      key={node.id}
                      className="flex items-center justify-between gap-2 rounded bg-[#f4f0e6] px-2.5 py-1.5 text-xs"
                    >
                      <span className="min-w-0 truncate text-[#33473d]">
                        <span className="font-mono text-[10px] text-[#87938b]">#{node.id}</span>{" "}
                        {node.path}
                        <span className="ml-2 font-mono text-[10px] text-[#87938b]">权重 {node.weight}</span>
                      </span>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleDeleteNode(node)}
                        className="shrink-0 text-[11px] text-[#8f3523] hover:underline disabled:opacity-50"
                      >
                        删除
                      </button>
                    </div>
                  ))}
                  {flatNodes.length === 0 && (
                    <p className="text-xs text-[#87938b]">暂无技能节点，请在下方添加至少一个节点后再导入题目。</p>
                  )}
                </div>

                <form className="mt-4 grid gap-3 sm:grid-cols-[1.1fr_1fr_0.6fr_auto] sm:items-end" onSubmit={handleAddNode}>
                  <label className="block text-xs font-medium text-[#33473d]">
                    父节点
                    <select
                      id="node_parent"
                      className={inputClass}
                      value={nodeForm.parentId}
                      onChange={(event) => setNodeForm((f) => ({ ...f, parentId: event.target.value }))}
                    >
                      <option value="">无（根节点）</option>
                      {flatNodes.map((node) => (
                        <option key={node.id} value={node.id}>
                          {node.path}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="block text-xs font-medium text-[#33473d]">
                    节点名称
                    <input
                      id="node_name"
                      className={inputClass}
                      value={nodeForm.name}
                      onChange={(event) => setNodeForm((f) => ({ ...f, name: event.target.value }))}
                      placeholder="例如 数据分析基础"
                      required
                    />
                  </label>
                  <label className="block text-xs font-medium text-[#33473d]">
                    权重
                    <input
                      id="node_weight"
                      className={inputClass}
                      type="number"
                      min="0.001"
                      max="10"
                      step="0.001"
                      value={nodeForm.weight}
                      onChange={(event) => setNodeForm((f) => ({ ...f, weight: event.target.value }))}
                    />
                  </label>
                  <button type="submit" disabled={busy} className={primaryButton} data-testid="add-node-button">
                    添加节点
                  </button>
                </form>
              </section>

              <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">COMPETENCY</p>
                    <h2 className="mt-1 font-display text-2xl text-[#17231e]">能力模型（7 维）</h2>
                  </div>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleAddStandardCompetency()}
                    className={secondaryButton}
                    data-testid="add-standard-competency"
                  >
                    一键补齐标准 7 维
                  </button>
                </div>
                <p className="mt-1 text-xs text-[#78847c]">
                  当前 {competency.length} 维，权重合计{" "}
                  {competency.reduce((sum, item) => sum + item.weight, 0).toFixed(2)}。
                </p>

                <div className="mt-3 space-y-2">
                  {competency.map((item) => (
                    <div
                      key={item.id}
                      className="flex items-start justify-between gap-3 rounded-lg border border-[#173f33]/10 bg-[#fdfbf7] px-3 py-2 text-xs"
                    >
                      <div className="min-w-0">
                        <p className="font-medium text-[#223c31]">
                          {item.dimension}
                          <span className="ml-2 font-mono text-[10px] text-[#87938b]">
                            权重 {item.weight}
                          </span>
                        </p>
                        <p className="mt-1 line-clamp-2 text-[11px] leading-5 text-[#78847c]">
                          1档：{item.anchors["1"]} · 3档：{item.anchors["3"]} · 5档：{item.anchors["5"]}
                        </p>
                      </div>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleDeleteCompetency(item)}
                        className="shrink-0 text-[11px] text-[#8f3523] hover:underline disabled:opacity-50"
                      >
                        删除
                      </button>
                    </div>
                  ))}
                  {competency.length === 0 && (
                    <p className="text-xs text-[#87938b]">
                      暂无能力维度，可点击“一键补齐标准 7 维”或手动添加。
                    </p>
                  )}
                </div>

                <details className="mt-4 rounded-lg border border-[#173f33]/10 bg-[#fdfbf7] p-3">
                  <summary className="cursor-pointer text-xs font-medium text-[#33473d]">手动添加能力维度</summary>
                  <form className="mt-3 space-y-3" onSubmit={handleAddCompetency}>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <label className="block text-xs font-medium text-[#33473d]">
                        维度名称
                        <input
                          id="competency_dimension"
                          className={inputClass}
                          value={compForm.dimension}
                          onChange={(event) => setCompForm((f) => ({ ...f, dimension: event.target.value }))}
                        />
                      </label>
                      <label className="block text-xs font-medium text-[#33473d]">
                        权重（0-1）
                        <input
                          id="competency_weight"
                          className={inputClass}
                          type="number"
                          min="0"
                          max="1"
                          step="0.01"
                          value={compForm.weight}
                          onChange={(event) => setCompForm((f) => ({ ...f, weight: event.target.value }))}
                        />
                      </label>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-3">
                      {(
                        [
                          ["anchor1", "1 档锚点"],
                          ["anchor3", "3 档锚点"],
                          ["anchor5", "5 档锚点"],
                        ] as const
                      ).map(([key, label]) => (
                        <label key={key} className="block text-xs font-medium text-[#33473d]">
                          {label}
                          <textarea
                            id={`competency_${key}`}
                            className={inputClass}
                            rows={2}
                            value={compForm[key]}
                            onChange={(event) => setCompForm((f) => ({ ...f, [key]: event.target.value }))}
                          />
                        </label>
                      ))}
                    </div>
                    <button type="submit" disabled={busy} className={secondaryButton}>
                      添加自定义维度
                    </button>
                  </form>
                </details>
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export default function AdminPositionsPage() {
  return (
    <AdminShell
      title="岗位管理 · 岗位、技能树与能力模型"
      description="通过表单新建岗位并维护技能树节点与 7 维能力模型；所有数据写入真实数据库，无需修改代码或使用 Swagger 即可配置新岗位。"
    >
      {({ token }) => <PositionsManager token={token} />}
    </AdminShell>
  );
}
