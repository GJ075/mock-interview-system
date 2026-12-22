# 大学生模拟面试智能评估与闭环反馈系统

面向 Java 后端与 Web 前端两个岗位，提供“模拟面试 — 智能评估 — 闭环反馈”的岗位配置驱动 Web 系统。

> 当前进度：**阶段 8 测试与答辩准备（全部阶段完成）**。六模块全部交付：账号与 RBAC、两岗位岗位题库与 BGE-M3 知识库、文字/语音模拟面试、逐题逐维评分引擎与报告导出、闭环反馈（诊断/推荐/计划/成长曲线/复测对比）、系统管理（统计、模型配置、审计日志、备份脚本、本人数据删除）与 LLM/ASR/Embedding 降级全链路；已完成全量回归、评分合理性验证、三类降级独立故障注入、第三岗位配置驱动证明、演示数据预置、测试报告与 10 分钟答辩演示脚本。

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI（Python 3.12）+ SQLAlchemy async + Alembic |
| 前端 | Next.js 15 + TypeScript + Tailwind CSS |
| 数据库 | PostgreSQL 16 + pgvector 0.8 |
| 认证 | bcrypt 加盐密码哈希 + JWT（HS256，有效期 24 小时） |
| Embedding | BGE-M3（本地 HTTP 服务或 OpenAI 兼容 API）；无模型时可用 1024 维哈希开发降级 |
| LLM 面试官 | DeepSeek（OpenAI 兼容）；未配置 Key 或调用失败时显式降级为模板话术 + 规则追问 |
| 语音识别 | 优先 OpenAI 兼容 ASR API；本地回退 faster-whisper small（CPU int8）；ASR 关闭/异常时自动切文字 |
| 音频 | ffmpeg 解码 + 16k PCM 特征分析；Fernet 加密私有卷存储，鉴权后回放 |
| 评分与报告 | 内容 4 维（LLM 低温度 `0.1` 单维评分，未配置时显式规则降级）+ 表达 3 维（语音原始特征规则映射）；reportlab PDF 与 Markdown 导出 |
| 部署 | Docker Compose（db + api + web） |

## 快速开始

环境要求：Docker Desktop（含 Docker Compose v2）、可用端口 `3000`、`8100`、`5433`。宿主机端口可通过 `.env` 调整，容器内部仍使用 API `8000`、PostgreSQL `5432`。

```bash
cd mock-interview-system
cp .env.example .env
docker compose up --build -d
docker compose exec api python -m app.scripts.seed_catalog
# 可选：为演示学生预置 3 场已评估面试（含复测）与诊断/一周计划（幂等）
docker compose exec api python -m app.scripts.seed_demo
```

说明：

- `docker compose up` 时 API 容器自动执行 `alembic upgrade head`，并在 `SEED_DEMO_ACCOUNTS=true` 时写入/重置演示账号。
- `seed_catalog` 写入两岗位、技能树、能力模型、题库、资源与知识库，可重复执行；内容未变化时不会重复向量化。
- `seed_demo` 为演示学生 `student@example.com` 预置 3 场文字面试（前测、平行复测、第三场）并生成短板诊断与一周练习计划；通过 `audit_logs.action=seed_demo` 幂等，重复执行会输出 `skipped=true`；正式答辩前可执行。
- 测试材料：`TEST_REPORT.md`（测试报告、评分合理性验证结果、降级/安全/配置驱动证据、§1 20 条对照与 §12 审核清单）；`DEMO_SCRIPT.md`（10 分钟答辩演示脚本）；评分验证脚本 `docker compose exec api python -m app.scripts.validate_scoring`。
- `.env.example` 默认 `EMBEDDING_MODE=hash`（无外部模型即可运行，数据库会标注 `dev-hash-1024`）；使用真实 BGE-M3 请按下方“Embedding 配置”修改本地 `.env` 后重新执行 `seed_catalog`。
- `.env.example` 默认 `ASR_MODE=disabled`（语音上传自动切文字兜底）；使用本地 ASR 请设 `ASR_MODE=whisper_local`，首次识别会将 faster-whisper small（约 464MB）下载到 `asr_models` 卷；也可设 `ASR_MODE=openai` 并配置 `ASR_BASE_URL` / `ASR_API_KEY`。
- 音频加密密钥 `AUDIO_ENCRYPTION_KEY` 仅放本地 `.env`（Fernet key，可由 `base64.urlsafe_b64encode(secrets.token_bytes(32))` 生成）；缺失或为占位符时从 `JWT_SECRET` 派生本地密钥。
- 构建镜像默认使用国内可访问的软件源（后端 `PIP_INDEX_URL` 默认 `https://mirrors.aliyun.com/pypi/simple/`；前端 `NPM_REGISTRY` 默认 `https://registry.npmjs.org/`，`NODE_IMAGE` 默认 `node:22-alpine`）。如所在网络无法访问 Docker Hub，可在本地 `.env` 设置 `NODE_IMAGE` 指向本地已有的 node:22-alpine 镜像，或设置 `NPM_REGISTRY` 为可达的 npm 镜像（例：`https://mirrors.cloud.tencent.com/npm/`）。这些仅影响构建，不影响运行时代码。

等待容器健康检查通过后访问：

| 服务 | 地址 | 预期 |
|---|---|---|
| 前端首页 | http://localhost:3000 | HTTP 200 |
| 岗位库页面 | http://localhost:3000/positions | 登录后查看岗位、技能树、能力模型与知识检索 |
| 登录页 / 个人中心 | http://localhost:3000/login、/me | 三账号统一入口 |
| 闭环反馈页面 | http://localhost:3000/feedback、/feedback/retest | 登录后查看短板诊断、资源推荐、一周计划、成长曲线与复测对比 |
| 系统管理页面 | http://localhost:3000/admin | 仅管理员可访问：统计、模型配置、审计日志、备份说明 |
| 测试与演示材料 | `TEST_REPORT.md`、`DEMO_SCRIPT.md` | 测试报告/审核清单；10 分钟答辩演示脚本 |
| 后端健康检查 | http://localhost:8100/health | HTTP 200，返回 `{"status":"ok",...}` |
| API 文档 | http://localhost:8100/docs | Swagger UI |
| PostgreSQL | localhost:5433 | 容器健康（`pgvector/pgvector:pg16`） |

验证命令：

```bash
docker compose ps
curl -i http://localhost:8100/health
curl -I http://localhost:3000
docker compose exec api python -m app.scripts.seed_catalog
```

停止服务：

```bash
docker compose down
```

如需同时清空本地数据库卷，再执行 `docker compose down -v`（会删除本地数据库数据，之后需重新执行 `seed_catalog`）。

## 演示账号

| 角色 | 邮箱 | 学号 | 密码 | 说明 |
|---|---|---|---|---|
| 学生 | `student@example.com` | `2023010101` | `Student@123` | 软件2301 班，可登录邮箱或学号，默认意向岗位为 Java 后端 |
| 教师 | `teacher@example.com` | — | `Teacher@123` | 绑定软件2301 班，只能查看本班汇总 |
| 管理员 | `admin@example.com` | — | `Admin@123` | 可查看任意用户资料并执行内容管理 CRUD/导入 |

> 仅用于本地演示。`SEED_DEMO_ACCOUNTS=true` 时每次 API 容器启动都会重置上述演示账号密码，部署或答辩后请设为 `false` 并修改密码。公开注册接口只会创建学生账号。

## 已完成模块（阶段 1–2）

- 数据库迁移 `0002_catalog`：启用 `vector` 扩展，新增 `positions`、`skill_nodes`、`competency_models`、`questions`、`knowledge_docs`、`knowledge_chunks`、`resources`；`users.target_position_id` 增加指向 `positions.id` 的外键
- 种子数据（`seed_catalog`）：
  - 岗位 2 个：`java_backend`（Java 后端开发工程师）、`web_frontend`（Web 前端开发工程师），含描述、技术栈与面试流程模板
  - 每岗位技能树 26 个节点、3 层结构（7 个一级方向 → 14 个二级能力 → 5 个三级专项）
  - 每岗位 7 维能力模型与 1/3/5 档 BARS 锚点：技术正确性 25%、知识深度 20%、逻辑严谨性 15%、岗位匹配度 10%、语速 10%、清晰度 10%、自信度 10%
  - 每岗位 30 道题：技术 12、项目 6、场景 6、行为 6；每题 3–6 条参考要点、1–2 条追问提示、难度 1–5
  - 每岗位 26 条资源（每个技能节点至少 1 条，含推荐理由模板）
  - 知识库 23 篇文档 / 106 个片段（Java 11 篇 54 片段，前端 12 篇 52 片段），片段长度 310–588 字、重叠 50 字；验收导入使用真实 `BAAI/bge-m3`（1024 维）
