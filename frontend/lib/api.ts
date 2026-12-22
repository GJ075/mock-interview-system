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

export type SpeechFeatures = {
  duration_sec?: number;
  speech_duration_sec?: number;
  silence_sec?: number;
  silence_ratio?: number;
  pause_count?: number;
  longest_pause_sec?: number;
  speech_rate_cpm?: number;
  spoken_char_count?: number;
  filler_count?: number;
  filler_ratio?: number;
  filler_words?: Record<string, number>;
  asr_confidence?: number | null;
  asr_provider?: string;
  asr_model?: string;
  transcript_corrected?: boolean;
};

export type SessionCreatePayload = {
  position_id: number;
  difficulty: Difficulty;
  question_count: number;
  duration_limit?: number | null;
  interviewer_style: InterviewerStyle;
  mode: "text" | "voice";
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
  answer_text?: string | null;
  asr_raw_text?: string | null;
  asr_confidence?: number | null;
  speech_features?: SpeechFeatures | null;
  has_audio?: boolean;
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

export type VoiceAnswerResponse = {
  turn_id: number;
  status: "transcribed" | "text_fallback";
  asr_status: "ok" | "degraded";
  asr_raw_text: string | null;
  asr_confidence: number | null;
  answer_text: string | null;
  speech_features: SpeechFeatures | null;
  duration_sec: number | null;
  consent_audio: boolean;
  degraded: boolean;
  fallback_mode: string | null;
  message: string;
  degraded_event: DegradedEvent | null;
};

export type ASRCorrectionResponse = {
  turn_id: number;
  status: string;
  answer_text: string;
  asr_raw_text: string | null;
  speech_features: SpeechFeatures;
  was_corrected: boolean;
  confirmed: boolean;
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

export type ReplayTurnEvaluation = {
  dimension: string;
  score: number | null;
  evidence: string | null;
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
  asr_raw_text: string | null;
  asr_confidence: number | null;
  speech_features: SpeechFeatures | null;
  evaluations?: ReplayTurnEvaluation[];
  turn_score?: number | null;
  total_score?: number | null;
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

export type EvaluationRecord = {
  id: number;
  turn_id: number;
  dimension: string;
  score: number;
  evidence: string;
  retrieved_chunk_ids: number[];
  model_name: string;
  prompt_version: string;
  temperature: number;
};

export type TurnEvaluation = {
  turn_id: number;
  turn_index: number;
  question_index: number;
  is_followup: boolean;
  question_text: string;
  answer_text: string;
  duration_sec: number | null;
  is_timeout: boolean;
  has_audio: boolean;
  speech_features: SpeechFeatures | null;
  content_score: number;
  expression_score: number | null;
  evaluations: EvaluationRecord[];
};

export type PeerAvgSnapshot = {
  sample_size?: number;
  total_score?: number | null;
  content_score?: number | null;
  expression_score?: number | null;
  dimensions?: Record<string, number>;
};

export type ReportDimensionScores = {
  content?: Record<string, number | null>;
  expression?: Record<string, number | null>;
  content_score?: number;
  expression_score?: number | null;
  total_score?: number;
  grade?: string;
  weights?: Record<string, number>;
  expression_available?: boolean | null;
  expression_note?: string;
  expression_basis?: string | Record<string, unknown> | null;
  scored_turns?: number;
  voice_turns?: number;
  followup_turns?: number;
  scoring?: {
    content_models?: string[];
    llm_fallback_used?: boolean;
    content_prompt_version?: string;
    rag_available?: boolean;
    embedding_mode?: string;
    embedding_model?: string;
    rag_semantic?: boolean;
    rag_mode_label?: string;
    rag_degraded_reason?: string | null;
    min_similarity?: number;
  };
};

export type ReportResponse = {
  id: number;
  session_id: number;
  position_id: number;
  position_name: string;
  position_code: string;
  mode: string;
  difficulty: string;
  interviewer_style: string;
  total_score: number;
  grade: string;
  dimension_scores: ReportDimensionScores;
  highlights: string[];
  weaknesses: string[];
  suggestions: string[];
  feedback_generation_method?: string;
  feedback_model?: string | null;
  feedback_prompt_version?: string | null;
  feedback_degraded_reason?: string | null;
  peer_avg_snapshot: PeerAvgSnapshot;
  expression_basis?: string | Record<string, unknown> | null;
  created_at: string;
  evaluated_at: string | null;
  turns: TurnEvaluation[];
  degraded_events: DegradedEvent[];
};

export type SkillNodeWeakness = {
  skill_node_id: number;
  skill_node_name: string;
  parent_id: number | null;
  parent_name: string | null;
  avg_score: number;
  loss_rate: number;
  turn_count: number;
  question_count: number;
  sessions: number[];
  sample_turns?: number;
  sample_sessions?: number;
};

export type DimensionWeakness = {
  dimension: string;
  group: string;
  avg_score: number;
  overall_mean: number;
  gap: number;
  below_mean: boolean;
  peer_avg: number | null;
  sessions: number[];
  sample_turns?: number;
  sample_sessions?: number;
};

export type DimensionAverage = {
  dimension: string;
  group: string;
  avg_score: number;
  peer_avg: number | null;
  overall_mean: number;
  gap: number;
  below_mean: boolean;
  sample_turns?: number;
  sample_sessions?: number;
};

export type DiagnosisResponse = {
  id: number;
  position_id: number;
  position_name: string;
  position_code: string;
  based_on_sessions: number[];
  weak_skill_nodes: SkillNodeWeakness[];
  weak_dimensions: DimensionWeakness[];
  dimension_averages: DimensionAverage[];
  generated_at: string;
  note: string;
};

export type ResourceRecommendation = {
  resource_id: number;
  title: string;
  type: string;
  url: string | null;
  content: string | null;
  reason: string;
};

export type SkillNodeRecommendation = {
  skill_node_id: number;
  skill_node_name: string;
  avg_score: number;
  loss_rate: number;
  turn_count: number;
  sessions: number[];
  sample_turns?: number;
  sample_sessions?: number;
  resources: ResourceRecommendation[];
};

export type RecommendationsResponse = {
  position_id: number;
  position_name: string;
  position_code: string;
  based_on_sessions: number[];
  generated_at: string;
  weak_skill_nodes: SkillNodeWeakness[];
  weak_dimensions: DimensionWeakness[];
  recommendations: SkillNodeRecommendation[];
  note: string;
};

export type PlanTask = {
  id: number;
  plan_id: number;
  skill_node_id: number;
  skill_node_name: string;
  title: string;
  resource_id: number | null;
  resource_title: string | null;
  resource_type: string | null;
  due_date: string;
  done_at: string | null;
  done: boolean;
  is_overdue: boolean;
  overdue_days: number;
};

export type PlanSummary = {
  total: number;
  done_count: number;
  remaining_count: number;
  overdue_count: number;
  progress_percent: number;
};

export type PlanResponse = {
  id: number;
  user_id: number;
  position_id: number;
  position_name: string;
  position_code: string;
  week_start: string;
  week_end: string;
  created_at: string;
  updated_at: string;
  tasks: PlanTask[];
  summary: PlanSummary;
};

export type GrowthSession = {
  session_id: number;
  mode: string;
  difficulty: string;
  total_score: number;
  grade: string;
  evaluated_at: string;
  is_retest_of: number | null;
  content: Record<string, number>;
  expression: Record<string, number>;
  content_score: number | null;
  expression_score: number | null;
};

export type RadarSnapshot = {
  session_id: number;
  label: string;
  total_score: number;
  values: Record<string, number | null>;
};

export type GrowthRadar = {
  labels: string[];
  active_dimensions: string[];
  first: RadarSnapshot | null;
  latest: RadarSnapshot | null;
  expression_available_both: boolean;
};

export type GrowthResponse = {
  position_id: number;
  position_name: string;
  position_code: string;
  series: GrowthSession[];
  radar: GrowthRadar;
  note: string;
};

export type ParallelQuestion = {
  pre_question_id: number;
  pre_stem: string;
  pre_skill_node_id: number | null;
  pre_skill_node_name: string | null;
  pre_category: string | null;
  pre_difficulty: number | null;
  post_question_id: number;
  post_stem: string;
  post_skill_node_id: number | null;
  post_skill_node_name: string | null;
  post_category: string | null;
  post_difficulty: number | null;
  match: string;
  match_label: string;
};

export type RetestCreateResponse = {
  pre_session_id: number;
  session: SessionDetail;
  parallel_questions: ParallelQuestion[];
};

export type ScoreComparison = {
  pre_score: number | null;
  post_score: number | null;
  delta: number | null;
  improved: boolean | null;
};

export type DimensionDelta = {
  dimension: string;
  group: string;
  pre_score: number | null;
  post_score: number | null;
  delta: number | null;
  improved: boolean | null;
};

export type RetestCompareResponse = {
  pre_session_id: number;
  post_session_id: number;
  position_id: number;
  position_name: string;
  mode: string;
  difficulty: string;
  question_count: number;
  pre_total_score: number;
  post_total_score: number;
  pre_grade: string;
  post_grade: string;
  pre_evaluated_at: string | null;
  post_evaluated_at: string | null;
  total: ScoreComparison;
  content: ScoreComparison;
  expression: ScoreComparison;
  dimensions: DimensionDelta[];
  parallel_questions: ParallelQuestion[];
  notes: string[];
};

export type ModelConfigItem = {
  id: number;
  provider: string;
  model_name: string;
  base_url: string;
  quota: number | null;
  degrade_policy: Record<string, unknown>;
  is_active: boolean;
  key_source: string;
  api_key_configured: boolean;
  key_note: string;
  runtime: Record<string, unknown>;
  updated_at: string;
};

export type ModelConfigResponse = {
  items: ModelConfigItem[];
  note: string;
};

export type ModelConfigUpdatePayload = {
  items: Array<{
    provider: string;
    model_name?: string;
    base_url?: string;
    quota?: number | null;
    degrade_policy?: Record<string, unknown>;
    is_active?: boolean;
  }>;
};

export type AdminStatsResponse = {
  users: { total: number; students: number; teachers: number; admins: number };
  positions: Array<{
    position_id: number;
    name: string;
    code: string;
    session_count: number;
    evaluated_count: number;
    report_count: number;
    avg_total_score: number | null;
    avg_content_score: number | null;
  }>;
  sessions: {
    total: number;
    by_status: Record<string, number>;
    by_mode: Record<string, number>;
    by_difficulty: Record<string, number>;
  };
  reports: {
    count: number;
    avg_total_score: number | null;
    avg_content_score: number | null;
    avg_expression_score: number | null;
    grade_distribution: Record<string, number>;
  };
  feedback: {
    diagnosis_count: number;
    plan_count: number;
    task_total: number;
    task_done: number;
    retest_count: number;
  };
  knowledge: {
    questions: number;
    knowledge_docs: number;
    knowledge_chunks: number;
    resources: number;
  };
  common_weaknesses: {
    based_on_diagnoses?: number;
    skill_nodes?: Array<{
      skill_node_id: number;
      skill_node_name: string;
      count: number;
      avg_loss_rate: number;
    }>;
    dimensions?: Array<{ dimension: string; count: number; avg_score: number }>;
  };
  generated_at: string;
};

export type AuditLogItem = {
  id: number;
  user_id: number | null;
  actor_name: string | null;
  actor_email: string | null;
  actor_role: string | null;
  action: string;
  detail: Record<string, unknown>;
  created_at: string;
};

export type AuditLogListResponse = {
  items: AuditLogItem[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  available_actions: string[];
};

export type DeleteMyDataResponse = {
  deleted: Record<string, number>;
  retained_audit_logs: boolean;
  message: string;
};

export type TeacherCommonWeakness =
  | string
  | {
      dimension?: string;
      skill_node_name?: string;
      name?: string;
      count?: number;
      avg_score?: number | null;
      loss_rate?: number | null;
      avg_loss_rate?: number | null;
      source?: string;
    };

export type TeacherClassSummary = {
  class_name: string;
  student_count: number;
  major_breakdown: Record<string, number>;
  class_average_score?: number | null;
  average_score?: number | null;
  evaluated_count?: number;
  evaluated_student_count?: number;
  evaluated_report_count?: number;
  common_weaknesses?: TeacherCommonWeakness[];
  weakest_dimensions?: Array<{
    dimension: string;
    avg_score: number;
    sample_count?: number;
  }>;
};

export type DeleteTurnAudioResponse = {
  deleted: boolean;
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

export type PositionOverview = {
  positions: number;
  skill_nodes: number;
  questions: number;
  knowledge_docs: number;
  knowledge_chunks: number;
  resources: number;
  competency_models: number;
};

export type PositionCreatePayload = {
  code: string;
  name: string;
  description: string;
  tech_stack?: string[];
  interview_template?: Record<string, unknown>;
  is_active?: boolean;
};

export type SkillNodeCreatePayload = {
  parent_id?: number | null;
  name: string;
  weight: number;
};

export type CompetencyCreatePayload = {
  dimension: string;
  weight: number;
  anchors: Record<string, string>;
};

export type QuestionRecord = {
  id: number;
  position_id: number;
  skill_node_id: number;
  category: string;
  difficulty: number;
  stem: string;
  reference_points: string[];
  followup_hints: string[];
  created_at: string;
  updated_at: string;
};

export type QuestionCreatePayload = {
  position_id: number;
  skill_node_id: number;
  category: string;
  difficulty: number;
  stem: string;
  reference_points: string[];
  followup_hints: string[];
};

export type QuestionImportItemPayload = {
  skill_node_path: string;
  category: string;
  difficulty: number;
  stem: string;
  reference_points: string[];
  followup_hints: string[];
};

export type QuestionImportPayload = {
  position_id?: number | null;
  position_code?: string;
  questions: QuestionImportItemPayload[];
};

export type QuestionImportResult = {
  created: number;
  question_ids: number[];
};

export type ResourceRecord = {
  id: number;
  skill_node_id: number;
  title: string;
  type: string;
  url: string | null;
  content: string | null;
  reason_template: string;
  created_at: string;
  updated_at: string;
};

export type ResourcePayload = {
  skill_node_id: number;
  title: string;
  type: string;
  url?: string | null;
  content?: string | null;
  reason_template: string;
};

export type AdminKnowledgeDoc = {
  id: number;
  position_id: number;
  title: string;
  source: string;
  embedding_model: string;
  chunk_count: number;
  created_at: string;
};

export type KnowledgeImportPayload = {
  position_id: number;
  title: string;
  source: string;
  content: string;
  replace: boolean;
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
  embedding_mode?: string;
  rag_semantic?: boolean;
  rag_mode_label?: string;
  min_similarity?: number;
  filtered_below_threshold?: number;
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
  if (typeof options.body === "string" && !headers.has("Content-Type")) {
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
  positionOverview(token: string) {
    return request<PositionOverview>("/api/v1/positions/overview", {}, token);
  },
  adminCreatePosition(token: string, payload: PositionCreatePayload) {
    return request<Position>(
      "/api/v1/admin/positions",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    );
  },
  adminUpdatePosition(token: string, positionId: number, payload: Partial<PositionCreatePayload>) {
    return request<Position>(
      `/api/v1/admin/positions/${positionId}`,
      { method: "PUT", body: JSON.stringify(payload) },
      token,
    );
  },
  adminDeletePosition(token: string, positionId: number) {
    return request<null>(`/api/v1/admin/positions/${positionId}`, { method: "DELETE" }, token);
  },
  adminCreateSkillNode(token: string, positionId: number, payload: SkillNodeCreatePayload) {
    return request<SkillTreeNode & { position_id: number }>(
      `/api/v1/admin/positions/${positionId}/skill-nodes`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    );
  },
  adminUpdateSkillNode(
    token: string,
    nodeId: number,
    payload: Partial<SkillNodeCreatePayload>,
  ) {
    return request<SkillTreeNode & { position_id: number }>(
      `/api/v1/admin/skill-nodes/${nodeId}`,
      { method: "PUT", body: JSON.stringify(payload) },
      token,
    );
  },
  adminDeleteSkillNode(token: string, nodeId: number) {
    return request<null>(`/api/v1/admin/skill-nodes/${nodeId}`, { method: "DELETE" }, token);
  },
  adminCreateCompetency(token: string, positionId: number, payload: CompetencyCreatePayload) {
    return request<CompetencyDimension>(
      `/api/v1/admin/positions/${positionId}/competency`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    );
  },
  adminUpdateCompetency(
    token: string,
    competencyId: number,
    payload: Partial<CompetencyCreatePayload>,
  ) {
    return request<CompetencyDimension>(
      `/api/v1/admin/competency/${competencyId}`,
      { method: "PUT", body: JSON.stringify(payload) },
      token,
    );
  },
  adminDeleteCompetency(token: string, competencyId: number) {
    return request<null>(`/api/v1/admin/competency/${competencyId}`, { method: "DELETE" }, token);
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
  submitVoiceAnswer(
    token: string,
    sessionId: number,
    audioBlob: Blob,
    durationSec: number,
    consent: boolean,
  ) {
    const form = new FormData();
    const extension = audioBlob.type.includes("ogg")
      ? "ogg"
      : audioBlob.type.includes("mp4")
        ? "m4a"
        : audioBlob.type.includes("wav")
          ? "wav"
          : "webm";
    form.append("audio", audioBlob, `recording-${sessionId}.${extension}`);
    form.append("consent_audio", consent ? "true" : "false");
    form.append("duration_sec", String(Math.max(1, Math.round(durationSec))));
    return request<VoiceAnswerResponse>(
      `/api/v1/sessions/${sessionId}/answer`,
      { method: "POST", body: form },
      token,
    );
  },
  correctAsr(
    token: string,
    sessionId: number,
    turnId: number,
    answerText: string,
    confirm = true,
  ) {
    return request<ASRCorrectionResponse>(
      `/api/v1/sessions/${sessionId}/answer/${turnId}/correct-asr`,
      {
        method: "POST",
        body: JSON.stringify({ answer_text: answerText, confirm }),
      },
      token,
    );
  },
  async turnAudio(token: string, sessionId: number, turnId: number): Promise<Blob> {
    let response: Response;
    try {
      response = await fetch(
        `${API_BASE_URL}/api/v1/sessions/${sessionId}/turns/${turnId}/audio`,
        { headers: { Authorization: `Bearer ${token}` } },
      );
    } catch {
      throw new ApiError(0, "NETWORK_ERROR", "无法连接后端服务，请确认服务已启动");
    }
    if (!response.ok) {
      let code = "AUDIO_ERROR";
      let message = `获取录音失败（HTTP ${response.status}）`;
      try {
        const payload = (await response.json()) as ErrorPayload;
        code = payload.code ?? code;
        message = payload.message ?? message;
      } catch {
        // keep default error
      }
      throw new ApiError(response.status, code, message);
    }
    return response.blob();
  },
  deleteTurnAudio(token: string, sessionId: number, turnId: number) {
    return request<DeleteTurnAudioResponse>(
      `/api/v1/sessions/${sessionId}/turns/${turnId}/audio`,
      { method: "DELETE" },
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
  evaluateSession(token: string, sessionId: number) {
    return request<ReportResponse>(
      `/api/v1/sessions/${sessionId}/evaluate`,
      { method: "POST" },
      token,
    );
  },
  reevaluateSession(token: string, sessionId: number) {
    return request<ReportResponse>(
      `/api/v1/sessions/${sessionId}/reevaluate`,
      { method: "POST" },
      token,
    );
  },
  sessionReport(token: string, sessionId: number) {
    return request<ReportResponse>(`/api/v1/sessions/${sessionId}/report`, {}, token);
  },
  async reportExport(
    token: string,
    sessionId: number,
    format: "markdown" | "pdf",
  ): Promise<{ blob: Blob; filename: string }> {
    let response: Response;
    try {
      response = await fetch(
        `${API_BASE_URL}/api/v1/sessions/${sessionId}/report/export?format=${format}`,
        { headers: { Authorization: `Bearer ${token}` } },
      );
    } catch {
      throw new ApiError(0, "NETWORK_ERROR", "无法连接后端服务，请确认服务已启动");
    }
    if (!response.ok) {
      let code = "EXPORT_FAILED";
      let message = `导出失败（HTTP ${response.status}）`;
      try {
        const payload = (await response.json()) as ErrorPayload;
        code = payload.code ?? code;
        message = payload.message ?? message;
      } catch {
        // keep default error
      }
      throw new ApiError(response.status, code, message);
    }
    const disposition = response.headers.get("Content-Disposition") ?? "";
    const match = /filename="([^"]+)"/.exec(disposition);
    const filename =
      match?.[1] ?? `report-${sessionId}.${format === "pdf" ? "pdf" : "md"}`;
    return { blob: await response.blob(), filename };
  },
  feedbackDiagnosis(token: string, positionId?: number | null) {
    const query = positionId ? `?position_id=${positionId}` : "";
    return request<DiagnosisResponse>(`/api/v1/feedback/diagnosis${query}`, {}, token);
  },
  feedbackRecommendations(token: string, positionId?: number | null) {
    const query = positionId ? `?position_id=${positionId}` : "";
    return request<RecommendationsResponse>(
      `/api/v1/feedback/recommendations${query}`,
      {},
      token,
    );
  },
  feedbackPlan(token: string, positionId?: number | null) {
    const query = positionId ? `?position_id=${positionId}` : "";
    return request<PlanResponse>(`/api/v1/feedback/plan${query}`, {}, token);
  },
  createFeedbackPlan(token: string, positionId?: number | null, regenerate = false) {
    return request<PlanResponse>(
      "/api/v1/feedback/plan",
      {
        method: "POST",
        body: JSON.stringify({
          position_id: positionId ?? null,
          ...(regenerate ? { regenerate: true } : {}),
        }),
      },
      token,
    );
  },
  updatePlanTask(token: string, taskId: number, done: boolean) {
    return request<PlanTask>(
      `/api/v1/feedback/plan/tasks/${taskId}`,
      { method: "PATCH", body: JSON.stringify({ done }) },
      token,
    );
  },
  feedbackGrowth(token: string, positionId?: number | null) {
    const query = positionId ? `?position_id=${positionId}` : "";
    return request<GrowthResponse>(`/api/v1/feedback/growth${query}`, {}, token);
  },
  createRetest(token: string, preSessionId: number) {
    return request<RetestCreateResponse>(
      "/api/v1/feedback/retest",
      {
        method: "POST",
        body: JSON.stringify({ pre_session_id: preSessionId }),
      },
      token,
    );
  },
  compareRetest(token: string, pre: number, post: number) {
    return request<RetestCompareResponse>(
      `/api/v1/feedback/retest/compare?pre=${pre}&post=${post}`,
      {},
      token,
    );
  },
  adminStats(token: string) {
    return request<AdminStatsResponse>("/api/v1/admin/stats", {}, token);
  },
  adminModelConfig(token: string) {
    return request<ModelConfigResponse>("/api/v1/admin/model-config", {}, token);
  },
  updateAdminModelConfig(token: string, payload: ModelConfigUpdatePayload) {
    return request<ModelConfigResponse>(
      "/api/v1/admin/model-config",
      { method: "PUT", body: JSON.stringify(payload) },
      token,
    );
  },
  adminAuditLogs(
    token: string,
    params: { action?: string; userId?: number; page?: number; pageSize?: number } = {},
  ) {
    const query = new URLSearchParams();
    if (params.action) query.set("action", params.action);
    if (params.userId) query.set("user_id", String(params.userId));
    if (params.page) query.set("page", String(params.page));
    if (params.pageSize) query.set("page_size", String(params.pageSize));
    const suffix = query.toString();
    return request<AuditLogListResponse>(
      `/api/v1/admin/audit-logs${suffix ? `?${suffix}` : ""}`,
      {},
      token,
    );
  },
  adminQuestions(
    token: string,
    params: {
      positionId?: number;
      skillNodeId?: number;
      category?: string;
      difficulty?: number;
      limit?: number;
      offset?: number;
    } = {},
  ) {
    const query = new URLSearchParams();
    if (params.positionId) query.set("position_id", String(params.positionId));
    if (params.skillNodeId) query.set("skill_node_id", String(params.skillNodeId));
    if (params.category) query.set("category", params.category);
    if (params.difficulty) query.set("difficulty", String(params.difficulty));
    if (params.limit) query.set("limit", String(params.limit));
    if (params.offset) query.set("offset", String(params.offset));
    const suffix = query.toString();
    return request<QuestionRecord[]>(
      `/api/v1/admin/questions${suffix ? `?${suffix}` : ""}`,
      {},
      token,
    );
  },
  adminCreateQuestion(token: string, payload: QuestionCreatePayload) {
    return request<QuestionRecord>(
      "/api/v1/admin/questions",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    );
  },
  adminUpdateQuestion(token: string, questionId: number, payload: Partial<QuestionCreatePayload>) {
    return request<QuestionRecord>(
      `/api/v1/admin/questions/${questionId}`,
      { method: "PUT", body: JSON.stringify(payload) },
      token,
    );
  },
  adminDeleteQuestion(token: string, questionId: number) {
    return request<null>(`/api/v1/admin/questions/${questionId}`, { method: "DELETE" }, token);
  },
  adminImportQuestionsJson(token: string, payload: QuestionImportPayload) {
    return request<QuestionImportResult>(
      "/api/v1/admin/questions/import",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      },
      token,
    );
  },
  adminImportQuestionsCsv(token: string, csvText: string) {
    return request<QuestionImportResult>(
      "/api/v1/admin/questions/import",
      {
        method: "POST",
        headers: { "Content-Type": "text/csv; charset=utf-8" },
        body: csvText,
      },
      token,
    );
  },
  adminKnowledgeDocs(token: string, positionId?: number) {
    const query = positionId ? `?position_id=${positionId}` : "";
    return request<AdminKnowledgeDoc[]>(`/api/v1/admin/knowledge${query}`, {}, token);
  },
  adminImportKnowledge(token: string, payload: KnowledgeImportPayload) {
    return request<{
      doc_id: number;
      position_id: number;
      title: string;
      source: string;
      chunk_count: number;
      embedding_model: string;
    }>("/api/v1/admin/knowledge/import", { method: "POST", body: JSON.stringify(payload) }, token);
  },
  adminDeleteKnowledge(token: string, docId: number) {
    return request<null>(`/api/v1/admin/knowledge/${docId}`, { method: "DELETE" }, token);
  },
  adminResources(token: string, positionId?: number) {
    const query = positionId ? `?position_id=${positionId}` : "";
    return request<ResourceRecord[]>(`/api/v1/admin/resources${query}`, {}, token);
  },
  adminCreateResource(token: string, payload: ResourcePayload) {
    return request<ResourceRecord>(
      "/api/v1/admin/resources",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    );
  },
  adminUpdateResource(token: string, resourceId: number, payload: Partial<ResourcePayload>) {
    return request<ResourceRecord>(
      `/api/v1/admin/resources/${resourceId}`,
      { method: "PUT", body: JSON.stringify(payload) },
      token,
    );
  },
  adminDeleteResource(token: string, resourceId: number) {
    return request<null>(`/api/v1/admin/resources/${resourceId}`, { method: "DELETE" }, token);
  },
  deleteMyData(token: string) {
    return request<DeleteMyDataResponse>(
      "/api/v1/me/data",
      { method: "DELETE" },
      token,
    );
  },
};
