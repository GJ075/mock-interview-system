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
  position_id: number;
  position_name: string;
  position_code: string;
  mode: string;
  difficulty: string | null;
  question_count: number;
  duration_limit: number;
  status: string;
  current_question_index: number;
  total_turns: number;
  started_at: string | null;
  finished_at: string | null;
  is_retest_of: number | null;
};

export type SessionList = {
  items: SessionRecord[];
  total: number;
};

export type Difficulty = "easy" | "medium" | "hard";
export type InterviewerStyle = "温和" | "严格" | "专业";

export type SessionCreatePayload = {
  position_id: number;
  difficulty: Difficulty;
  question_count: number;
  duration_limit?: number | null;
  interviewer_style: InterviewerStyle;
  mode: "text";
};

export type DegradedEvent = {
  stage: string;
  reason: string;
  message: string;
};

export type CurrentTurn = {
  id: number;
  turn_index: number;
  question_index: number;
  is_followup: boolean;
  followup_number: number;
  question_text: string;
  question_id: number | null;
  category: string;
  difficulty: number;
  status: string;
  asked_at: string;
  per_question_limit_sec: number;
  question_elapsed_seconds: number;
  question_remaining_seconds: number;
  is_over_question_limit: boolean;
};

export type SessionDetail = {
  id: number;
  user_id: number;
  position_id: number;
  position_code: string;
  position_name: string;
  mode: string;
  difficulty: string;
  question_count: number;
  duration_limit: number;
  interviewer_style: string;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  is_retest_of: number | null;
  current_question_index: number;
  total_questions: number;
  opening_text: string | null;
  elapsed_seconds: number;
  remaining_seconds: number;
  session_timed_out: boolean;
  completed_main_questions: number;
  followup_count: number;
  degraded_events: DegradedEvent[];
  current_turn: CurrentTurn | null;
};

export type AnswerResponse = {
  turn_id: number;
  status: string;
  duration_sec: number;
  is_timeout: boolean;
  per_question_limit_sec: number;
  session_timed_out: boolean;
  message: string;
};

export type DecisionInfo = {
  action: "followup" | "next" | "finish";
  reason: string;
  coverage: number | null;
  hit_points: string[];
  miss_points: string[];
  deep_keyword: boolean;
  retrieved_chunk_ids: number[];
  source: string;
  followup_count: number;
  question_index: number;
};

export type NextResponse = {
  decision: DecisionInfo;
  session: SessionDetail;
};

export type ReplayTurn = {
  id: number;
  turn_index: number;
  question_index: number;
  is_followup: boolean;
  question_text: string;
  answer_text: string | null;
  duration_sec: number | null;
  is_timeout: boolean;
  status: string;
  asked_at: string;
  answered_at: string | null;
  decision: Record<string, unknown> | null;
  has_audio: boolean;
};

export type ReplayResponse = {
  session_id: number;
  position_id: number;
  position_name: string;
  position_code: string;
  mode: string;
  difficulty: string;
  interviewer_style: string;
  status: string;
  question_count: number;
  duration_limit: number;
  started_at: string | null;
  finished_at: string | null;
  elapsed_seconds: number;
  opening_text: string | null;
  total_turns: number;
  followup_count: number;
  turns: ReplayTurn[];
  degraded_events: DegradedEvent[];
};

export type TeacherClassSummary = {
  class_name: string;
  student_count: number;
  major_breakdown: Record<string, number>;
};

export type Position = {
  id: number;
  code: string;
  name: string;
  description: string;
  tech_stack: string[];
  interview_template: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type SkillTreeNode = {
  id: number;
  name: string;
  weight: number;
  parent_id: number | null;
  children: SkillTreeNode[];
};

export type SkillTree = {
  position_id: number;
  position_code: string;
  position_name: string;
  total_nodes: number;
  tree: SkillTreeNode[];
};

export type CompetencyDimension = {
  id: number;
  position_id: number;
  dimension: string;
  weight: number;
  anchors: Record<string, string>;
};

export type KnowledgeChunkResult = {
  chunk_id: number;
  doc_id: number;
  doc_title: string;
  source: string;
  chunk_index: number;
  content: string;
  similarity: number;
  embedding_model: string;
};

export type KnowledgeSearchResponse = {
  query: string;
  position_id: number;
  embedding_model: string;
  results: KnowledgeChunkResult[];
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
  positions(token: string) {
    return request<Position[]>("/api/v1/positions", {}, token);
  },
  skillTree(token: string, positionId: number) {
    return request<SkillTree>(`/api/v1/positions/${positionId}/skill-tree`, {}, token);
  },
  competency(token: string, positionId: number) {
    return request<CompetencyDimension[]>(
      `/api/v1/positions/${positionId}/competency`,
      {},
      token,
    );
  },
  searchKnowledge(token: string, positionId: number, query: string, topK = 4) {
    return request<KnowledgeSearchResponse>(
      "/api/v1/knowledge/search",
      {
        method: "POST",
        body: JSON.stringify({ position_id: positionId, query, top_k: topK }),
      },
      token,
    );
  },
  createSession(token: string, payload: SessionCreatePayload) {
    return request<SessionDetail>(
      "/api/v1/sessions",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    );
  },
  session(token: string, sessionId: number) {
    return request<SessionDetail>(`/api/v1/sessions/${sessionId}`, {}, token);
  },
  submitAnswer(token: string, sessionId: number, answerText: string) {
    return request<AnswerResponse>(
      `/api/v1/sessions/${sessionId}/answer`,
      { method: "POST", body: JSON.stringify({ answer_text: answerText }) },
      token,
    );
  },
  nextStep(token: string, sessionId: number) {
    return request<NextResponse>(
      `/api/v1/sessions/${sessionId}/next`,
      { method: "POST" },
      token,
    );
  },
  finishSession(token: string, sessionId: number) {
    return request<SessionDetail>(
      `/api/v1/sessions/${sessionId}/finish`,
      { method: "POST" },
      token,
    );
  },
  sessionReplay(token: string, sessionId: number) {
    return request<ReplayResponse>(`/api/v1/sessions/${sessionId}/replay`, {}, token);
  },
};