- 读取接口：`GET /api/v1/positions`、`GET /api/v1/positions/{id}/skill-tree`、`GET /api/v1/positions/{id}/competency`、`POST /api/v1/knowledge/search`
- 管理接口（仅 admin）：岗位 CRUD、技能节点 CRUD、能力维度 CRUD、题库 CRUD 与 `POST /api/v1/admin/questions/import`（JSON/CSV 批量、原子校验）、资源 CRUD、`POST /api/v1/admin/knowledge/import`（切分 + 向量化）
- 前端 `/positions` 页面：岗位切换、技能树、能力模型与 BARS 锚点、知识库语义检索
- 导入模板：`backend/templates/questions_import.json`、`backend/templates/questions_import.csv`

## 已完成模块（阶段 3）

- 数据库迁移 `0003_interview`：新增 `interview_sessions`（组卷快照 `question_plan`、当前题号、降级事件）、`interview_turns`（主问题/追问、回答文本、用时、超时标记、决策记录）与 `audit_logs`
- 建场组卷：`POST /api/v1/sessions`
  - 按技能树权重加权抽样，四类题按岗位 `category_ratios`（默认技术 40% / 项目 30% / 场景 20% / 行为 10%）用最大余数法分配
  - 难度档位 `easy/medium/hard` 映射目标难度 2/3/4，优先选取目标 ±1 的题目，某类别不足时在本类别内回退
  - 支持岗位、题量（1–12，默认 6）、整场时长（秒，默认取岗位模板 25 分钟）、面试官风格（温和/专业/严格）；阶段 3 验收使用文字模式，阶段 4 已开放语音模式
- 文字作答与追问：`POST /sessions/{id}/answer` → `POST /sessions/{id}/next`
  - 单题计时 = `ceil(整场时长 / 题量)`，超时仅记录 `is_timeout` 标记，不丢弃回答；整场超时后下一次决策自动结束
  - 追问判定结合参考要点覆盖启发式、RAG 检索片段与 DeepSeek（配置 Key 时）；规则：覆盖率 < 60% 或出现可深挖关键词即追问，单题最多 2 次
  - 未配置 `DEEPSEEK_API_KEY` 或调用失败时，显式记录降级事件（会话 `degraded_events` 与前端提示），使用模板开场/过渡语和追问提示，不伪装为 LLM 输出
  - 每次决策写入 `audit_logs`（含原因、覆盖率、命中/缺失要点、来源、`retrieved_chunk_ids`）
- 断点续面：`GET /api/v1/sessions/{id}` 返回当前待答题、剩余时间与进度；刷新或重新进入后恢复到当前题
- 结束与回放：`POST /api/v1/sessions/{id}/finish`、`GET /api/v1/sessions/{id}/replay`；回放包含完整问答流水、追问标记、用时、超时标记与决策依据
- 个人中心：`GET /api/v1/me/sessions` 查询真实面试记录
- 前端：`/interview` 面试配置与最近场次、`/interview/{id}` 答题/计时/降级提示/断点恢复、`/interview/{id}/replay` 文字回放

## 已完成模块（阶段 4）

- 数据库迁移 `0004_voice`：`interview_turns.status` 增加 `transcribed`（待确认转写），新增 `audio_mime_type`
- 语音作答流程（仅 `mode=voice` 的场次）：
  1. 前端点击“开始录音”先弹出录音授权确认；未授权不调用录音、不上传；后端对 `consent_audio=false` 的音频请求返回 403 `AUDIO_CONSENT_REQUIRED` 并写审计
  2. 浏览器 `MediaRecorder` 录制 WebM/Opus（最长 120 秒），通过 `multipart/form-data` 上传 `audio`、`consent_audio=true`
  3. 后端 ffmpeg 解码为 16kHz 单声道 PCM，计算音频特征；调用 ASR（本地 faster-whisper small 或 OpenAI 兼容接口）得到转写文本与置信度
  4. 原始音频经 Fernet 加密写入私有卷 `audio_data`（UUID `.enc` 文件名，不位于静态目录）；数据库记录 `answer_audio_path`、`audio_mime_type`、`asr_raw_text`、`asr_confidence`、`consent_audio=true`、`speech_features`
  5. `turn.status=transcribed`，返回原始转写、置信度与特征值；学生可修正文本并通过 `correct-asr` 确认（`status=answered`），随后调用 `/next` 进入追问/换题/结束
  6. 转写确认前调用 `/next` 返回 409 `ASR_CONFIRM_REQUIRED`；刷新页面时 `GET /sessions/{id}` 返回待确认转写内容与音频标记
- 表达特征（`speech_features` 原始值，评分映射在阶段 5）：`speech_rate_cpm`（字/分钟）、`spoken_char_count`、`speech_duration_sec`、`silence_sec`、`silence_ratio`、`pause_count`、`longest_pause_sec`、`filler_count`、`filler_ratio`、`filler_words`、`asr_confidence`、`duration_sec`、`asr_provider`、`asr_model`、`transcript_corrected`
- 音频回放：`GET /api/v1/sessions/{id}/turns/{turn_id}/audio` 仅本人可访问，服务端解密后流式返回；教师访问返回 403 `AUDIO_ACCESS_FORBIDDEN`
- ASR 降级：`ASR_MODE=disabled` 或识别/调用异常时，返回 `status=text_fallback`、`degraded=true`、`fallback_mode=text`，会话记录 `asr_unavailable` 事件，音频不落盘，前端自动切换为文字输入并明示降级
- 前端：面试配置新增文字/语音模式选择；语音答题页包含授权弹窗、录音计时、上传转写、特征展示、文本修正确认、录音播放；回放页展示原始转写、特征值与加密音频播放器

本阶段**不包含**：表达 3 维评分映射、内容评分与报告、闭环反馈、音频删除接口与管理后台页面。上述评分与报告已在阶段 5 交付，闭环反馈与删除/管理按计划在阶段 6–7 完成。

## 已完成模块（阶段 5）交付范围

- 数据库迁移 `0005_evaluation`：新增 `evaluations`（逐题逐维得分、评分依据 `evidence`、检索片段 ID、模型/提示词版本/温度，`(turn_id, dimension)` 唯一）与 `reports`（总分、等级、维度分数 JSON、亮点/不足/建议、同岗位均值快照，`session_id` 唯一）
- 评分维度与权重完全沿用设计书口径，命名不变：
  - 内容 4 维：技术正确性 25%、知识深度 20%、逻辑严谨性 15%、岗位匹配度 10%
  - 表达 3 维：语速 10%、清晰度 10%、自信度 10%
  - 语音场次按岗位能力模型 7 维权重归一（内容 70% / 表达 30%）；文字场次仅内容 4 维归一为 100%，表达 3 维在报告、导出与页面均标注「无语音数据」，不编造分数
- 评分引擎（`backend/app/services/scoring_engine.py`）：
  - 每次只评一道题的一个维度；所有分数限定 0–100，保留一位小数
  - 内容维度：配置 `DEEPSEEK_API_KEY` 时使用 DeepSeek 低温度（`DEEPSEEK_TEMPERATURE=0.1`）JSON 评分，提示词附维度定义、关键行为指标、岗位 1/3/5 档 BARS 锚点、参考要点与 BGE-M3 检索片段；要求 `evidence` 引用回答原句，校验不通过或调用失败重试 1 次后降级
  - 未配置 Key 或调用失败时显式降级为规则评分（`rule-fallback-v1` / `rule-content-v1` / `temperature=0.0`），依据参考要点覆盖率、有效字数、结构/深度/岗位信号词计算，并在会话 `degraded_events` 写入 `scoring_llm` 事件；不伪装为 LLM 输出
  - 每个分数必带 `evidence`：引用回答原句 + 命中/未覆盖参考要点 + 检索片段编号（规则降级时附规则评分说明）
  - 表达维度由语音原始特征按固定规则映射（`rule-expression-v1` / `expr-map-v1`）：语速参考区间 120–220 字/分钟；清晰度由 ASR 置信度（65%）与低填充词比例（35%）组成；自信度按停顿、静默率与语速偏离扣分，并明确声明“自信度为行为指标推断，非心理测量”；证据同时列出原始特征值
  - 等级规则：总分 ≥85 优秀、70–84 良好、55–69 合格、<55 待提升
  - 评估记录写入 `audit_logs`（`session_evaluate`，含总分、等级、轮次、评估条数、模型与样本数）
