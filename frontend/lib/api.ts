export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8100";

export type UserRole = "student" | "teacher" | "admin";

export type User = {
  id: number;
  student_no: string | null;
  email: string;
  name: string;
  role: UserRole;
  major: string | null;
  grade: string | null;
  class_name: string | null;
  skill_tags: string[];
  target_position_id: number | null;
  created_at: string;
  updated_at: string;
};

export type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
};

export type RegisterPayload = {
  email: string;
  password: string;
  name: string;
  student_no?: string | null;
  major?: string | null;
  grade?: string | null;
  class_name?: string | null;
};

export type UpdateMePayload = {
  name?: string;
  major?: string | null;
  grade?: string | null;
  class_name?: string | null;
  skill_tags?: string[];
  target_position_id?: number | null;
};

export type SessionRecord = {
  id: number;
  position_id: number | null;
  mode: string;
  difficulty: string | null;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  is_retest_of: number | null;
};

export type SessionList = {
  items: SessionRecord[];
  total: number;
};

export type TeacherClassSummary = {
  class_name: string;
  student_count: number;
  major_breakdown: Record<string, number>;
};

type ErrorPayload = {
  code?: string;
  message?: string;
};

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (options.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "无法连接后端服务，请确认服务已启动");
  }

  const raw = await response.text();
  let payload: unknown = null;
  if (raw) {
    try {
      payload = JSON.parse(raw);
    } catch {
      payload = null;
    }
  }

  if (!response.ok) {
    const errorPayload = (payload ?? {}) as ErrorPayload;
    throw new ApiError(
      response.status,
      errorPayload.code ?? "REQUEST_FAILED",
      errorPayload.message ?? `请求失败（HTTP ${response.status}）`,
    );
  }

  return payload as T;
}

export const api = {
  login(account: string, password: string) {
    return request<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ account, password }),
    });
  },
  register(payload: RegisterPayload) {
    return request<User>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  me(token: string) {
    return request<User>("/api/v1/me", {}, token);
  },
  updateMe(token: string, payload: UpdateMePayload) {
    return request<User>(
      "/api/v1/me",
      { method: "PUT", body: JSON.stringify(payload) },
      token,
    );
  },
  mySessions(token: string) {
    return request<SessionList>("/api/v1/me/sessions", {}, token);
  },
  classSummary(token: string) {
    return request<TeacherClassSummary>("/api/v1/teacher/class-summary", {}, token);
  },
};
