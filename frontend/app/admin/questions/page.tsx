"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";

import { AdminShell } from "@/components/AdminShell";
import {
  api,
  ApiError,
  Position,
  QuestionImportPayload,
  QuestionRecord,
  SkillTree,
  SkillTreeNode,
} from "@/lib/api";

const inputClass =
  "mt-1 w-full rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-3 py-2 text-sm text-[#17231e] outline-none focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15";
const primaryButton =
  "rounded-sm bg-[#173f33] px-4 py-2 text-xs font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60";
const secondaryButton =
  "rounded-sm border border-[#173f33]/20 px-3 py-1.5 text-xs font-medium text-[#33473d] transition hover:border-[#173f33]/40 disabled:opacity-50";

const CATEGORY_LABELS: Record<string, string> = {
  tech: "技术知识",
  project: "项目深挖",
  scenario: "场景题",
  behavior: "行为题",
};

const JSON_EXAMPLE = `{
  "questions": [
    {
      "skill_node_path": "技能树根节点",
      "category": "tech",
      "difficulty": 3,
      "stem": "请说明……",
      "reference_points": ["要点1", "要点2", "要点3"],
      "followup_hints": ["追问1"]
    }
  ]
}`;

const CSV_EXAMPLE = `position_code,skill_node_path,category,difficulty,stem,reference_points,followup_hints
data_analyst,数据分析基础,tech,3,请说明数据分析的基本流程,要点1|要点2|要点3,追问1|追问2`;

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