- 报告与同岗位均值：
  - `POST /api/v1/sessions/{id}/evaluate`：仅本人可调用（教师 403、非本人 403、未登录 401）；未完成返回 409 `SESSION_NOT_COMPLETED`；无有效回答返回 400 `NO_ANSWERS`；重复调用幂等返回已有报告
  - `GET /api/v1/sessions/{id}/report`：返回总分/等级、内容与表达维度分数、权重与归一后权重、亮点/不足/建议、同岗位均值快照、逐轮逐维评分与证据、降级事件；未生成返回 404 `REPORT_NOT_FOUND`
  - 同岗位均值：评估时对同岗位其他已生成报告的场次取平均（样本数、总分、内容、表达、各维度），无样本时明确显示样本数 0
  - `GET /api/v1/sessions/{id}/report/export?format=markdown|pdf`：导出 Markdown（UTF-8）或 PDF（reportlab，中文字体 `STSong-Light`，A4 多页、含页脚页码），返回 `Content-Disposition: attachment` 文件名 `report-{id}.md/.pdf`
- 前端：
  - `/interview/{id}` 完成页新增「生成评估报告」按钮，生成后跳转报告页；已评估场次显示「查看评估报告」
  - `/interview/{id}/report` 报告页：总分与等级、内容/表达得分（文字场次显示「无语音数据」）、自绘 SVG 能力雷达图（语音 7 维 / 文字 4 维，支持同岗位均值叠加）、同岗位均值对比、维度得分与权重（含归一后权重）、亮点/不足/建议、降级说明、逐题评分与依据卡片（原句引用、模型/提示词版本/温度、检索片段编号、语音原始特征）、导出 Markdown/PDF 按钮
  - `/interview`、`/me`、回放页与首页同步支持「已评估」状态、报告入口与阶段 5 文案

本阶段**不包含**：闭环反馈（短板诊断、资源推荐、周计划、成长曲线、复测）与管理后台页面，将在阶段 6–7 实现。

## 已完成模块（阶段 6）交付范围

- 数据库迁移 `0006_feedback`：新增 `diagnoses`（用户/岗位、`weak_skill_nodes`、`weak_dimensions`、`based_on_sessions`、`generated_at`）、`practice_plans`（用户/岗位/`week_start`，每周每岗位唯一）与 `plan_tasks`（节点、标题、资源、`due_date`、`done_at`）
- 短板诊断 `GET /api/v1/feedback/diagnosis?position_id=`：
  - 聚合本人该岗位**最近 2 场已评估**面试报告（不足 2 场返回 409 `INSUFFICIENT_EVALUATED_SESSIONS` 并提示先完成面试；文字场次无语音数据，表达 3 维只统计含语音数据的场次）
  - 技能节点失分率：按作答轮次关联 `questions.skill_node_id`，每轮内容得分 = 内容 4 维按岗位权重归一，节点均分为该节点所有已评轮次均值，失分率 = `100 − 均分`；取失分率前 3 节点（并列时按均分、节点 ID 排序），记录 `turn_count`、`question_count` 与依据场次
  - 维度均分：依据场次报告各维度均分；低于本人全部维度总均值的维度列为短板维度并给出 `gap`、同岗位均值参考；完整维度均分随诊断返回
  - 诊断结果写入 `diagnoses` 并写 `audit_logs`（`feedback_diagnosis_generate`）；数据未变化时重复请求返回同一诊断记录
- 资源推荐 `GET /api/v1/feedback/recommendations?position_id=`：
  - 按每个短板节点从 `resources` 资源池匹配资源（类型、标题、内容、URL）
  - 推荐理由由资源 `reason_template` 填充真实聚合数字生成：`你在「X」节点最近 2 场面试中的失分率为 Y%，建议通过本资源针对性补强。`；不编造数字或理由
- 练习计划 `GET/POST /api/v1/feedback/plan`、`PATCH /api/v1/feedback/plan/tasks/{id}`：
  - POST 按当前周（周一为 `week_start`）生成 7–14 项任务，覆盖周一至周日且每天 1–2 项；每项绑定短板节点与资源，模板包括学习资源、口头复述与模拟作答复盘；同一周同一岗位重复 POST 幂等返回已有计划
  - 任务可勾选完成/取消（`{done: true|false}` 更新 `done_at`），返回总进度、已完成数、逾期项数与每项 `is_overdue/overdue_days`（`due_date < 今天` 且未完成即逾期）
  - 仅计划所有者可修改任务；教师/管理员/其他学生 403；不存在任务 404 `TASK_NOT_FOUND`；写审计 `feedback_plan_create`、`feedback_task_update`
- 成长曲线 `GET /api/v1/feedback/growth?position_id=`：
  - 返回本人该岗位全部已评估场次（按评估时间升序）的总分、等级、内容/表达维度、是否复测及原前测场次
  - `radar` 固定给出 7 维标签，并输出首场与最近场的维度值（缺失语音数据的表达维度为 `null`）、`active_dimensions`（首场与最近场均存在的维度）与 `expression_available_both`，不补零、不编造；页面绘制总分折线与首场/最近雷达叠加（语音 7 维，文字场次如实标注仅 4 维）
- 复测与对比 `POST /api/v1/feedback/retest`、`GET /api/v1/feedback/retest/compare?pre=&post=`：
  - 前测必须属于本人且已生成报告（否则 409 `PRE_NOT_EVALUATED`）；复测场沿用前测岗位、难度档、题量、时长、面试官风格与作答模式，写入 `is_retest_of=前测场次`
  - 平行组卷优先匹配同技能节点同难度不同题，无同节点第二题时依次回退为同节点（难度相近）、同类别同难度、同类别（难度相近）、岗位内其他题目；每题匹配方式记录在 `question_plan`、审计（`feedback_retest_create`）与对比页中
  - 对比要求后测确实由该前测创建（否则 400 `NOT_A_RETEST_PAIR`）且两场均已完成评估（否则 409 `RETEST_NOT_EVALUATED`）；输出总分、内容分、表达分与 7 维各自 `pre_score/post_score/delta/improved`；文本场次表达 3 维为 `null` 并注明「无语音数据」；附练习效应与测量误差说明
- 前端：
  - `/feedback` 闭环反馈页：岗位切换、短板诊断（依据场次、TOP 技能节点失分率、短板维度、维度均分与同岗位均值）、资源推荐（真实推荐理由）、一周练习计划（7 天分组、勾选完成、逾期提示、进度）、成长曲线（总分折线 + 首场/最近雷达叠加）、复测入口与本岗位复测记录；不足 2 场时展示提示并禁用计划生成
  - `/feedback/retest` 复测对比页：总分/内容/表达提升幅度、7 维提升幅度表（缺失表达维标注无语音数据）、平行题目匹配对照、结果解读说明
  - `/interview/{id}/report` 增加「基于本场开始复测」与「查看闭环反馈」；导航栏新增「闭环反馈」；首页、个人中心、面试配置与回放页阶段文案更新为阶段 6

本阶段**不包含**：系统管理（统计、模型配置、审计日志查询、备份脚本、数据删除）与降级全链路演示，将在阶段 7 实现。

## 已完成模块（阶段 7）交付范围

