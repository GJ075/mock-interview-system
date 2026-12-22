"use client";

import { FormEvent, useEffect, useState } from "react";

import { AdminShell } from "@/components/AdminShell";
import { AdminKnowledgeDoc, api, ApiError, Position } from "@/lib/api";

const inputClass =
  "mt-1 w-full rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-3 py-2 text-sm text-[#17231e] outline-none focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15";
const primaryButton =
  "rounded-sm bg-[#173f33] px-4 py-2 text-xs font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60";

function KnowledgeManager({ token }: { token: string }) {
  const [positions, setPositions] = useState<Position[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [docs, setDocs] = useState<AdminKnowledgeDoc[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [form, setForm] = useState({
    title: "",
    source: "",
    content: "",
    replace: true,
  });

  const selectedPosition = positions.find((item) => item.id === selectedId) ?? null;

  function handleError(err: unknown, fallback: string) {
    setError(err instanceof ApiError ? err.message : fallback);
  }

  async function loadDocs(positionId: number) {
    const list = await api.adminKnowledgeDocs(token, positionId);
    setDocs(list);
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
      setDocs([]);
      return;
    }
    setDocs([]);
    setError(null);
    setNotice(null);
    loadDocs(selectedId).catch((err) => handleError(err, "加载知识文档失败"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, selectedId]);

  async function handleImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedId || busy) return;
    setError(null);
    setNotice(null);
    if (!form.title.trim() || !form.source.trim() || form.content.trim().length < 50) {
      setError("标题、来源必填，正文至少 50 个字符");
      return;
    }
    setBusy(true);
    try {
      const result = await api.adminImportKnowledge(token, {
        position_id: selectedId,
        title: form.title.trim(),
        source: form.source.trim(),
        content: form.content.trim(),
        replace: form.replace,
      });
      setNotice(
        `已导入《${result.title}》（文档 id=${result.doc_id}，切片 ${result.chunk_count}，向量模型 ${result.embedding_model}）。`,
      );
      setForm({ title: "", source: "", content: "", replace: true });
      await loadDocs(selectedId);
    } catch (err) {
      handleError(err, "导入知识文档失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(doc: AdminKnowledgeDoc) {
    if (busy) return;
    if (!window.confirm(`确认删除知识文档《${doc.title}》及其 ${doc.chunk_count} 个切片？`)) return;
    setBusy(true);
    setError(null);
    try {
      await api.adminDeleteKnowledge(token, doc.id);
      setNotice(`知识文档《${doc.title}》（id=${doc.id}）已删除。`);
      if (selectedId) await loadDocs(selectedId);
    } catch (err) {
      handleError(err, "删除知识文档失败");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return <p className="text-sm text-[#637068]">正在加载知识库管理数据…</p>;
  }

  const totalChunks = docs.reduce((sum, item) => sum + item.chunk_count, 0);

  return (
    <div className="space-y-6">
      {error && (
        <p role="alert" className="rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" data-testid="knowledge-notice" className="rounded-sm border border-[#2d6a55]/25 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]">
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
          {selectedPosition
            ? `${selectedPosition.name}：${docs.length} 篇文档 / ${totalChunks} 个切片（导入时按现有 Embedding 配置真实向量化）`
            : "暂无岗位"}
        </span>
      </section>

      <div className="grid gap-6 lg:grid-cols-[1.05fr_0.95fr]">
        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">知识文档列表</h2>
          <p className="mt-1 text-xs leading-6 text-[#78847c]">
            同岗位同标题文档会被替换（覆盖导入）；删除文档会同时删除其切片与向量。知识切片用于语义检索 RAG，评分时按相似度阈值过滤后引用。
          </p>
          <div className="mt-3 space-y-2">
            {docs.map((doc) => (
              <article
                key={doc.id}
                data-testid={`knowledge-row-${doc.id}`}
                className="rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-medium text-[#223c31]">
                      <span className="mr-2 font-mono text-[10px] text-[#87938b]">#{doc.id}</span>
                      {doc.title}
                    </p>
                    <p className="mt-1 text-[11px] text-[#78847c]">
                      来源：{doc.source} · 向量模型：{doc.embedding_model} · 切片数：{doc.chunk_count} · 导入时间：
                      {new Date(doc.created_at).toLocaleString("zh-CN", { hour12: false })}
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleDelete(doc)}
                    className="shrink-0 rounded-sm border border-[#b44b37]/25 px-3 py-1.5 text-xs font-medium text-[#8f3523] hover:bg-[#f7e4de] disabled:opacity-50"
                  >
                    删除
                  </button>
                </div>
              </article>
            ))}
            {docs.length === 0 && (
              <p className="rounded-lg border border-dashed border-[#173f33]/15 p-6 text-center text-sm text-[#78847c]">
                当前岗位暂无知识文档，可在右侧导入第一篇。
              </p>
            )}
          </div>
        </section>

        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">导入 / 替换知识文档</h2>
          <form className="mt-4 space-y-3" onSubmit={handleImport}>
            <label className="block text-xs font-medium text-[#33473d]">
              标题
              <input
                id="knowledge_title"
                className={inputClass}
                value={form.title}
                onChange={(event) => setForm((f) => ({ ...f, title: event.target.value }))}
                placeholder="例如 数据分析基础概念与流程"
                required
              />
            </label>
            <label className="block text-xs font-medium text-[#33473d]">
              来源 / 出处
              <input
                id="knowledge_source"
                className={inputClass}
                value={form.source}
                onChange={(event) => setForm((f) => ({ ...f, source: event.target.value }))}
                placeholder="例如 自编复习资料"
                required
              />
            </label>
            <label className="block text-xs font-medium text-[#33473d]">
              正文（至少 50 字，可粘贴多段；系统按 450 字切分、重叠 50 并向量化）
              <textarea
                id="knowledge_content"
                className={inputClass}
                rows={12}
                value={form.content}
                onChange={(event) => setForm((f) => ({ ...f, content: event.target.value }))}
                placeholder="粘贴知识文档正文…"
                required
              />
            </label>
            <label className="flex items-center gap-2 text-xs text-[#4e5e55]">
              <input
                type="checkbox"
                checked={form.replace}
                onChange={(event) => setForm((f) => ({ ...f, replace: event.target.checked }))}
                className="accent-[#173f33]"
              />
              同标题已存在时替换（覆盖导入）
            </label>
            <button type="submit" disabled={busy || !selectedId} className={primaryButton} data-testid="knowledge-import-button">
              {busy ? "正在向量化并保存…" : "导入知识文档"}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}

export default function AdminKnowledgePage() {
  return (
    <AdminShell
      title="知识库管理 · 知识文档导入、列表与删除"
      description="按岗位管理知识文档：导入正文后按配置切分并真实向量化入库（BGE-M3 或当前 Embedding 模式），可查看切片数量与向量模型，支持同标题替换与删除。"
    >
      {({ token }) => <KnowledgeManager token={token} />}
    </AdminShell>
  );
}