function splitList(value: string): string[] {
  return value
    .split(/[\n|｜]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function QuestionsManager({ token }: { token: string }) {
  const [positions, setPositions] = useState<Position[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [tree, setTree] = useState<SkillTree | null>(null);
  const [questions, setQuestions] = useState<QuestionRecord[]>([]);
  const [categoryFilter, setCategoryFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [form, setForm] = useState({
    editingId: null as number | null,
    skillNodeId: "",
    category: "tech",
    difficulty: "3",
    stem: "",
    referencePoints: "",
    followupHints: "",
  });
  const [jsonText, setJsonText] = useState("");
  const [csvText, setCsvText] = useState("");
  const [importNotice, setImportNotice] = useState<string | null>(null);

  const flatNodes = useMemo(() => flattenTree(tree?.tree ?? []), [tree]);
  const nodePath = useMemo(
    () => Object.fromEntries(flatNodes.map((node) => [node.id, node.path])),
    [flatNodes],
  );
  const selectedPosition = positions.find((item) => item.id === selectedId) ?? null;

  function handleError(err: unknown, fallback: string) {
    setError(err instanceof ApiError ? err.message : fallback);
  }

  async function loadQuestions(positionId: number, category = categoryFilter) {
    const list = await api.adminQuestions(token, {
      positionId,
      category: category || undefined,
      limit: 200,
      offset: 0,
    });
    setQuestions(list);
  }

  async function loadDetail(positionId: number, category = "") {
    try {
      setError(null);
      const [treeData] = await Promise.all([
        api.skillTree(token, positionId),
        loadQuestions(positionId, category),
      ]);
      setTree(treeData);
    } catch (err) {
      handleError(err, "加载题库与技能树失败");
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
      setQuestions([]);
      return;
    }
    setTree(null);
    setQuestions([]);
    setNotice(null);
    setImportNotice(null);
    setCategoryFilter("");
    setForm((current) => ({ ...current, editingId: null, skillNodeId: "" }));
    void loadDetail(selectedId, "");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, selectedId]);

  async function handleCategoryChange(value: string) {
    setCategoryFilter(value);
    if (selectedId) {
      try {
        await loadQuestions(selectedId, value);
      } catch (err) {
        handleError(err, "筛选题目失败");
      }
    }
  }

  async function handleSaveQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedId || busy) return;
    setError(null);
    setNotice(null);
    const difficulty = Number(form.difficulty);
    const referencePoints = splitList(form.referencePoints);
    const followupHints = splitList(form.followupHints);
    if (!form.skillNodeId) {
      setError("请选择所属技能节点");
      return;
    }
    const payload = {
      position_id: selectedId,
      skill_node_id: Number(form.skillNodeId),
      category: form.category,
      difficulty,
      stem: form.stem.trim(),
      reference_points: referencePoints,
      followup_hints: followupHints,
    };
    setBusy(true);
    try {
      if (form.editingId) {
        const updated = await api.adminUpdateQuestion(token, form.editingId, payload);
        setNotice(`题目 #${updated.id} 已更新。`);
      } else {
        const created = await api.adminCreateQuestion(token, payload);
        setNotice(`题目 #${created.id} 已创建。`);
      }
      setForm({
        editingId: null,
        skillNodeId: "",
        category: "tech",
        difficulty: "3",
        stem: "",
        referencePoints: "",
        followupHints: "",
      });
      await loadQuestions(selectedId);
    } catch (err) {
      handleError(err, form.editingId ? "更新题目失败" : "创建题目失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteQuestion(question: QuestionRecord) {
    if (busy) return;
    if (!window.confirm(`确认删除题目 #${question.id}？`)) return;
    setBusy(true);
    setError(null);
    try {
      await api.adminDeleteQuestion(token, question.id);
      setNotice(`题目 #${question.id} 已删除。`);
      if (selectedId) await loadQuestions(selectedId);
    } catch (err) {
      handleError(err, "删除题目失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleImportJson() {
    if (!selectedId || busy) return;
    setError(null);
    setImportNotice(null);
    let parsed: unknown;
    try {
      parsed = JSON.parse(jsonText);
    } catch {
      setError("JSON 解析失败，请检查粘贴内容或文件格式");
      return;
    }
    let payload: QuestionImportPayload;
    if (Array.isArray(parsed)) {
      payload = { position_id: selectedId, questions: parsed as QuestionImportPayload["questions"] };
    } else if (
      parsed &&
      typeof parsed === "object" &&
      Array.isArray((parsed as { questions?: unknown }).questions)
    ) {
      const obj = parsed as QuestionImportPayload;
      payload = {
        position_id: obj.position_id,
        position_code: obj.position_code,
        questions: obj.questions,
      };
      if (!payload.position_id && !payload.position_code) payload.position_id = selectedId;
    } else {
      setError("JSON 需为 questions 数组，或包含 questions 数组的对象");
      return;
    }
    setBusy(true);
    try {
      const result = await api.adminImportQuestionsJson(token, payload);
      setImportNotice(`JSON 导入成功：新增 ${result.created} 题（ID：${result.question_ids.join(", ")}）。`);
      setJsonText("");
      await loadQuestions(selectedId);
    } catch (err) {
      handleError(err, "JSON 导入题目失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleImportCsv() {
    if (busy) return;
    setError(null);
    setImportNotice(null);
    if (!csvText.trim()) {
      setError("请粘贴 CSV 内容或选择 CSV 文件");
      return;
    }
    setBusy(true);
    try {
      const result = await api.adminImportQuestionsCsv(token, csvText);
      setImportNotice(`CSV 导入成功：新增 ${result.created} 题（ID：${result.question_ids.join(", ")}）。`);
      setCsvText("");
      if (selectedId) await loadQuestions(selectedId);
    } catch (err) {
      handleError(err, "CSV 导入题目失败");
    } finally {
      setBusy(false);
    }
  }

  function startEdit(question: QuestionRecord) {
    setForm({
      editingId: question.id,
      skillNodeId: String(question.skill_node_id),
      category: question.category,
      difficulty: String(question.difficulty),
      stem: question.stem,
      referencePoints: question.reference_points.join("\n"),
      followupHints: question.followup_hints.join("\n"),
    });
    setNotice(null);
    setError(null);
  }

  if (loading) {
    return <p className="text-sm text-[#637068]">正在加载题库管理数据…</p>;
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
      {importNotice && (
        <p role="status" data-testid="question-import-notice" className="rounded-sm border border-[#2d6a55]/25 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]">
          {importNotice}
        </p>
      )}

      <section className="flex flex-wrap items-end gap-4 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-5 shadow-paper">
        <label className="block min-w-[220px] text-xs font-medium text-[#33473d]">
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
        <label className="block min-w-[180px] text-xs font-medium text-[#33473d]">
          类别筛选
          <select
            className={inputClass}
            value={categoryFilter}
            onChange={(event) => void handleCategoryChange(event.target.value)}
          >
            <option value="">全部类别</option>
            {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <span className="text-xs text-[#78847c]">
          {selectedPosition ? `${selectedPosition.name} · 当前列出 ${questions.length} 题` : "暂无岗位"}
        </span>
      </section>

      <div className="grid gap-6 lg:grid-cols-[1fr_0.9fr]">
        <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
          <h2 className="font-display text-2xl text-[#17231e]">题目列表</h2>
          <div className="mt-3 space-y-2">
            {questions.map((question) => (
              <article
                key={question.id}
                data-testid={`question-row-${question.id}`}
                className="rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] p-3 text-xs"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-[10px] text-[#87938b]">#{question.id}</span>
                  <span className="rounded-full bg-[#eaf1ea] px-2 py-0.5 text-[10px] font-medium text-[#23604d]">
                    {CATEGORY_LABELS[question.category] ?? question.category}
                  </span>
                  <span className="rounded-full bg-[#f3eee3] px-2 py-0.5 text-[10px] text-[#637068]">
                    难度 {question.difficulty}
                  </span>
                  <span className="text-[11px] text-[#78847c]">
                    节点：{nodePath[question.skill_node_id] ?? `#${question.skill_node_id}`}
                  </span>
                </div>
                <p className="mt-2 whitespace-pre-wrap font-medium leading-5 text-[#223c31]">{question.stem}</p>
                <p className="mt-1 text-[11px] leading-5 text-[#78847c]">
                  要点：{question.reference_points.join(" / ")}
                </p>
                <p className="mt-1 text-[11px] leading-5 text-[#78847c]">
                  追问：{question.followup_hints.join(" / ")}
                </p>
                <div className="mt-2 flex gap-2">
                  <button type="button" onClick={() => startEdit(question)} className={secondaryButton}>
                    编辑
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleDeleteQuestion(question)}
                    className="rounded-sm border border-[#b44b37]/25 px-3 py-1.5 text-xs font-medium text-[#8f3523] hover:bg-[#f7e4de] disabled:opacity-50"
                  >
                    删除
                  </button>
                </div>
              </article>
            ))}
            {questions.length === 0 && (
              <p className="rounded-lg border border-dashed border-[#173f33]/15 p-6 text-center text-sm text-[#78847c]">
                当前岗位暂无题目，可在右侧手动新增或导入 JSON/CSV。
              </p>
            )}
          </div>
        </section>

        <div className="space-y-6">
          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
            <h2 className="font-display text-2xl text-[#17231e]">
              {form.editingId ? `编辑题目 #${form.editingId}` : "手动新增题目"}
            </h2>
            <form className="mt-4 space-y-3" onSubmit={handleSaveQuestion}>
              <div className="grid gap-3 sm:grid-cols-3">
                <label className="block text-xs font-medium text-[#33473d]">
                  技能节点
                  <select
                    id="question_skill_node"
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
                  类别
                  <select
                    id="question_category"
                    className={inputClass}
                    value={form.category}
                    onChange={(event) => setForm((f) => ({ ...f, category: event.target.value }))}
                  >
                    {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
                      <option key={key} value={key}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-xs font-medium text-[#33473d]">
                  难度（1-5）
                  <input
                    id="question_difficulty"
                    className={inputClass}
                    type="number"
                    min={1}
                    max={5}
                    value={form.difficulty}
                    onChange={(event) => setForm((f) => ({ ...f, difficulty: event.target.value }))}
                  />
                </label>
              </div>
              <label className="block text-xs font-medium text-[#33473d]">
                题干
                <textarea
                  id="question_stem"
                  className={inputClass}
                  rows={3}
                  value={form.stem}
                  onChange={(event) => setForm((f) => ({ ...f, stem: event.target.value }))}
                  required
                />
              </label>
              <label className="block text-xs font-medium text-[#33473d]">
                参考要点（每行一条或使用 | 分隔，需 3-6 条）
                <textarea
                  id="question_reference_points"
                  className={inputClass}
                  rows={4}
                  value={form.referencePoints}
                  onChange={(event) => setForm((f) => ({ ...f, referencePoints: event.target.value }))}
                  required
                />
              </label>
              <label className="block text-xs font-medium text-[#33473d]">
                追问提示（每行一条或使用 | 分隔，需 1-2 条）
                <textarea
                  id="question_followup_hints"
                  className={inputClass}
                  rows={2}
                  value={form.followupHints}
                  onChange={(event) => setForm((f) => ({ ...f, followupHints: event.target.value }))}
                  required
                />
              </label>
              <div className="flex flex-wrap gap-2">
                <button type="submit" disabled={busy} className={primaryButton} data-testid="save-question-button">
                  {busy ? "正在保存…" : form.editingId ? "保存修改" : "新增题目"}
                </button>
                {form.editingId && (
                  <button
                    type="button"
                    className={secondaryButton}
                    onClick={() =>
                      setForm({
                        editingId: null,
                        skillNodeId: "",
                        category: "tech",
                        difficulty: "3",
                        stem: "",
                        referencePoints: "",
                        followupHints: "",
                      })
                    }
                  >
                    取消编辑
                  </button>
                )}
              </div>
            </form>
          </section>

          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper">
            <h2 className="font-display text-2xl text-[#17231e]">批量导入题目</h2>
            <p className="mt-1 text-xs leading-6 text-[#78847c]">
              导入接口支持 JSON 与 CSV。JSON 可粘贴 questions 数组（自动使用当前选中的岗位）或完整对象；CSV 每行需带 position_code，技能节点使用完整路径（如父/子）。
            </p>

            <div className="mt-4 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-[#33473d]">JSON 导入</h3>
                <label className={secondaryButton}>
                  选择 JSON 文件
                  <input
                    type="file"
                    accept=".json,application/json"
                    className="hidden"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) void file.text().then(setJsonText);
                      event.target.value = "";
                    }}
                  />
                </label>
              </div>
              <textarea
                id="question_import_json"
                data-testid="question-import-json"
                className={`${inputClass} font-mono text-[11px] leading-5`}
                rows={7}
                value={jsonText}
                onChange={(event) => setJsonText(event.target.value)}
                placeholder={JSON_EXAMPLE}
              />
              <button
                type="button"
                disabled={busy || !selectedId}
                onClick={() => void handleImportJson()}
                className={primaryButton}
                data-testid="import-json-button"
              >
                导入 JSON 题目
              </button>
            </div>

            <div className="mt-5 space-y-3 border-t border-[#173f33]/10 pt-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-[#33473d]">CSV 导入</h3>
                <label className={secondaryButton}>
                  选择 CSV 文件
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    className="hidden"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) void file.text().then(setCsvText);
                      event.target.value = "";
                    }}
                  />
                </label>
              </div>
              <textarea
                id="question_import_csv"
                data-testid="question-import-csv"
                className={`${inputClass} font-mono text-[11px] leading-5`}
                rows={5}
                value={csvText}
                onChange={(event) => setCsvText(event.target.value)}
                placeholder={CSV_EXAMPLE}
              />
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleImportCsv()}
                className={primaryButton}
                data-testid="import-csv-button"
              >
                导入 CSV 题目
              </button>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}

export default function AdminQuestionsPage() {
  return (
    <AdminShell
      title="题库管理 · 新增、编辑与 JSON/CSV 批量导入"
      description="按岗位维护题目，支持手动新增/编辑/删除，也支持 JSON 与 CSV 批量导入；题目需关联技能节点，参考要点 3-6 条、追问提示 1-2 条。"
    >
      {({ token }) => <QuestionsManager token={token} />}
    </AdminShell>
  );
}