- 数据库迁移 `0007_admin`：新增 `model_configs`（provider 唯一、model_name、base_url、quota、degrade_policy JSONB、is_active），预置 `deepseek` / `embedding` / `asr` 三条默认登记；密钥不入库
- 管理员统计 `GET /api/v1/admin/stats`（仅 admin；学生/教师/未登录 401/403）：
  - 用户数按学生/教师/管理员分组；面试场次按状态（created/in_progress/completed/evaluated）、模式（text/voice）、难度分组
  - 各岗位场次数、已评估数、报告数、平均总分与平均内容分
  - 评估报告数量、平均总分/内容分/表达分（表达分仅统计有语音数据的报告）与等级分布
  - 常见短板：聚合 `diagnoses` 中 `weak_skill_nodes` 与 `weak_dimensions` 的出现次数、平均失分率/平均分（前 5），并标注基于多少份诊断
  - 题库/知识文档/知识片段/资源数量、诊断数、计划数、任务完成数、复测场数；全部来自真实数据库查询
- 模型配置 `GET/PUT /api/v1/admin/model-config`（仅 admin）：
  - GET 返回三个 provider 的登记配置与 `key_source`（`.env（只读）`）、`api_key_configured`、`key_note`（是否占位符、本地模型/降级模式说明）与 `runtime`（当前进程从 .env 读取的生效参数：模型名、base_url、温度/超时/mode/dim 等，**不返回任何密钥明文**）
  - PUT 支持批量更新 model_name、base_url、quota（非负整数或 null 不限）、degrade_policy（JSON 对象）、is_active；未知 provider 404 `MODEL_CONFIG_NOT_FOUND`，非法值 422；每次实际变更写入 `audit_logs`（`model_config_update`，包含字段前后值与 provider，不含密钥）
  - 接口/README 明确说明：密钥只读自 `.env`；本表登记模型名/接口/配额/降级策略并审计，运行时生效值以各条目 `runtime` 为准
- 审计日志 `GET /api/v1/admin/audit-logs`（仅 admin）：支持 `action`、`user_id`、`page`、`page_size`（1–100）筛选与分页；返回操作者姓名/邮箱/角色、动作、详情 JSON、时间，以及全部可选动作列表；不返回密码或 `.env` 密钥
- 数据删除 `DELETE /api/v1/me/data`（登录用户删除本人数据）：
  - 先按本人全部 `answer_audio_path` 删除私有卷中对应加密音频文件，再删除本人全部面试会话（级联问答/评估/报告）、短板诊断与练习计划（级联任务）；账号资料保留，审计日志保留
  - 返回实际删除计数（sessions/turns/evaluations/reports/diagnoses/plans/plan_tasks/audio_files_found/audio_files_deleted）；写审计 `me_data_delete`；删除后报告/会话接口返回 404、反馈接口回到不足 2 场状态
  - 个人中心 `/me` 提供「删除我的面试数据」确认弹窗与删除统计展示
- 备份脚本 `scripts/backup_db.sh`：读取本地 `.env` 的库名/用户，`docker compose exec -T db pg_dump --no-owner --no-privileges | gzip` 输出到 `backups/mock_interview-时间戳.sql.gz`（`backups/` 已 gitignore）；README 提供恢复命令；音频私有卷 `audio_data` 需由运维单独加密备份
- 降级全链路与审计可见性：
  - LLM 未配置或调用失败：开场/过渡使用模板话术、追问使用规则回退（`source=fallback_rule/rule`）、内容评分重试 1 次后降级规则评分（`scoring_llm/llm_request_failed`），报告仍生成且逐维带证据并明示降级
  - ASR 关闭或异常：语音上传返回 `text_fallback`、不保存音频、会话标记 `asr/asr_unavailable`，自动切换文字继续完成并生成报告
  - Embedding 检索失败：RAG 跳过，追问与评分仅基于参考要点（`rag/embedding_unavailable`、`scoring_rag/embedding_unavailable`），报告 `rag_available=false`
  - `session_create`、`followup_decision`、`session_evaluate` 审计详情记录会话 `degraded_events` 及 `llm_fallback_used/rag_available`；`asr_degraded` 单独审计；前端会话/回放/报告页明示所有降级原因
  - 教师端 `/teacher/class-summary` 继续只返回 `class_name/student_count/major_breakdown`，不含姓名、学号、邮箱与音频
- 前端 `/admin` 系统管理页：统计卡片、岗位分布与等级分布、常见短板、三 provider 模型配置表单（保存后自动刷新审计）、审计日志动作筛选与分页、备份命令与降级/删除说明；非管理员显示无权访问；个人中心数据删除弹窗；导航/首页/个人中心文案更新为阶段 7

本阶段**不包含**：阶段 8 的完整测试用例表、演示数据预置、演示脚本与论文材料整理。

## 当前阶段（阶段 8）测试与答辩准备

- 测试报告 `TEST_REPORT.md`：
  - 全量回归：阶段 8 综合脚本 62/62（账号与 RBAC、岗位题库与知识库、语音链路、评估与报告、安全测试、闭环反馈、模拟面试、系统管理）；并汇总阶段 5–7 验收记录
  - §11 评分合理性验证：`backend/app/scripts/validate_scoring.py` 在真实题库 5 题上构造高/中/低三档回答，高>中>低 5/5（平均 96.1 / 56.8 / 24.5）；同一回答重复 3 次最大分差 0.0（明确标注为规则降级评分器结果，不代表 LLM 路径）；两维故意拉开的对照回答展示维度区分（技术要点型 技术正确性 95.0 vs 逻辑严谨性 77.5；结构堆砌型 逻辑严谨性 75.0 vs 技术正确性 30.0）
  - 降级测试：LLM/Embedding/ASR 三类分别独立故障注入，会话 #22/#23/#24 分别 9/9、8/8、8/8 通过，均完成面试并生成报告，降级事件入会话/报告/审计与前端明示
  - 安全测试：RBAC 越权、未授权录音、加密音频回放权限、删除数据后音频文件不存在、bcrypt 密码、仓库无密钥/录音/数据库/备份入库
  - 配置驱动：仅经管理端 API 新增第三岗位（技能节点 + 7 维能力 + 题目）→ 学生建场→作答→4 维报告（42.6）→ 回放→清理，零代码改动
  - 如实限制：未配置真实 DeepSeek Key（LLM 在线路径）与云端 ASR Key；Chrome 授权弹窗/取消/同意与 MediaRecorder 可用性已测，真实硬件麦克风采集需在有麦克风的桌面 Chrome 复核（阶段 4 已用 Web Audio 注入流验证真实上传链路）
- 演示数据预置 `backend/app/scripts/seed_demo.py`：为学生 `student@example.com` 预置 #17 前测（26.4）、#18 平行复测（96.1，`is_retest_of=17`，提升 +69.7）、#19 第三场（56.8），并生成诊断（依据最近 2 场 #18/#19）与练习计划；幂等可重复执行
- 答辩演示脚本 `DEMO_SCRIPT.md`：0:00–10:00 逐段时间表、页面路径、操作步骤、讲解要点与应急降级预案
- 最终审核清单：`TEST_REPORT.md` 第 9–10 节逐项对照设计书 §12（13 项）与 §1（20 条），并如实标注未验证事项
- 版本：`/health` 返回 `version=0.9.0`；迁移保持 `0007_admin (head)`

本阶段**不包含**：论文正文、文献综述、开题报告与外文翻译等论文侧材料（不在本系统仓库范围）。

## 核心接口

### 模拟面试与语音（阶段 3–4，登录后访问且仅本人）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/sessions` | 建场并组卷，body：`{position_id, difficulty, question_count, duration_limit?, interviewer_style, mode}`；`mode` 支持 `text` / `voice` |
| GET | `/api/v1/sessions/{id}` | 会话详情与当前待答题；语音转写待确认时返回 `status=transcribed`、`answer_text`、`asr_raw_text`、`speech_features` |
| POST | `/api/v1/sessions/{id}/answer` | `application/json` `{answer_text}` 提交文字回答；`multipart/form-data` 上传 `audio` + `consent_audio=true` 进行语音转写 |
| POST | `/api/v1/sessions/{id}/answer/{turn_id}/correct-asr` | 修正/确认转写，body `{answer_text, confirm=true}`，返回更新后的特征与状态 |
| GET | `/api/v1/sessions/{id}/turns/{turn_id}/audio` | 鉴权解密回放录音（仅本人，教师 403） |
| POST | `/api/v1/sessions/{id}/next` | 追问 / 换题 / 结束决策，返回 `decision` 与更新后的会话 |
| POST | `/api/v1/sessions/{id}/finish` | 主动结束面试（幂等） |
| GET | `/api/v1/sessions/{id}/replay` | 回放（文字问答、语音转写、特征值、音频标记、决策依据） |
| GET | `/api/v1/me/sessions` | 本人面试列表 |

