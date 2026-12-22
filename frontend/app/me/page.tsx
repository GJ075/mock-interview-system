"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import {
  api,
  ApiError,
  DeleteMyDataResponse,
  Position,
  SessionList,
  TeacherClassSummary,
  TeacherCommonWeakness,
  UpdateMePayload,
  User,
  UserRole,
} from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const inputClass =
  "mt-2 w-full rounded-sm border border-[#173f33]/18 bg-[#fdfbf7] px-4 py-3 text-sm text-[#17231e] outline-none transition placeholder:text-[#9a9f98] focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15 disabled:cursor-not-allowed disabled:bg-[#eeeae0] disabled:text-[#7e8981]";

const ROLE_LABEL: Record<UserRole, string> = {
  student: "学生",
  teacher: "教师",
  admin: "管理员",
};

const ROLE_STYLE: Record<UserRole, string> = {
  student: "bg-[#dce8de] text-[#23604d]",
  teacher: "bg-[#e4e6f2] text-[#3e4a78]",
  admin: "bg-[#f4ddd5] text-[#95402e]",
};

type ProfileForm = {
  name: string;
  major: string;
  grade: string;
  className: string;
  skillTags: string;
  targetPositionId: string;
};

function toProfileForm(user: User): ProfileForm {
  return {
    name: user.name,
    major: user.major ?? "",
    grade: user.grade ?? "",
    className: user.class_name ?? "",
    skillTags: user.skill_tags.join(", "),
    targetPositionId: user.target_position_id ? String(user.target_position_id) : "",
  };
}

function formatWeakness(item: TeacherCommonWeakness): string {
  if (typeof item === "string") return item;
  const name = item.dimension ?? item.skill_node_name ?? item.name ?? "未命名短板";
  const parts = [name];
  if (typeof item.count === "number") parts.push(`${item.count} 人次`);
  if (typeof item.avg_score === "number") parts.push(`均分 ${item.avg_score.toFixed(1)}`);
  const lossRate = item.loss_rate ?? item.avg_loss_rate;
  if (typeof lossRate === "number") parts.push(`失分率 ${lossRate.toFixed(1)}%`);
  return parts.join(" · ");
}

