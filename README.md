# 大学生模拟面试智能评估与闭环反馈系统

面向 Java 后端与 Web 前端两个岗位，提供“模拟面试 — 智能评估 — 闭环反馈”的岗位配置驱动 Web 系统。

> 当前进度：**阶段 4 语音链路**。已实现账号与 RBAC、两岗位岗位题库与 BGE-M3 知识库、文字/语音模拟面试（录音授权、加密上传、ASR 转写与修正、表达特征提取、追问决策、断点续面、回放）；评分报告、闭环反馈与管理后台将在阶段 5–8 依次实施。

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
| 部署 | Docker Compose（db + api + web） |

## 快速开始

环境要求：Docker Desktop（含 Docker Compose v2）、可用端口 `3000`、`8100`、`5433`。宿主机端口可通过 `.env` 调整，容器内部仍使用 API `8000`、PostgreSQL `5432`。

```bash
cd mock-interview-system
cp .env.example .env
docker compose up --build -d
docker compose exec api python -m app.scripts.seed_catalog
```

说明：

- `docker compose up` 时 API 容器自动执行 `alembic upgrade head`，并在 `SEED_DEMO_ACCOUNTS=true` 时写入/重置演示账号。
- `seed_catalog` 写入两岗位、技能树、能力模型、题库、资源与知识库，可重复执行；内容未变化时不会重复向量化。
- `.env.example` 默认 `EMBEDDING_MODE=hash`（无外部模型即可运行，数据库会标注 `dev-hash-1024`）；使用真实 BGE-M3 请按下方“Embedding 配置”修改本地 `.env` 后重新执行 `seed_catalog`。
- `.env.example` 默认 `ASR_MODE=disabled`（语音上传自动切文字兜底）；使用本地 ASR 请设 `ASR_MODE=whisper_local`，首次识别会将 faster-whisper small（约 464MB）下载到 `asr_models` 卷；也可设 `ASR_MODE=openai` 并配置 `ASR_BASE_URL` / `ASR_API_KEY`。
- 音频加密密钥 `AUDIO_ENCRYPTION_KEY` 仅放本地 `.env`（Fernet key，可由 `base64.urlsafe_b64encode(secrets.token_bytes(32))` 生成）；缺失或为占位符时从 `JWT_SECRET` 派生本地密钥。

等待容器健康检查通过后访问：

| 服务 | 地址 | 预期 |
|---|---|---|
| 前端首页 | http://localhost:3000 | HTTP 200 |
| 岗位库页面 | http://localhost:3000/positions | 登录后查看岗位、技能树、能力模型与知识检索 |
| 登录页 / 个人中心 | http://localhost:3000/login、/me | 三账号统一入口 |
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

## 当前阶段（阶段 4）交付范围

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

本阶段**不包含**：表达 3 维评分映射、内容评分与报告、闭环反馈、音频删除接口与管理后台页面。删除接口与降级全链路按计划在阶段 5–7 完成。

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

## LLM 与降级模式

- 配置 `DEEPSEEK_API_KEY`（真实 Key 只放本地 `.env`）后，开场/过渡语与追问决策调用 DeepSeek OpenAI 兼容接口，要求返回严格 JSON；
- 未配置 Key（占位符或空）或请求失败时，自动使用模板开场/过渡语和基于参考要点覆盖率的规则追问，并在会话 `degraded_events`、回放页与前端答题页明确提示“当前处于降级模式”；
- 追问判定规则：参考要点覆盖率 < 60% 或回答出现可深挖关键词 → 追问；单题最多 2 次；RAG 检索片段随判定结果写入 `audit_logs.retrieved_chunk_ids`；
- 阶段 3 验收环境未提供真实 DeepSeek Key，因此完整流程以规则降级模式验证；LLM 调用代码路径已按 OpenAI 兼容协议实现，后续配置 Key 即可启用。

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
│   │       └── 0004_voice.py         # 语音转写状态与音频 MIME 类型
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── admin_catalog.py      # 岗位/技能节点/能力维度 CRUD
│   │   │   ├── admin_content.py      # 题库/导入/资源/知识导入
│   │   │   ├── auth.py
│   │   │   ├── deps.py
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
│   │   │   └── speech_features.py    # 语速/停顿/静默率/填充词特征
│   │   └── scripts/
│   │       ├── seed_users.py
│   │       └── seed_catalog.py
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
│   │   │       ├── page.tsx          # 答题、计时、追问、断点续面
│   │   │       └── replay/page.tsx   # 文字回放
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
- 演示账号密码仅用于本地验收，部署前必须关闭种子并修改