### 评分与报告（阶段 5，登录后访问且仅本人）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/sessions/{id}/evaluate` | 触发逐题逐维评分并生成报告（仅 `completed` 状态；幂等；未完成 409 `SESSION_NOT_COMPLETED`；无有效回答 400 `NO_ANSWERS`；教师/非本人 403） |
| GET | `/api/v1/sessions/{id}/report` | 获取评估报告：总分/等级、7 维或 4 维分数、权重、同岗位均值快照、逐轮逐维评分与依据、降级事件；未生成 404 `REPORT_NOT_FOUND` |
| GET | `/api/v1/sessions/{id}/report/export` | 导出报告：`format=markdown`（默认）或 `format=pdf`，返回附件 `report-{id}.md/.pdf`；其它格式 400 `UNSUPPORTED_EXPORT_FORMAT` |

### 闭环反馈（阶段 6，登录后访问且仅本人学生账号）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/feedback/diagnosis` | 短板诊断（可选 `position_id`；需该岗位最近 2 场已评估，否则 409 `INSUFFICIENT_EVALUATED_SESSIONS`） |
| GET | `/api/v1/feedback/recommendations` | 按短板节点返回资源推荐与真实失分率推荐理由 |
| GET | `/api/v1/feedback/plan` | 获取最新一周练习计划（未生成 404 `PLAN_NOT_FOUND`） |
| POST | `/api/v1/feedback/plan` | 生成当前周练习计划，body 可选 `{position_id}`；同周同岗位幂等 |
| PATCH | `/api/v1/feedback/plan/tasks/{id}` | 勾选/取消任务完成，body `{done: true|false}`；仅计划所有者可操作 |
| GET | `/api/v1/feedback/growth` | 成长曲线：历次总分序列与首场/最近场雷达数据（7 维标签，缺失为 null） |
| POST | `/api/v1/feedback/retest` | 以前测场次创建平行复测场，body `{pre_session_id}`；返回新场次与每题平行匹配结果 |
| GET | `/api/v1/feedback/retest/compare` | 复测对比，query `pre`、`post`；返回总分与各维提升幅度、平行题目与解读说明 |

### 系统管理（阶段 7，仅 admin，除 DELETE /me/data 为本人）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/admin/stats` | 管理员统计：用户、场次/岗位分布、平均分、等级分布、常见短板、题库/知识库与闭环数据 |
| GET | `/api/v1/admin/model-config` | 模型配置列表：provider/model/base_url/quota/degrade_policy/is_active、密钥配置状态与运行时参数（不返回密钥明文） |
| PUT | `/api/v1/admin/model-config` | 更新模型配置登记，body `{items:[{provider, model_name?, base_url?, quota?, degrade_policy?, is_active?}]}`；写入 `model_config_update` 审计 |
| GET | `/api/v1/admin/audit-logs` | 审计日志查询，query `action`、`user_id`、`page`、`page_size`（≤100） |
| DELETE | `/api/v1/me/data` | 删除本人全部面试数据、评估报告、诊断、练习计划与加密音频文件（账号与审计日志保留） |

### 岗位与知识库（阶段 2，登录后访问）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/positions` | 岗位列表（非管理员仅返回启用岗位） |
| GET | `/api/v1/positions/{id}/skill-tree` | 嵌套技能树、节点权重与总节点数 |
| GET | `/api/v1/positions/{id}/competency` | 7 维能力模型、权重与 1/3/5 档锚点 |
| POST | `/api/v1/knowledge/search` | 语义检索，body：`{position_id, query, top_k}` |

### 管理端（仅 admin）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST / PUT / DELETE | `/api/v1/admin/positions`、`/admin/positions/{id}` | 岗位 CRUD（删除级联技能树/题库/知识库/资源） |
| POST / PUT / DELETE | `/api/v1/admin/positions/{id}/skill-nodes`、`/admin/skill-nodes/{id}` | 技能节点 CRUD，阻止循环父子关系 |
| POST / PUT / DELETE | `/api/v1/admin/positions/{id}/competency`、`/admin/competency/{id}` | 能力维度 CRUD |
| GET / POST / PUT / DELETE | `/api/v1/admin/questions`、`/admin/questions/{id}` | 题库 CRUD 与筛选（position_id、category、difficulty 等） |
| POST | `/api/v1/admin/questions/import` | 批量导入：`application/json` 或 `text/csv`，全量校验通过后写入 |
| GET / POST / PUT / DELETE | `/api/v1/admin/resources`、`/admin/resources/{id}` | 资源池 CRUD |
| POST | `/api/v1/admin/knowledge/import` | 导入单篇文档，切分后向量化并替换同岗位同名文档 |

题目 JSON 导入格式见 `backend/templates/questions_import.json`；CSV 使用表头：

```text
position_code,skill_node_path,category,difficulty,stem,reference_points,followup_hints
```

其中 `reference_points` 与 `followup_hints` 用 `|` 分隔，`skill_node_path` 使用技能树路径（例如 `并发编程/线程与锁`）。

## 验收示例

SQL 查看两岗位题库四类计数：

```bash
docker compose exec db psql -U postgres -d mock_interview -c "SELECT p.code, COUNT(*) FILTER (WHERE q.category='tech') AS tech, COUNT(*) FILTER (WHERE q.category='project') AS project, COUNT(*) FILTER (WHERE q.category='scenario') AS scenario, COUNT(*) FILTER (WHERE q.category='behavior') AS behavior, COUNT(*) AS total FROM positions p JOIN questions q ON q.position_id=p.id GROUP BY p.code ORDER BY p.code;"
```

检索样例（需先登录获取 Token）：

```bash
TOKEN=$(curl -sS -X POST http://localhost:8100/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"account":"student@example.com","password":"Student@123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -sS -X POST http://localhost:8100/api/v1/knowledge/search \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"position_id":1,"query":"HashMap 扩容 红黑树 负载因子","top_k":3}'
```

CSV 批量导入示例：

```bash
ADMIN_TOKEN=$(curl -sS -X POST http://localhost:8100/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"account":"admin@example.com","password":"Admin@123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -sS -X POST http://localhost:8100/api/v1/admin/questions/import \
  -H "Content-Type: text/csv" \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  --data-binary @backend/templates/questions_import.csv
```

创建一场 6 题文字模拟面试并提交一次回答：

```bash
TOKEN=$(curl -sS -X POST http://localhost:8100/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"account":"student@example.com","password":"Student@123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
SESSION=$(curl -sS -X POST http://localhost:8100/api/v1/sessions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"position_id":1,"difficulty":"medium","question_count":6,"duration_limit":1500,"interviewer_style":"专业","mode":"text"}')
echo "$SESSION" | python -c "import sys,json;d=json.load(sys.stdin);print('session_id=',d['id'],'turn_id=',d['current_turn']['id'])"
```

验证 SQL（题目计划、追问次数、审计日志示例）：

```bash
docker compose exec db psql -U postgres -d mock_interview -c "SELECT id, jsonb_array_length(question_plan) AS plan_count, status FROM interview_sessions ORDER BY id DESC LIMIT 5;"
docker compose exec db psql -U postgres -d mock_interview -c "SELECT session_id, question_index, count(*) FILTER (WHERE is_followup) AS followups FROM interview_turns GROUP BY session_id, question_index ORDER BY session_id DESC, question_index LIMIT 12;"
docker compose exec db psql -U postgres -d mock_interview -c "SELECT action, count(*) FROM audit_logs GROUP BY action ORDER BY action;"
```

评估与导出示例（先完成一场面试，`SESSION_ID` 替换为实际场次编号，例如 1）：

```bash
curl -sS -X POST http://localhost:8100/api/v1/sessions/1/evaluate \
  -H "Authorization: Bearer $TOKEN"
curl -sS http://localhost:8100/api/v1/sessions/1/report \
  -H "Authorization: Bearer $TOKEN"
curl -sS -OJ "http://localhost:8100/api/v1/sessions/1/report/export?format=pdf" \
  -H "Authorization: Bearer $TOKEN"
curl -sS -OJ "http://localhost:8100/api/v1/sessions/1/report/export?format=markdown" \
  -H "Authorization: Bearer $TOKEN"
```