function formatDate(value: string | null): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleString("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export default function MePage() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [form, setForm] = useState<ProfileForm | null>(null);
  const [sessions, setSessions] = useState<SessionList>({ items: [], total: 0 });
  const [positions, setPositions] = useState<Position[]>([]);
  const [summary, setSummary] = useState<TeacherClassSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deleteResult, setDeleteResult] = useState<DeleteMyDataResponse | null>(null);

  useEffect(() => {
    let cancelled = false;
    const storedToken = getStoredToken();

    if (!storedToken) {
      router.replace("/login");
      return;
    }

    async function loadProfile(authToken: string) {
      try {
        const me = await api.me(authToken);
        const [sessionData, classSummary, positionList] = await Promise.all([
          api.mySessions(authToken),
          me.role === "teacher"
            ? api.classSummary(authToken).catch(() => null)
            : Promise.resolve(null),
          api.positions(authToken),
        ]);

        if (cancelled) {
          return;
        }
        setToken(authToken);
        setUser(me);
        setForm(toProfileForm(me));
        setSessions(sessionData);
        setSummary(classSummary);
        setPositions(positionList);
      } catch (err) {
        if (cancelled) {
          return;
        }
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          router.replace("/login");
          return;
        }
        setLoadError(err instanceof ApiError ? err.message : "加载个人中心失败，请稍后重试");
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadProfile(storedToken);
    return () => {
      cancelled = true;
    };
  }, [router]);

  function updateField(field: keyof ProfileForm, value: string) {
    setForm((current) => (current ? { ...current, [field]: value } : current));
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !user || !form) {
      return;
    }

    setFormError(null);
    setNotice(null);

    if (!form.name.trim()) {
      setFormError("姓名不能为空");
      return;
    }

    let targetPositionId: number | null = null;
    if (form.targetPositionId.trim()) {
      const parsed = Number(form.targetPositionId.trim());
      if (!Number.isInteger(parsed) || parsed < 1) {
        setFormError("请选择有效的目标岗位");
        return;
      }
      if (positions.length > 0 && !positions.some((item) => item.id === parsed)) {
        setFormError("所选目标岗位不存在，请重新选择");
        return;
      }
      targetPositionId = parsed;
    }

    const tags = Array.from(
      new Set(
        form.skillTags
          .split(/[,，]/)
          .map((tag) => tag.trim())
          .filter(Boolean),
      ),
    );

    const payload: UpdateMePayload = {
      name: form.name.trim(),
      major: form.major.trim() || null,
      grade: form.grade.trim() || null,
      skill_tags: tags,
      target_position_id: targetPositionId,
    };
    if (user.role !== "teacher") {
      payload.class_name = form.className.trim() || null;
    }

    setSaving(true);
    try {
      const updated = await api.updateMe(token, payload);
      setUser(updated);
      setForm(toProfileForm(updated));
      setNotice("个人资料已保存");
      if (updated.role === "teacher") {
        setSummary(await api.classSummary(token).catch(() => null));
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        router.replace("/login");
        return;
      }
      setFormError(err instanceof ApiError ? err.message : "保存失败，请稍后重试");
    } finally {
      setSaving(false);
    }
  }

  function handleLogout() {
    clearStoredToken();
    router.replace("/login");
  }

  async function handleDeleteMyData() {
    if (!token || deleting) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      const result = await api.deleteMyData(token);
      setDeleteResult(result);
      setDeleteOpen(false);
      const refreshed = await api.mySessions(token);
      setSessions(refreshed);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        router.replace("/login");
        return;
      }
      setDeleteError(err instanceof ApiError ? err.message : "删除数据失败，请稍后重试");
    } finally {
      setDeleting(false);
    }
  }

  if (loading) {
    return (
      <div className="relative min-h-screen">
        <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[560px]" />
        <div className="relative">
          <SiteHeader />
          <main className="mx-auto max-w-6xl px-6 py-16 lg:px-10">
            <div className="rounded-2xl border border-[#173f33]/10 bg-[#fbf9f4]/80 p-10 text-center text-sm text-[#637068]">
              正在加载个人中心…
            </div>
          </main>
        </div>
      </div>
    );
  }

  if (!user || !form) {
    return (
      <div className="relative min-h-screen">
        <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[560px]" />
        <div className="relative">
          <SiteHeader />
          <main className="mx-auto max-w-2xl px-6 py-20 lg:px-10">
            <div className="rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center shadow-paper">
              <h1 className="font-display text-3xl text-[#17231e]">无法加载个人中心</h1>
              <p className="mt-3 text-sm leading-7 text-[#637068]">{loadError ?? "请重新登录后重试"}</p>
              <Link
                href="/login"
                className="mt-6 inline-flex rounded-sm bg-[#173f33] px-5 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
              >
                返回登录
              </Link>
            </div>
          </main>
        </div>
      </div>
    );
  }

  const maxMajorCount = Math.max(1, ...Object.values(summary?.major_breakdown ?? {}));

  return (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[560px]" />
      <div className="pointer-events-none absolute -right-24 top-24 h-80 w-80 rounded-full bg-[#dce8de] blur-3xl" />

      <div className="relative">
        <SiteHeader />

        <main className="mx-auto max-w-6xl px-6 pb-16 lg:px-10">
          <section className="flex flex-col gap-6 py-8 sm:flex-row sm:items-end sm:justify-between lg:py-10">
            <div>
              <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
                <span className="h-px w-9 bg-[#a24c2f]" />
                PERSONAL CENTER
              </div>
              <h1 className="mt-4 font-display text-4xl leading-tight text-[#17231e] sm:text-5xl">
                你好，{user.name}。
              </h1>
              <p className="mt-3 text-sm leading-7 text-[#637068]">
                在这里维护个人资料、技能标签与求职意向，并查看你的面试记录。
              </p>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              className="self-start rounded-sm border border-[#173f33]/20 bg-[#fbf9f4]/80 px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40 hover:bg-[#fbf9f4] sm:self-auto"
            >
              退出登录
            </button>
          </section>

          <div className="grid gap-6 lg:grid-cols-[0.82fr_1.18fr]">
            <div className="space-y-6">
              <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-6 shadow-paper">
                <div className="flex items-center gap-4">
                  <div className="grid h-14 w-14 place-items-center rounded-full bg-[#173f33] font-display text-2xl text-[#f5f1e8]">
                    {user.name.slice(0, 1)}
                  </div>
                  <div className="min-w-0">
                    <p className="truncate font-display text-2xl text-[#17231e]">{user.name}</p>
                    <span
                      className={`mt-1 inline-flex rounded-full px-2.5 py-1 text-[11px] font-medium ${ROLE_STYLE[user.role]}`}
                    >
                      {ROLE_LABEL[user.role]}
                    </span>
                  </div>
                </div>

                <dl className="mt-6 space-y-3 border-t border-[#173f33]/10 pt-5 text-sm">
                  <div className="flex items-start justify-between gap-4">
                    <dt className="text-[#78847c]">邮箱</dt>
                    <dd className="break-all text-right text-[#2a3d33]">{user.email}</dd>
                  </div>
                  <div className="flex items-start justify-between gap-4">
                    <dt className="text-[#78847c]">学号</dt>
                    <dd className="text-right font-mono text-[#2a3d33]">{user.student_no ?? "—"}</dd>
                  </div>
                  <div className="flex items-start justify-between gap-4">
                    <dt className="text-[#78847c]">意向岗位</dt>
                    <dd className="text-right text-[#2a3d33]">
                      {user.target_position_id
                        ? positions.find((item) => item.id === user.target_position_id)?.name ??
                          `岗位 #${user.target_position_id}`
                        : "未选择"}
                    </dd>
                  </div>
                  <div className="flex items-start justify-between gap-4">
                    <dt className="text-[#78847c]">注册时间</dt>
                    <dd className="text-right text-[#2a3d33]">{formatDate(user.created_at)}</dd>
                  </div>
                </dl>
              </section>

              {summary && (
                <section
                  id="class-summary"
                  className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-6"
                >
                  <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                    CLASS SUMMARY
                  </p>
                  <h2 className="mt-2 font-display text-2xl text-[#17231e]">本班汇总</h2>
                  <div className="mt-4 flex items-end justify-between rounded-lg bg-[#edf2ec] px-4 py-3">
                    <div>
                      <p className="text-xs text-[#637068]">班级</p>
                      <p className="mt-1 font-medium text-[#223c31]">{summary.class_name}</p>
                    </div>
                    <div className="text-right">
                      <p className="text-xs text-[#637068]">学生人数</p>
                      <p className="mt-1 font-display text-2xl text-[#23604d]">
                        {summary.student_count}
                      </p>
                    </div>
                  </div>

                  <div className="mt-3 grid grid-cols-2 gap-3">
                    <div className="rounded-lg bg-[#f3eee3] px-4 py-3">
                      <p className="text-xs text-[#637068]">班级平均分</p>
                      <p className="mt-1 font-display text-2xl text-[#23604d]">
                        {typeof (summary.class_average_score ?? summary.average_score) ===
                        "number"
                          ? (summary.class_average_score ?? summary.average_score)!.toFixed(1)
                          : "暂无数据"}
                      </p>
                    </div>
                    <div className="rounded-lg bg-[#f3eee3] px-4 py-3">
                      <p className="text-xs text-[#637068]">
                        {typeof summary.evaluated_student_count === "number"
                          ? "已评估人数"
                          : "已评估场次"}
                      </p>
                      <p className="mt-1 font-display text-2xl text-[#23604d]">
                        {summary.evaluated_count ??
                          summary.evaluated_student_count ??
                          "暂无数据"}
                      </p>
                      {typeof summary.evaluated_report_count === "number" && (
                        <p className="mt-1 text-[11px] text-[#87938b]">
                          已评估报告 {summary.evaluated_report_count} 份
                        </p>
                      )}
                    </div>
                  </div>

                  {summary.common_weaknesses && summary.common_weaknesses.length > 0 && (
                    <div className="mt-5">
                      <p className="text-xs font-semibold text-[#33473d]">班级常见短板</p>
                      <ul className="mt-2 space-y-1.5">
                        {summary.common_weaknesses.map((item, index) => (
                          <li
                            key={index}
                            className="rounded-lg bg-[#f8ece5] px-3 py-2 text-xs leading-6 text-[#7d4b3d]"
                          >
                            {formatWeakness(item)}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {summary.weakest_dimensions && summary.weakest_dimensions.length > 0 && (
                    <div className="mt-5">
                      <p className="text-xs font-semibold text-[#33473d]">班级最弱维度</p>
                      <ul className="mt-2 space-y-1.5">
                        {summary.weakest_dimensions.map((item) => (
                          <li
                            key={item.dimension}
                            className="rounded-lg bg-[#f3eee3] px-3 py-2 text-xs leading-6 text-[#4e5e55]"
                          >
                            {item.dimension} · 均分 {item.avg_score.toFixed(1)}
                            {typeof item.sample_count === "number" &&
                              ` · 样本 ${item.sample_count}`}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div className="mt-5 space-y-3">
                    {Object.entries(summary.major_breakdown).length === 0 ? (
                      <p className="text-sm text-[#78847c]">本班暂无学生数据。</p>
                    ) : (
                      Object.entries(summary.major_breakdown).map(([major, count]) => (
                        <div key={major}>
                          <div className="flex items-center justify-between text-xs text-[#4e5e55]">
                            <span>{major}</span>
                            <span>{count} 人</span>
                          </div>
                          <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-[#e4e0d4]">
                            <div
                              className="h-full rounded-full bg-[#2d6a55]"
                              style={{ width: `${Math.round((count / maxMajorCount) * 100)}%` }}
                            />
                          </div>
                        </div>
                      ))
                    )}
                  </div>

                  <p className="mt-5 border-t border-[#173f33]/10 pt-4 text-xs leading-6 text-[#78847c]">
                    仅展示本班聚合数据（人数、平均分、常见短板），不包含学生姓名、学号与个人音频；教师不可查看个人作答明细。
                  </p>
                </section>
              )}

              {user.role === "admin" && (
                <section className="rounded-2xl border border-[#a24c2f]/20 bg-[#f8ece5] p-6">
                  <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                    ADMIN
                  </p>
                  <h2 className="mt-2 font-display text-2xl text-[#5d2a1c]">管理员账号</h2>
                  <p className="mt-3 text-sm leading-7 text-[#7d4b3d]">
                    管理员可查看任意用户资料；岗位、题库、统计、模型配置与审计日志管理已接入系统管理页面。
                  </p>
                  <Link
                    href="/admin"
                    className="mt-5 inline-flex rounded-sm bg-[#173f33] px-5 py-2.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
                  >
                    进入系统管理 →
                  </Link>
                </section>
              )}
            </div>

            <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                    PROFILE
                  </p>
                  <h2 className="mt-2 font-display text-2xl text-[#17231e]">个人资料与求职意向</h2>
                </div>
                <span className="rounded-full bg-[#e9efe9] px-3 py-1 text-[11px] font-medium text-[#3f6557]">
                  可编辑
                </span>
              </div>

              <form className="mt-6 space-y-5" onSubmit={handleSave}>
                <label className="block text-sm font-medium text-[#33473d]">
                  姓名
                  <input
                    className={inputClass}
                    id="profile_name"
                    name="name"
                    autoComplete="name"
                    value={form.name}
                    onChange={(event) => updateField("name", event.target.value)}
                    maxLength={64}
                    required
                  />
                </label>

                <div className="grid gap-5 sm:grid-cols-3">
                  <label className="block text-sm font-medium text-[#33473d]">
                    专业
                    <input
                      className={inputClass}
                      id="profile_major"
                      name="major"
                      value={form.major}
                      onChange={(event) => updateField("major", event.target.value)}
                      placeholder="例如 软件工程"
                      maxLength={100}
                    />
                  </label>
                  <label className="block text-sm font-medium text-[#33473d]">
                    年级
                    <input
                      className={inputClass}
                      id="profile_grade"
                      name="grade"
                      value={form.grade}
                      onChange={(event) => updateField("grade", event.target.value)}
                      placeholder="例如 2023"
                      maxLength={20}
                    />
                  </label>
                  <label className="block text-sm font-medium text-[#33473d]">
                    班级
                    {user.role === "teacher" && (
                      <span className="ml-1 text-[10px] font-normal text-[#87938b]">管理员分配</span>
                    )}
                    <input
                      className={inputClass}
                      id="profile_class_name"
                      name="class_name"
                      value={form.className}
                      onChange={(event) => updateField("className", event.target.value)}
                      placeholder="例如 软件2301"
                      maxLength={64}
                      disabled={user.role === "teacher"}
                    />
                  </label>
                </div>

                <label className="block text-sm font-medium text-[#33473d]">
                  技能标签
                  <span className="ml-2 text-xs font-normal text-[#87938b]">用逗号分隔，最多 20 个</span>
                  <input
                    className={inputClass}
                    id="profile_skill_tags"
                    name="skill_tags"
                    value={form.skillTags}
                    onChange={(event) => updateField("skillTags", event.target.value)}
                    placeholder="Java, MySQL, Spring Boot"
                  />
                </label>

                <label className="block text-sm font-medium text-[#33473d]">
                  目标岗位
                  <span className="ml-2 text-xs font-normal text-[#87938b]">
                    求职意向 · 从已配置岗位中选择
                  </span>
                  <select
                    className={inputClass}
                    id="profile_target_position_id"
                    name="target_position_id"
                    value={form.targetPositionId}
                    onChange={(event) => updateField("targetPositionId", event.target.value)}
                  >
                    <option value="">未选择（不设置意向岗位）</option>
                    {positions.map((position) => (
                      <option key={position.id} value={position.id}>
                        {position.name}（{position.code}）
                      </option>
                    ))}
                  </select>
                </label>

                {formError && (
                  <p
                    role="alert"
                    className="rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]"
                  >
                    {formError}
                  </p>
                )}
                {notice && (
                  <p
                    role="status"
                    className="rounded-sm border border-[#2d6a55]/25 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]"
                  >
                    {notice}
                  </p>
                )}

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <button
                    type="submit"
                    disabled={saving}
                    className="rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {saving ? "正在保存…" : "保存资料"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setForm(toProfileForm(user));
                      setFormError(null);
                      setNotice(null);
                    }}
                    className="rounded-sm border border-[#173f33]/18 px-5 py-3 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/35"
                  >
                    重置
                  </button>
                </div>
              </form>
            </section>
          </div>

          <section className="mt-6 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-6 sm:p-8">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                  SESSIONS
                </p>
                <h2 className="mt-2 font-display text-2xl text-[#17231e]">我的面试记录</h2>
              </div>
              <span className="text-xs text-[#78847c]">共 {sessions.total} 场</span>
            </div>

            {sessions.items.length === 0 ? (
              <div className="mt-5 rounded-xl border border-dashed border-[#173f33]/15 bg-[#f7f3ea]/60 px-6 py-10 text-center">
                <p className="font-medium text-[#3d5147]">暂无面试记录</p>
                <p className="mx-auto mt-2 max-w-md text-sm leading-7 text-[#78847c]">
                  还没有面试记录。前往“模拟面试”完成一场练习后，场次与回放会出现在这里。
                </p>
                <Link
                  href="/interview"
                  className="mt-5 inline-flex rounded-sm bg-[#173f33] px-5 py-2.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
                >
                  开始模拟面试
                </Link>
              </div>
            ) : (
              <div className="mt-5 divide-y divide-[#173f33]/10">
                {sessions.items.map((session) => {
                  const resumable =
                    session.status === "in_progress" || session.status === "created";
                  const statusLabel =
                    session.status === "in_progress" || session.status === "created"
                      ? "进行中"
                      : session.status === "completed"
                        ? "已完成"
                        : session.status === "evaluated"
                          ? "已评估"
                          : session.status;
                  return (
                    <article
                      key={session.id}
                      className="flex flex-wrap items-center justify-between gap-3 py-4"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-medium text-[#223c31]">
                          {session.position_name} · 第 {session.id} 场
                        </p>
                        <p className="mt-1 text-xs text-[#78847c]">
                          {session.question_count} 题 · {session.total_turns} 轮问答 ·{" "}
                          {session.mode === "voice" ? "语音作答" : "文字作答"} ·{" "}
                          {formatDate(session.started_at)}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <span
                          className={`rounded-full px-3 py-1 text-xs font-medium ${
                            resumable
                              ? "bg-[#dce8de] text-[#23604d]"
                              : "bg-[#e9efe9] text-[#3f6557]"
                          }`}
                        >
                          {statusLabel}
                        </span>
                        <Link
                          href={
                            resumable
                              ? `/interview/${session.id}`
                              : session.status === "evaluated"
                                ? `/interview/${session.id}/report`
                                : `/interview/${session.id}/replay`
                          }
                          className="text-xs font-medium text-[#23604d] hover:underline"
                        >
                          {resumable
                            ? "继续面试 →"
                            : session.status === "evaluated"
                              ? "查看评估报告 →"
                              : "查看回放 / 生成评估 →"}
                        </Link>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          {user.role === "student" && (
            <section className="mt-6 rounded-2xl border border-[#a24c2f]/25 bg-[#f8ece5] p-6 sm:p-8">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                    DATA & PRIVACY
                  </p>
                  <h2 className="mt-2 font-display text-2xl text-[#5d2a1c]">数据删除与隐私</h2>
                  <p className="mt-2 max-w-2xl text-sm leading-7 text-[#7d4b3d]">
                    可一键删除本人全部面试会话、问答与评估记录、评估报告、短板诊断、练习计划，以及私有卷中对应的加密音频文件；账号资料与审计日志保留，操作不可恢复。
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setDeleteOpen(true);
                    setDeleteError(null);
                  }}
                  disabled={deleting}
                  className="rounded-sm border border-[#a24c2f]/40 bg-[#fdfbf7] px-5 py-2.5 text-sm font-medium text-[#8f3523] transition hover:bg-[#f7e4de] disabled:opacity-60"
                >
                  删除我的面试数据
                </button>
              </div>
              {deleteError && (
                <p role="alert" className="mt-3 text-sm text-[#8f3523]">
                  {deleteError}
                </p>
              )}
              {deleteResult && (
                <div className="mt-4 rounded-xl border border-[#173f33]/12 bg-[#fdfbf7] px-4 py-3 text-xs leading-6 text-[#33473d]" data-testid="delete-result">
                  <p className="font-semibold text-[#1f5a45]">{deleteResult.message}</p>
                  <p className="mt-1 font-mono text-[11px] text-[#637068]">
                    删除统计：面试 {deleteResult.deleted.sessions ?? 0} 场 · 问答 {deleteResult.deleted.turns ?? 0} 轮 · 评估{" "}
                    {deleteResult.deleted.evaluations ?? 0} 条 · 报告 {deleteResult.deleted.reports ?? 0} 份 · 诊断{" "}
                    {deleteResult.deleted.diagnoses ?? 0} 份 · 计划 {deleteResult.deleted.practice_plans ?? 0} 份 · 加密音频文件{" "}
                    {deleteResult.deleted.audio_files_deleted ?? 0}/{deleteResult.deleted.audio_files_found ?? 0} 个已删除
                  </p>
                </div>
              )}
              {deleteOpen && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#17231e]/50 px-4" role="dialog" aria-modal="true" aria-label="确认删除我的面试数据">
                  <div className="w-full max-w-md rounded-2xl border border-[#173f33]/15 bg-[#fbf9f4] p-6 shadow-paper">
                    <h3 className="font-display text-2xl text-[#5d2a1c]">确认删除全部面试数据？</h3>
                    <p className="mt-3 text-sm leading-7 text-[#637068]">
                      将删除你的 {sessions.total} 场面试及关联问答、评估报告、短板诊断、练习计划与加密音频文件，删除后无法恢复；账号资料与审计日志保留。
                    </p>
                    <div className="mt-5 flex flex-wrap justify-end gap-3">
                      <button
                        type="button"
                        onClick={() => setDeleteOpen(false)}
                        disabled={deleting}
                        className="rounded-sm border border-[#173f33]/20 px-4 py-2 text-sm font-medium text-[#33473d] disabled:opacity-60"
                      >
                        取消
                      </button>
                      <button
                        type="button"
                        onClick={handleDeleteMyData}
                        disabled={deleting}
                        className="rounded-sm bg-[#8f3523] px-4 py-2 text-sm font-medium text-[#fdfbf7] transition hover:bg-[#7a2c1e] disabled:opacity-60"
                      >
                        {deleting ? "正在删除数据与音频…" : "确认删除"}
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </section>
          )}

          <footer className="mt-10 flex flex-wrap items-center justify-between gap-2 border-t border-[#173f33]/10 pt-5 text-xs text-[#78847c]">
            <span>大学生模拟面试智能评估与闭环反馈系统 · 阶段 8 测试与答辩准备</span>
            <span className="font-mono">FastAPI · JWT · PostgreSQL 16</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
