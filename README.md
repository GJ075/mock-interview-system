# 大学生模拟面试智能评估与闭环反馈系统

面向 Java 后端与 Web 前端两个岗位，提供“模拟面试 — 智能评估 — 闭环反馈”的岗位配置驱动 Web 系统。

> 当前进度：**阶段 2 岗位题库与知识库**。已实现账号与 RBAC、两岗位完整配置（技能树、7 维能力模型、四类题库、资源池）、BGE-M3 + pgvector 知识库检索、管理端 CRUD 与 JSON/CSV 批量导入；模拟面试、评分、闭环反馈与管理后台将在阶段 3–8 依次实施。

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI（Python 3.12）+ SQLAlchemy async + Alembic |
| 前端 | Next.js 15 + TypeScript + Tailwind CSS |
| 数据库 | PostgreSQL 16 + pgvector 0.8 |
| 认证 | bcrypt 加盐密码哈希 + JWT（HS256，有效期 24 小时） |
| Embedding | BGE-M3（本地 HTTP 服务或 OpenAI 兼容 API）；无模型时可用 1024 维哈希开发降级 |
| 模型与语音（后续阶段接入） | DeepSeek、ASR |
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

## 当前阶段（阶段 2）交付范围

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

本阶段**不包含**：面试会话与组卷、录音/ASR、评分与报告、闭环反馈、管理后台统计与审计页面。面试会话表与完整回放按计划在阶段 3 实现。

## 核心接口

### 岗位与知识库（登录后访问）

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
│   │       └── 0002_catalog_knowledge.py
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
│   │   │   ├── sessions.py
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
│   │   │   └── common.py
│   │   ├── seed_data/
│   │   │   ├── java_catalog.py / java_questions.py / java_knowledge.py
│   │   │   ├── frontend_catalog.py / frontend_questions.py / frontend_knowledge.py
│   │   │   └── common.py
│   │   ├── services/
│   │   │   ├── catalog_import.py     # CSV 解析与技能路径解析
│   │   │   ├── chunking.py           # 300-600 字切分、50 字重叠
│   │   │   ├── embedding.py          # BGE-M3 / OpenAI / hash
│   │   │   └── knowledge.py          # 入库与余弦检索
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
| `DEEPSEEK_*`、`ASR_API_KEY` | 占位符 | 后续阶段接入模型与语音服务时使用 |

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
- 教师只能访问本班聚合数据；个人资料与音频访问均执行归属/角色校验
- 管理端 CRUD/导入全部要求 admin 角色，批量导入先全量校验再写入，避免部分成功
- 演示账号密码仅用于本地验收，部署前必须关闭种子并修改