验证 SQL（逐维评估条数、报告、审计与同岗位均值快照示例）：

```bash
docker compose exec db psql -U postgres -d mock_interview -c "SELECT dimension, count(*), count(*) FILTER (WHERE evidence LIKE '%回答原句%') AS with_quote FROM evaluations GROUP BY dimension ORDER BY dimension;"
docker compose exec db psql -U postgres -d mock_interview -c "SELECT session_id, total_score, grade, peer_avg_snapshot->>'sample_size' AS peer_samples FROM reports ORDER BY session_id;"
docker compose exec db psql -U postgres -d mock_interview -c "SELECT action, count(*) FROM audit_logs WHERE action='session_evaluate' GROUP BY action;"
```

闭环反馈示例（需该学生同一岗位至少有 2 场已评估面试；`PRE_SESSION_ID` 替换为已评估场次）：

```bash
curl -sS "http://localhost:8100/api/v1/feedback/diagnosis?position_id=1" \
  -H "Authorization: Bearer $TOKEN"
curl -sS "http://localhost:8100/api/v1/feedback/recommendations?position_id=1" \
  -H "Authorization: Bearer $TOKEN"
curl -sS -X POST "http://localhost:8100/api/v1/feedback/plan" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"position_id":1}'
curl -sS "http://localhost:8100/api/v1/feedback/growth?position_id=1" \
  -H "Authorization: Bearer $TOKEN"
curl -sS -X POST "http://localhost:8100/api/v1/feedback/retest" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"pre_session_id":1}'
curl -sS "http://localhost:8100/api/v1/feedback/retest/compare?pre=1&post=2" \
  -H "Authorization: Bearer $TOKEN"
```

验证 SQL（诊断、计划、复测与审计示例）：

```bash
docker compose exec db psql -U postgres -d mock_interview -c "SELECT id, user_id, position_id, based_on_sessions, jsonb_array_length(weak_skill_nodes) AS weak_nodes, jsonb_array_length(weak_dimensions) AS weak_dims FROM diagnoses ORDER BY id;"
docker compose exec db psql -U postgres -d mock_interview -c "SELECT p.id, p.user_id, p.position_id, p.week_start, count(t.id) AS tasks, count(t.id) FILTER (WHERE t.done_at IS NOT NULL) AS done FROM practice_plans p LEFT JOIN plan_tasks t ON t.plan_id = p.id GROUP BY p.id ORDER BY p.id;"
docker compose exec db psql -U postgres -d mock_interview -c "SELECT id, user_id, position_id, mode, difficulty, question_count, is_retest_of, status FROM interview_sessions WHERE is_retest_of IS NOT NULL ORDER BY id;"
docker compose exec db psql -U postgres -d mock_interview -c "SELECT action, count(*) FROM audit_logs WHERE action LIKE 'feedback_%' GROUP BY action ORDER BY action;"
```

系统管理与备份示例（管理员 Token）：

```bash
ADMIN_TOKEN=$(curl -sS -X POST http://localhost:8100/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"account":"admin@example.com","password":"Admin@123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -sS http://localhost:8100/api/v1/admin/stats -H "Authorization: Bearer $ADMIN_TOKEN"
curl -sS http://localhost:8100/api/v1/admin/model-config -H "Authorization: Bearer $ADMIN_TOKEN"
curl -sS "http://localhost:8100/api/v1/admin/audit-logs?page=1&page_size=20" -H "Authorization: Bearer $ADMIN_TOKEN"
# 备份数据库（输出到 backups/，该目录已 gitignore）
./scripts/backup_db.sh
# 删除当前登录学生的全部面试数据与加密音频（不可恢复）
curl -sS -X DELETE http://localhost:8100/api/v1/me/data -H "Authorization: Bearer $TOKEN"
```

验证 SQL（模型配置与删除审计示例）：

```bash
docker compose exec db psql -U postgres -d mock_interview -c "SELECT provider, model_name, base_url, quota, degrade_policy, is_active FROM model_configs ORDER BY id;"
docker compose exec db psql -U postgres -d mock_interview -c "SELECT action, count(*) FROM audit_logs GROUP BY action ORDER BY action;"
```

## 备份与数据删除

- 数据库备份：`./scripts/backup_db.sh [输出目录]`（默认 `backups/`），脚本通过 `docker compose exec -T db pg_dump ... | gzip` 生成 `mock_interview-YYYYMMDD-HHMMSS.sql.gz`；`gzip -t` 可校验压缩包，`gzip -dc` 应包含 `PostgreSQL database dump` 与各表 `CREATE TABLE`。
- 恢复示例（建议恢复到空库或确认覆盖前操作）：`gunzip -c backups/mock_interview-YYYYMMDD-HHMMSS.sql.gz | docker compose exec -T db psql -U postgres -d mock_interview`。
- 加密音频位于 Docker 卷 `audio_data`（容器内 `/data/audio`），不在数据库备份中；需要时由运维单独备份卷并对备份加密。`.env` 与 `backups/` 均已在 `.gitignore` 中，禁止入库。
- 本人数据删除：`DELETE /api/v1/me/data` 先删除本人关联的加密音频文件，再删除会话（级联问答/评估/报告）、诊断与练习计划；账号资料与审计日志保留，操作写入 `me_data_delete` 审计。个人中心提供同样的确认弹窗入口。

## 真实模式配置步骤（DeepSeek / BGE-M3 / ASR）

1. 准备本地 `.env`（从 `.env.example` 复制；`.env` 已被 `.gitignore` 忽略，禁止提交真实密钥）：
   - 对话与内容评分：设置 `DEEPSEEK_API_KEY=<真实 DeepSeek Key>`，`DEEPSEEK_BASE_URL=https://api.deepseek.com`，`DEEPSEEK_MODEL=deepseek-chat`，`DEEPSEEK_TEMPERATURE=0.1`（留空或占位符则显式规则降级）。
   - Embedding：`EMBEDDING_MODE=bge_http`，`EMBEDDING_MODEL=BAAI/bge-m3`，`EMBEDDING_BASE_URL=<BGE-M3 HTTP 服务地址，例如 http://host.docker.internal:8002>`，`EMBEDDING_API_KEY=<内部 token>`，`EMBEDDING_DIM=1024`；无本地服务时可用 `EMBEDDING_MODE=hash` 开发降级（报告与页面会标注“降级：哈希检索”）。
   - ASR：`ASR_MODE=whisper_local`（`ASR_MODEL=small`，首次下载缓存到 `asr_models` 卷）或 `ASR_MODE=openai` + `ASR_BASE_URL`/`ASR_API_KEY`；`ASR_MODE=disabled` 时语音上传自动切文字兜底。
   - 若切换了 Embedding provider，重新运行 `docker compose exec api python -m app.scripts.seed_catalog` 以对齐向量模型。
2. 重启容器：`docker compose up -d --force-recreate api`，确认 `curl -s http://localhost:8100/health` 返回 `version=0.9.0`。
3. 管理员检查：访问 `/admin` 的“模型配置”或 `GET /api/v1/admin/model-config`，确认 `deepseek.api_key_configured=true`、`runtime.configured=true`、Embedding 与 ASR 模式符合预期（接口不返回密钥明文）。
4. 运行真实链路：`student@example.com` 新建语音/文字场次完成作答→追问→评估→报告→闭环；`audit_logs` 中 `action=llm_call` 记录每次实际模型调用（purpose=opening/transition/followup_decision/content_scoring、model、success、latency_ms、prompt_version、temperature、attempts/error），逐题评分参数、ASR 转写与特征、evidence 原句/要点/检索片段编号分别存档于 `evaluations`、`interview_turns`。
5. 复跑验证：`docker compose exec api python -m app.scripts.validate_scoring`（真实 Key 下会走 LLM 路径，如实记录排序、重复一致性与维度区分结果）。

## LLM 与降级模式

