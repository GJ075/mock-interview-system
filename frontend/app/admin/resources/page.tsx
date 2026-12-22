"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";

import { AdminShell } from "@/components/AdminShell";
import {
  api,
  ApiError,
  Position,
  ResourceRecord,
  SkillTree,
  SkillTreeNode,
} from "@/lib/api";

const inputClass =
  "mt-1 w-full rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-3 py-2 text-sm text-[#17231e] outline-none focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15";
const primaryButton =
  "rounded-sm bg-[#173f33] px-4 py-2 text-xs font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60";
const secondaryButton =
  "rounded-sm border border-[#173f33]/20 px-3 py-1.5 text-xs font-medium text-[#33473d] transition hover:border-[#173f33]/40 disabled:opacity-50";

const RESOURCE_TYPES = ["知识点", "面试题", "沟通技巧"];
const DEFAULT_REASON = "建议通过本资源针对性补强。";

type FlatNode = { id: number; name: string; parent_id: number | null; weight: number; path: string };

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
    if (node.children.length > 0) result.push(...flattenTree(node.children, path));
  }
  return result;
}

function ResourcesManager({ token }: { token: string }) {
  const [positions, setPositions] = useState<Position[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [tree, setTree] = useState<SkillTree | null>(null);
  const [resources, setResources] = useState<ResourceRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [form, setForm] = useState({
    editingId: null as number | null,
    skillNodeId: "",
    type: "知识点",
    title: "",
    url: "",
    content: "",
    reasonTemplate: DEFAULT_REASON,
  });

  const flatNodes = useMemo(() => flattenTree(tree?.tree ?? []), [tree]);
  const nodePath = useMemo(
    () => Object.fromEntries(flatNodes.map((node) => [node.id, node.path])),
    [flatNodes],
  );
  const selectedPosition = positions.find((item) => item.id === selectedId) ?? null;

  function handleError(err: unknown, fallback: string) {
    setError(err instanceof ApiError ? err.message : fallback);
  }

  async function loadResources(positionId: number) {
    const list = await api.adminResources(token, positionId);
    setResources(list);
  }

  async function loadDetail(positionId: number) {
    try {
      setError(null);
      const [treeData] = await Promise.all([api.skillTree(token, positionId), loadResources(positionId)]);
      setTree(treeData);
    } catch (err) {
      handleError(err, "加载资源与技能树失败");
    }
  }

  useEffect(() => {
    let cancelled = false;
    api
      .positions(token)
      .then((list) => {
        if (cancelled) return;
        setPositions(list);
        setSelectedId(list.length > 0 ? list[0].id : null);
      })
      .catch((err) => {
        if (!cancelled) handleError(err, "加载岗位列表失败");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  useEffect(() => {
    if (!token || !selectedId) {
      setTree(null);
      setResources([]);
      return;
    }
    setTree(null);
    setResources([]);
    setNotice(null);
    setError(null);
    setForm({
      editingId: null,
      skillNodeId: "",
      type: "知识点",
      title: "",
      url: "",
      content: "",
      reasonTemplate: DEFAULT_REASON,
    });
    void loadDetail(selectedId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, selectedId]);

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedId || busy) return;
    setError(null);
    setNotice(null);
    if (!form.skillNodeId) {
      setError("请选择所属技能节点");
      return;
    }
    if (!form.title.trim() || !form.reasonTemplate.trim()) {
      setError("资源标题与推荐理由模板必填");
      return;
    }
    if (!form.url.trim() && !form.content.trim()) {
      setError("外部链接与内容至少填写一个");
      return;
    }
    const payload = {
      skill_node_id: Number(form.skillNodeId),
      title: form.title.trim(),
      type: form.type,
      url: form.url.trim() || null,
      content: form.content.trim() || null,
      reason_template: form.reasonTemplate.trim(),
    };
    setBusy(true);
    try {
      if (form.editingId) {
        const updated = await api.adminUpdateResource(token, form.editingId, payload);
        setNotice(`资源 #${updated.id} 已更新。`);
      } else {
        const created = await api.adminCreateResource(token, payload);
        setNotice(`资源 #${created.id} 已创建。`);
      }
      setForm({
        editingId: null,
        skillNodeId: "",
        type: "知识点",
        title: "",
        url: "",
        content: "",
        reasonTemplate: DEFAULT_REASON,
      });
      await loadResources(selectedId);
    } catch (err) {
      handleError(err, form.editingId ? "更新资源失败" : "创建资源失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(resource: ResourceRecord) {
    if (busy) return;
    if (!window.confirm(`确认删除资源「${resource.title}」？`)) return;
    setBusy(true);
    setError(null);
    try {
      await api.adminDeleteResource(token, resource.id);
      setNotice(`资源「${resource.title}」已删除。`);
      if (selectedId) await loadResources(selectedId);
    } catch (err) {
      handleError(err, "删除资源失败");
    } finally {
      setBusy(false);
    }
  }

  function startEdit(resource: ResourceRecord) {
    setForm({
      editingId: resource.id,
      skillNodeId: String(resource.skill_node_id),
      type: resource.type,
      title: resource.title,
      url: resource.url ?? "",
      content: resource.content ?? "",
      reasonTemplate: resource.reason_template,
    });
    setError(null);
    setNotice(null);
  }

  if (loading) {
    return <p className="text-sm text-[#637068]">正在加载资源管理数据…</p>;
  }

  const typeCounts = RESOURCE_TYPES.map(
    (type) => `${type} ${resources.filter((item) => item.type === type).length}`,
  ).join(" · ");

  return (
    <div className="space-y-6">
      {error && (
        <p role="alert" className="rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" data-testid="resource-notice" className="rounded-sm border border-[#2d6a55]/25 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]">
          {notice}
        </p>
      )}

      <section className="flex flex-wrap items-end gap-4 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-5 shadow-paper">
        <label className="block min-w-[240px] text-xs font-medium text-[#33473d]">
          当前岗位
          <select
            className={inputClass}
            value={selectedId ?? ""}
            onChange={(event) => setSelectedId(event.target.value ? Number(event.target.value) : null)}
          >
            {positions.map((position) => (
              <option key={position.id} value={position.id}>
                #{position.id} {position.name}（{position.code}）
              </option>
            ))}
          </select>
        </label>
        <span className="text-xs text-[#78847c]">
          {selectedPosition ? `${selectedPosition.name}：${resources.length} 条资源（${typeCounts}）` : "暂无岗位"}
        </span>
      </section>

      <div className="grid gap-6 lg:grid-cols-[1.05fr_0.95fr]">
        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">资源列表</h2>
          <div className="mt-3 space-y-2">
            {resources.map((resource) => (
              <article
                key={resource.id}
                data-testid={`resource-row-${resource.id}`}
                className="rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] p-3 text-xs"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-[10px] text-[#87938b]">#{resource.id}</span>
                  <span className="rounded-full bg-[#eaf1ea] px-2 py-0.5 text-[10px] font-medium text-[#23604d]">
                    {resource.type}
                  </span>
                  <span className="text-[11px] text-[#78847c]">
                    节点：{nodePath[resource.skill_node_id] ?? `#${resource.skill_node_id}`}
                  </span>
                </div>
                <p className="mt-2 font-medium leading-5 text-[#223c31]">{resource.title}</p>
                {resource.url && (
                  <p className="mt-1 break-all text-[11px]">
                    <a href={resource.url} target="_blank" rel="noreferrer" className="text-[#2d6a55] underline">
                      {resource.url}
                    </a>
                  </p>
                )}
                {resource.content && (
                  <p className="mt-1 whitespace-pre-wrap text-[11px] leading-5 text-[#637068]">{resource.content}</p>
                )}
                <p className="mt-1 text-[11px] text-[#87938b]">推荐理由模板：{resource.reason_template}</p>
                <div className="mt-2 flex gap-2">
                  <button type="button" onClick={() => startEdit(resource)} className={secondaryButton}>
                    编辑
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleDelete(resource)}
                    className="rounded-sm border border-[#b44b37]/25 px-3 py-1.5 text-xs font-medium text-[#8f3523] hover:bg-[#f7e4de] disabled:opacity-50"
                  >
                    删除
                  </button>
                </div>
              </article>
            ))}
            {resources.length === 0 && (
              <p className="rounded-lg border border-dashed border-[#173f33]/15 p-6 text-center text-sm text-[#78847c]">
                当前岗位暂无资源，可在右侧新增知识点、面试题或沟通技巧资源。
              </p>
            )}
          </div>
        </section>

        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">
            {form.editingId ? `编辑资源 #${form.editingId}` : "新增资源"}
          </h2>
          <form className="mt-4 space-y-3" onSubmit={handleSave}>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs font-medium text-[#33473d]">
                所属技能节点
                <select
                  id="resource_skill_node"
                  className={inputClass}
                  value={form.skillNodeId}
                  onChange={(event) => setForm((f) => ({ ...f, skillNodeId: event.target.value }))}
                  required
                >
                  <option value="">请选择</option>
                  {flatNodes.map((node) => (
                    <option key={node.id} value={node.id}>
                      {node.path}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block text-xs font-medium text-[#33473d]">
                资源类型
                <select
                  id="resource_type"
                  className={inputClass}
                  value={form.type}
                  onChange={(event) => setForm((f) => ({ ...f, type: event.target.value }))}
                >
                  {RESOURCE_TYPES.map((type) => (
                    <option key={type} value={type}>
                      {type}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <label className="block text-xs font-medium text-[#33473d]">
              资源标题
              <input
                id="resource_title"
                className={inputClass}
                value={form.title}
                onChange={(event) => setForm((f) => ({ ...f, title: event.target.value }))}
                required
              />
            </label>
            <label className="block text-xs font-medium text-[#33473d]">
              外部链接 URL（可选，真实外链例如沟通技巧参考链接）
              <input
                id="resource_url"
                className={inputClass}
                value={form.url}
                onChange={(event) => setForm((f) => ({ ...f, url: event.target.value }))}
                placeholder="https://..."
              />
            </label>
            <label className="block text-xs font-medium text-[#33473d]">
              内容摘要（与 URL 至少填一个）
              <textarea
                id="resource_content"
                className={inputClass}
                rows={4}
                value={form.content}
                onChange={(event) => setForm((f) => ({ ...f, content: event.target.value }))}
              />
            </label>
            <label className="block text-xs font-medium text-[#33473d]">
              推荐理由模板
              <textarea
                id="resource_reason_template"
                className={inputClass}
                rows={2}
                value={form.reasonTemplate}
                onChange={(event) => setForm((f) => ({ ...f, reasonTemplate: event.target.value }))}
                required
              />
            </label>
            <div className="flex flex-wrap gap-2">
              <button type="submit" disabled={busy} className={primaryButton} data-testid="save-resource-button">
                {busy ? "正在保存…" : form.editingId ? "保存修改" : "新增资源"}
              </button>
              {form.editingId && (
                <button
                  type="button"
                  className={secondaryButton}
                  onClick={() =>
                    setForm({
                      editingId: null,
                      skillNodeId: "",
                      type: "知识点",
                      title: "",
                      url: "",
                      content: "",
                      reasonTemplate: DEFAULT_REASON,
                    })
                  }
                >
                  取消编辑
                </button>
              )}
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}

export default function AdminResourcesPage() {
  return (
    <AdminShell
      title="资源管理 · 知识点、面试题与沟通技巧资源"
      description="按岗位与技能节点维护资源池；每条资源配置类型、真实外部链接或内容摘要及推荐理由模板，供闭环反馈按短板节点推荐。"
    >
      {({ token }) => <ResourcesManager token={token} />}
    </AdminShell>
  );
}