- 配置 `DEEPSEEK_API_KEY`（真实 Key 只放本地 `.env`）后，开场/过渡语与追问决策调用 DeepSeek OpenAI 兼容接口，要求返回严格 JSON；
- 未配置 Key（占位符或空）或请求失败时，自动使用模板开场/过渡语和基于参考要点覆盖率的规则追问，并在会话 `degraded_events`、回放页与前端答题页明确提示“当前处于降级模式”；
- 追问判定规则：参考要点覆盖率 < 60% 或回答出现可深挖关键词 → 追问；单题最多 2 次；RAG 检索片段随判定结果写入 `audit_logs.retrieved_chunk_ids`；
- 阶段 3 验收环境未提供真实 DeepSeek Key，因此完整流程以规则降级模式验证；LLM 调用代码路径已按 OpenAI 兼容协议实现，后续配置 Key 即可启用。
- 阶段 5 内容评分复用同一 DeepSeek 客户端（`temperature=0.1`、`prompt_version=content-score-v1`），一次只评一个维度，要求返回 `{score, evidence, hit_points, miss_points}` 且 `evidence` 必须引用回答原句；校验失败或请求失败重试 1 次后降级为规则评分（`rule-fallback-v1` / `rule-content-v1` / `temperature=0.0`），并记录 `scoring_llm` 降级事件；RAG 检索失败时记录 `scoring_rag` 事件并仅依据回答与参考要点评分
- 阶段 5 验收环境同样未配置真实 DeepSeek Key，评分报告以规则降级路径完整验证；表达 3 维始终由语音原始特征规则映射（`rule-expression-v1` / `expr-map-v1`），不依赖 LLM
- 阶段 7 对降级全链路做了故障注入验证：临时设置无效 `DEEPSEEK_API_KEY` 与不可达 `DEEPSEEK_BASE_URL`（模拟 LLM 请求失败）、不可达 `EMBEDDING_BASE_URL`（模拟 RAG 不可用）、`ASR_MODE=disabled`（模拟 ASR 关闭）后完成文字与语音面试并评估：会话 `degraded_events`、报告与审计均记录对应事件，面试与报告仍可完成；恢复 `.env` 后 `GET /admin/model-config` 重新显示真实密钥/模式状态

## Embedding 配置

| `EMBEDDING_MODE` | 说明 |
|---|---|
| `hash`（默认） | 1024 维字符 n-gram 哈希向量，纯本地无依赖，适合开发演示；数据库记录模型名为 `dev-hash-1024`，不冒充 BGE-M3 |
| `bge_http` | 调用本地 BGE-M3 HTTP 服务：`POST {EMBEDDING_BASE_URL}/embed`，header `X-Internal-Token: {EMBEDDING_API_KEY}`，body `{"texts":[...],"normalize":true}`，返回 `{"vectors":[[...]]}`；模型名记录为 `EMBEDDING_MODEL` |
| `openai` | 调用 OpenAI 兼容接口：`POST {EMBEDDING_BASE_URL}/embeddings`，Bearer 鉴权，body `{"model":..., "input":[...]}` |

切换 provider 后需重新运行 `seed_catalog`；脚本发现模型名或切片内容变化会重新向量化，未变化则跳过。检索只匹配当前 `embedding_client.model_id` 的片段，避免混用不同向量空间。

## 目录结构

```text
mock-interview-system/
├── backend/
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── 0001_create_users.py
│   │       ├── 0002_catalog_knowledge.py
│   │       ├── 0003_interview.py     # 会话、问答流水、审计日志
│   │       ├── 0004_voice.py         # 语音转写状态与音频 MIME 类型
│   │       ├── 0005_evaluation.py    # 逐维评估记录与报告
│   │       ├── 0006_feedback.py      # 短板诊断、练习计划与任务
│   │       └── 0007_admin.py         # 模型配置登记表
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── admin_catalog.py      # 岗位/技能节点/能力维度 CRUD
│   │   │   ├── admin_content.py      # 题库/导入/资源/知识导入
│   │   │   ├── admin_system.py       # 统计、模型配置、审计日志
│   │   │   ├── auth.py
│   │   │   ├── deps.py
│   │   │   ├── evaluation.py         # 触发评估、报告查询、Markdown/PDF 导出
│   │   │   ├── feedback.py           # 诊断、推荐、计划、成长曲线、复测与对比
│   │   │   ├── health.py
│   │   │   ├── knowledge.py          # 知识检索
│   │   │   ├── me.py
│   │   │   ├── positions.py          # 岗位/技能树/能力模型读取
│   │   │   ├── router.py
│   │   │   ├── sessions.py           # 建场、作答、追问决策、结束与回放
│   │   │   ├── teacher.py
│   │   │   └── users.py
│   │   ├── core/
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   ├── models.py
│   │   │   └── session.py
│   │   ├── schemas/
│   │   │   ├── auth.py
│   │   │   ├── catalog.py
│   │   │   ├── common.py
│   │   │   ├── evaluation.py         # 逐题评分与报告响应模型
│   │   │   ├── feedback.py           # 诊断/推荐/计划/成长/复测对比响应模型
│   │   │   ├── system.py             # 管理统计/模型配置/审计/删除响应模型
│   │   │   └── interview.py          # 会话/作答/决策/回放模型
│   │   ├── seed_data/
│   │   │   ├── java_catalog.py / java_questions.py / java_knowledge.py
│   │   │   ├── frontend_catalog.py / frontend_questions.py / frontend_knowledge.py
│   │   │   └── common.py
│   │   ├── services/
│   │   │   ├── catalog_import.py     # CSV 解析与技能路径解析
│   │   │   ├── chunking.py           # 300-600 字切分、50 字重叠
│   │   │   ├── embedding.py          # BGE-M3 / OpenAI / hash
│   │   │   ├── knowledge.py          # 入库与余弦检索
│   │   │   ├── llm.py                # DeepSeek OpenAI 兼容客户端
│   │   │   ├── followup.py           # 要点覆盖启发式与追问提示
│   │   │   ├── interview.py          # 组卷、状态机、计时、回放、语音作答
│   │   │   ├── asr.py                # faster-whisper / OpenAI 兼容 ASR
│   │   │   ├── audio_processing.py   # ffmpeg 解码为 16k PCM
│   │   │   ├── audio_storage.py      # Fernet 加密私有音频存储
│   │   │   ├── speech_features.py    # 语速/停顿/静默率/填充词特征
│   │   │   ├── scoring_engine.py     # 内容 4 维 LLM/规则评分与表达 3 维映射
│   │   │   ├── evaluation.py         # 逐题评估编排、权重归一、同岗位均值与反馈
│   │   │   ├── report_export.py      # Markdown 与 reportlab PDF 报告导出
│   │   │   ├── feedback.py           # 短板诊断、资源推荐、周计划、成长曲线与复测
│   │   │   └── system_admin.py       # 统计、模型配置、审计查询与本人数据删除
│   │   └── scripts/
│   │       ├── seed_users.py
│   │       ├── seed_catalog.py
│   │       ├── seed_demo.py          # 3 场演示数据（含平行复测）与诊断/计划
│   │       └── validate_scoring.py   # 评分合理性验证（三档排序/重复/维度区分）
│   ├── templates/
│   │   ├── questions_import.json
│   │   └── questions_import.csv
│   ├── entrypoint.sh
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .dockerignore
├── frontend/
│   ├── app/
│   │   ├── login/page.tsx
│   │   ├── register/page.tsx
│   │   ├── me/page.tsx
│   │   ├── positions/page.tsx        # 岗位库、技能树、能力模型、知识检索
│   │   ├── interview/
│   │   │   ├── page.tsx              # 面试配置与最近场次
│   │   │   └── [id]/
│   │   │       ├── page.tsx          # 答题、计时、追问、断点续面、生成评估
│   │   │       ├── replay/page.tsx   # 问答回放与语音特征
│   │   │       └── report/page.tsx   # 评估报告、雷达图、同岗位均值、导出与复测入口
│   │   ├── feedback/
│   │   │   ├── page.tsx              # 闭环反馈：诊断/推荐/计划/成长曲线/复测
│   │   │   └── retest/page.tsx       # 复测对比页
│   │   ├── admin/page.tsx            # 系统管理：统计/模型配置/审计/备份说明
│   │   ├── page.tsx
│   │   ├── layout.tsx
│   │   ├── globals.css
│   │   └── icon.svg
│   ├── components/SiteHeader.tsx
│   ├── lib/api.ts
│   ├── lib/auth.ts
│   ├── public/
│   ├── Dockerfile
│   ├── next.config.ts
│   ├── package.json
│   ├── package-lock.json
│   ├── postcss.config.mjs
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   └── .dockerignore
├── scripts/
│   └── backup_db.sh                  # PostgreSQL pg_dump + gzip 备份脚本
├── TEST_REPORT.md                    # 阶段 8 测试报告、评分验证与审核清单
├── DEMO_SCRIPT.md                    # 10 分钟答辩演示脚本
├── .env.example
├── .gitignore
├── .gitattributes
├── docker-compose.yml
├── README.md
└── STAGE_LOG.md
```

## 环境变量

复制 `.env.example` 为 `.env` 后按需修改；`.env` 已被 `.gitignore` 忽略，禁止提交。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `APP_ENV` | `development` | 后端运行环境标识 |
| `CORS_ORIGINS` | `http://localhost:3000` | 允许的前端来源，多个用逗号分隔 |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8100` | 浏览器访问 API 的地址 |
| `API_INTERNAL_URL` | Compose 中为 `http://api:8000` | 前端服务端请求 API 的内部地址 |
| `WEB_PORT` / `API_PORT` / `POSTGRES_PORT` | `3000` / `8100` / `5433` | 宿主机映射端口（容器内部为 `3000` / `8000` / `5432`） |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | 本地开发默认值 | 数据库账号、密码与库名 |
| `JWT_SECRET` | 占位符（至少 32 字符） | JWT 签名密钥，本地 `.env` 必须替换为随机值 |
| `JWT_EXPIRE_MINUTES` | `1440` | JWT 有效期（分钟），最大 1440 |
| `SEED_DEMO_ACCOUNTS` | `true` | API 启动时是否写入/重置演示账号 |
| `EMBEDDING_MODE` | `hash` | `hash` / `bge_http` / `openai` |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | 向量模型名，写入 `embedding_model` 字段 |
| `EMBEDDING_BASE_URL` | 空 | BGE-M3 或 OpenAI 兼容服务地址 |
| `EMBEDDING_API_KEY` | 占位符 | BGE 内部 token 或 Embedding API Key |
| `EMBEDDING_DIM` | `1024` | 向量维度，需与模型输出一致 |
| `EMBEDDING_TIMEOUT_SECONDS` | `180` | 单次 Embedding 请求超时 |
| `KNOWLEDGE_CHUNK_SIZE` / `OVERLAP` / `MIN_SIZE` | `450` / `50` / `310` | 知识切片目标长度、重叠与最小长度（上限 600） |
| `KNOWLEDGE_MIN_SIMILARITY` | `0.35` | 知识检索与 RAG 引用的最低余弦相似度阈值；低于阈值的结果不返回、不进入评分/追问提示词 |
| `DEEPSEEK_API_KEY` | 占位符 | DeepSeek API Key；空或占位符时显式启用规则降级 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | OpenAI 兼容接口地址 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 对话模型名 |
| `DEEPSEEK_TIMEOUT_SECONDS` | `30` | LLM 请求超时（秒） |
| `DEEPSEEK_TEMPERATURE` | `0.1` | 追问/过渡语生成温度 |
| `ASR_MODE` | `disabled` | `disabled` / `whisper_local` / `openai` |
| `ASR_MODEL` | `small` | 本地 faster-whisper 模型或兼容 API 模型名 |
| `ASR_BASE_URL` | 空 | OpenAI 兼容 `/audio/transcriptions` 服务地址 |
| `ASR_API_KEY` | 占位符 | 云端 ASR API Key |
| `ASR_LANGUAGE` | `zh` | 识别语言 |
| `ASR_TIMEOUT_SECONDS` | `180` | 云端 ASR 请求超时 |
| `ASR_DEVICE` / `ASR_COMPUTE_TYPE` | `cpu` / `int8` | 本地 faster-whisper 设备与精度 |
| `ASR_MODEL_DIR` | `/models/whisper` | 本地模型缓存目录（Compose 卷 `asr_models`） |
| `AUDIO_STORAGE_DIR` | `/data/audio` | 加密音频私有目录（Compose 卷 `audio_data`） |
| `AUDIO_ENCRYPTION_KEY` | 占位符 | Fernet 密钥；占位符/空时从 `JWT_SECRET` 派生本地密钥 |
| `AUDIO_MAX_BYTES` | `20971520` | 单次录音上传上限（20MB） |
| `PIP_INDEX_URL` | `https://mirrors.aliyun.com/pypi/simple/` | 后端镜像构建时的 pip 源（仅构建阶段） |
| `NODE_IMAGE` / `NPM_REGISTRY` | `node:22-alpine` / `https://registry.npmjs.org/` | 前端镜像构建基础镜像与 npm 源（仅构建阶段，可选） |

所有密钥只放在本地 `.env`，仓库只保留 `.env.example`。

## 本地开发（不使用 Docker 运行应用）

后端（需本地 PostgreSQL 16 + pgvector，`DATABASE_URL` 指向对应库；Embedding 按上文配置）：

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate    # Linux/macOS 使用 source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.scripts.seed_users
python -m app.scripts.seed_catalog
python -m app.scripts.seed_demo
uvicorn app.main:app --reload --port 8100
```

前端（另开终端）：

```bash
cd frontend
npm install
npm run dev
```

默认访问 `http://localhost:3000`，浏览器会请求 `http://localhost:8100/api/v1/...`。

## 数据安全约定

- `.env`、录音与音频文件、数据库文件、备份文件均已写入 `.gitignore`
- 密码仅保存 bcrypt 加盐哈希（`$2b$12$...`），接口响应不返回 `password_hash`
- JWT 仅包含 `sub`、`role`、`iat`、`exp`，服务端每次请求按用户 ID 回查数据库角色
- 公开注册固定创建学生角色，客户端无法提交 `role` 提权
- 教师只能访问本班聚合数据；个人资料、面试会话与回放均执行归属校验，教师访问学生面试/回放返回 403
- 管理端 CRUD/导入全部要求 admin 角色，批量导入先全量校验再写入，避免部分成功
- 面试决策与原因写入 `audit_logs`，包含覆盖率、要点命中/缺失、来源与检索片段 ID，不记录明文密码
- 录音前必须明确授权（`consent_audio=true` 才处理）；音频使用 Fernet（AES）加密存放于私有卷，不在静态目录暴露；回放只允许本人鉴权访问，教师与其他账号返回 403
- ASR 关闭或异常时不保存音频，自动切换文字作答并在会话/前端明确提示
- 评估报告、逐题评分与导出接口仅创建本场面试的学生本人可访问；教师访问返回 403，管理员/其他学生因非本人返回 403，未登录返回 401
- 闭环反馈所有接口仅学生本人可用：教师与管理员 403；诊断、计划仅聚合本人数据；任务修改与前测/后测对比校验归属；他人任务/场次 403；不返回其他学生明细
- 系统管理统计、模型配置与审计日志仅 admin 可访问（学生/教师 403）；模型配置接口只返回密钥是否配置，不返回 `.env` 中任何密钥明文；`DELETE /me/data` 仅删除当前用户本人数据，删除前先清理私有卷加密音频文件，操作不可恢复并写入审计；教师汇总接口仍仅返回班级聚合信息
- 文字作答场次的表达 3 维明确标注「无语音数据」，不以默认分或编造分填充；规则降级评分在会话、报告与导出中明确标注模型名、提示词版本与温度
- 演示账号密码仅用于本地验收，部署前必须关闭种子并修改
## 测试

验收测试在 `tests/`，一条命令可跑（仓库根目录执行）：

```bash
python3 tests/run_tests.py        # 纯标准库运行器，无需装任何依赖
python3 -m pytest tests/ -q       # 已装 pytest 时等价
```

覆盖：种子数据静态校验（两岗位题库四类配比、难度、知识库 chunks 按岗位 ≥100、技能树三级、资源类型）、评分引擎单元（evidence 子串校验、规则评分单调性、表达分、追问轮权重）、安全配置（docker-compose 默认口令、演示账号种子开关、DB 端口绑定）、口语化评分验收（六种回答用例）、API 路由静态检查。无数据库、无 Key 时也能跑：口语化评分整组 skip 并提示「待 Jun 本机配 Key 实测」，配好 `DEEPSEEK_API_KEY` 且装好后端依赖后自动实测；尚未修复的验收项会如实 skip 并写明原因（如待 P0-7），修复后自动转为真实断言，不写假通过。
