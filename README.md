# 大学生模拟面试智能评估与闭环反馈系统

面向 Java 后端与 Web 前端两个岗位，提供“模拟面试 — 智能评估 — 闭环反馈”的岗位配置驱动 Web 系统。

> 当前进度：**阶段 1 账号与 RBAC**。已实现用户注册、JWT 登录、学生/教师/管理员三角色权限隔离、个人中心与教师脱敏班级汇总；题库、模拟面试、评分、闭环反馈与管理模块尚未实现，按设计书阶段 2–8 依次实施。

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI（Python 3.12，满足 3.11+）+ SQLAlchemy async + Alembic |
| 前端 | Next.js 15 + TypeScript + Tailwind CSS |
| 数据库 | PostgreSQL 16 + pgvector |
| 认证 | bcrypt 加盐密码哈希 + JWT（HS256，有效期 24 小时） |
| 模型与语音（后续阶段接入） | DeepSeek、BGE-M3、ASR |
| 部署 | Docker Compose（db + api + web） |

## 快速开始

环境要求：Docker Desktop（含 Docker Compose v2）、可用端口 `3000`、`8100`、`5433`。宿主机端口可通过 `.env` 调整，容器内部仍使用 API `8000`、PostgreSQL `5432`。

```bash
cd mock-interview-system
cp .env.example .env
docker compose up --build -d
```

API 容器启动时会自动执行 `alembic upgrade head`，并在 `SEED_DEMO_ACCOUNTS=true`（本地默认）时写入/重置演示账号。

等待容器健康检查通过后访问：

| 服务 | 地址 | 预期 |
|---|---|---|
| 前端 | http://localhost:3000 | HTTP 200 |
| 登录页 | http://localhost:3000/login | 学生/教师/管理员统一登录入口 |
| 个人中心 | http://localhost:3000/me | 登录后可访问 |
| 后端健康检查 | http://localhost:8100/health | HTTP 200，返回 `{"status":"ok",...}` |
| API 文档 | http://localhost:8100/docs | Swagger UI |
| PostgreSQL | localhost:5433 | 容器健康（`pgvector/pgvector:pg16`） |

验证命令：

```bash
docker compose ps
curl -i http://localhost:8100/health
curl -I http://localhost:3000
```

手动执行迁移或重置演示账号：

```bash
docker compose exec api alembic upgrade head
docker compose exec api python -m app.scripts.seed_users
```

停止服务：

```bash
docker compose down
```

如需同时清空本地数据库卷，再执行 `docker compose down -v`（会删除本地数据库数据）。

## 演示账号

| 角色 | 邮箱 | 学号 | 密码 | 说明 |
|---|---|---|---|---|
| 学生 | `student@example.com` | `2023010101` | `Student@123` | 软件2301 班，可登录邮箱或学号 |
| 教师 | `teacher@example.com` | — | `Teacher@123` | 绑定软件2301 班，只能查看本班汇总 |
| 管理员 | `admin@example.com` | — | `Admin@123` | 可查看任意用户资料 |

> 仅用于本地演示。`SEED_DEMO_ACCOUNTS=true` 时每次 API 容器启动都会重置上述演示账号密码，部署或答辩后请设为 `false` 并修改密码。公开注册接口只会创建学生账号，教师与管理员由种子脚本初始化。

## 当前阶段（阶段 1）交付范围

- `users` 表 Alembic 迁移，含角色约束、邮箱/学号唯一约束与 JSONB `skill_tags`
- 注册：邮箱、密码、姓名、学号/专业/年级/班级；密码使用 bcrypt（cost=12，每次加盐）保存
- 登录：支持邮箱或学号 + 密码，签发 JWT，有效期 24 小时（`expires_in=86400`）
- 鉴权与 RBAC：Bearer Token 中间件、`student`/`teacher`/`admin` 角色校验、数据归属校验
- 个人中心：`GET /api/v1/me`、`PUT /api/v1/me`（资料、技能标签、求职意向岗位 ID）、`GET /api/v1/me/sessions`
- 用户查询：`GET /api/v1/users/{user_id}`（仅本人或管理员）
- 教师班级汇总：`GET /api/v1/teacher/class-summary`（仅本班聚合人数，不返回姓名、学号与个人音频）
- 音频访问隔离：`GET /api/v1/sessions/{session_id}/replay` 对教师固定返回 403；回放内容将在阶段 3 接入面试会话后实现
- 统一错误格式：`{"code": "...", "message": "..."}`；未登录/无效令牌 401，越权 403，资源不存在 404，参数错误 422
- 前端：首页、登录页、注册页、个人中心页（资料编辑、角色视图、教师脱敏汇总、面试记录空状态）

本阶段**不包含**：岗位/题库/知识库、面试会话、语音、评分、闭环反馈、管理后台与审计日志。上述功能按设计书后续阶段实施。

## RBAC 权限矩阵（阶段 1）

| 接口 | 未登录 | 学生 | 教师 | 管理员 |
|---|---|---|---|---|
| `POST /api/v1/auth/register` | 201 | 201 | 201 | 201 |
| `POST /api/v1/auth/login` | 200 | 200 | 200 | 200 |
| `GET /api/v1/me` | 401 | 本人 200 | 本人 200 | 本人 200 |
| `PUT /api/v1/me` | 401 | 本人 200 | 本人 200（班级不可自改） | 本人 200 |
| `GET /api/v1/me/sessions` | 401 | 本人 200 | 本人 200 | 本人 200 |
| `GET /api/v1/users/{id}` | 401 | 本人 200 / 他人 403 | 本人 200 / 他人 403 | 任意 200 |
| `GET /api/v1/teacher/class-summary` | 401 | 403 | 本班聚合 200 | 403 |
| `GET /api/v1/sessions/{id}/replay` | 401 | 404（回放阶段 3 接入） | 403 | 404（回放阶段 3 接入） |

阶段 1 中 `GET /api/v1/me/sessions` 返回真实空状态，`GET /api/v1/sessions/{id}/replay` 仅启用教师音频访问隔离；两者将在阶段 3 接入实际面试会话数据。

## 验收示例

三账号登录并查看本人信息：

```bash
curl -sS -X POST http://localhost:8100/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"account":"student@example.com","password":"Student@123"}'
```

学生查询他人资料应返回 403：

```bash
STUDENT_TOKEN=$(curl -sS -X POST http://localhost:8100/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"account":"student@example.com","password":"Student@123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -i http://localhost:8100/api/v1/users/2 -H "Authorization: Bearer $STUDENT_TOKEN"
```

教师查询个人音频应返回 403：

```bash
TEACHER_TOKEN=$(curl -sS -X POST http://localhost:8100/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"account":"teacher@example.com","password":"Teacher@123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -i http://localhost:8100/api/v1/sessions/1/replay -H "Authorization: Bearer $TEACHER_TOKEN"
```

## 目录结构

```text
mock-interview-system/
├── backend/
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/0001_create_users.py
│   ├── app/
│   │   ├── main.py              # FastAPI 入口、统一异常处理
│   │   ├── api/
│   │   │   ├── auth.py          # 注册、登录
│   │   │   ├── deps.py          # Bearer 鉴权与角色依赖
│   │   │   ├── health.py        # GET /health
│   │   │   ├── me.py            # 个人中心
│   │   │   ├── router.py        # /api/v1 路由汇总
│   │   │   ├── sessions.py      # 音频访问隔离入口
│   │   │   ├── teacher.py       # 教师本班汇总
│   │   │   └── users.py         # 用户资料归属校验
│   │   ├── core/
│   │   │   ├── config.py        # 环境变量配置
│   │   │   ├── errors.py        # AppError
│   │   │   └── security.py      # bcrypt、JWT
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   ├── models.py        # User 模型
│   │   │   └── session.py       # async engine/session
│   │   ├── schemas/
│   │   │   ├── auth.py
│   │   │   └── common.py
│   │   └── scripts/seed_users.py
│   ├── entrypoint.sh            # 迁移 + 种子 + 启动
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .dockerignore
├── frontend/
│   ├── app/
│   │   ├── login/page.tsx
│   │   ├── register/page.tsx
│   │   ├── me/page.tsx
│   │   ├── page.tsx
│   │   ├── layout.tsx
│   │   ├── globals.css
│   │   └── icon.svg
│   ├── components/SiteHeader.tsx
│   ├── lib/
│   │   ├── api.ts
│   │   └── auth.ts
│   ├── public/
│   ├── Dockerfile
│   ├── next.config.ts
│   ├── package.json
│   ├── package-lock.json
│   ├── postcss.config.mjs
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   └── .dockerignore
├── .env.example                 # 仅占位符，不含真实密钥
├── .gitignore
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
| `JWT_EXPIRE_MINUTES` | `1440` | JWT 有效期（分钟），最大 1440（24 小时） |
| `SEED_DEMO_ACCOUNTS` | `true` | API 启动时是否写入/重置演示账号；部署时设为 `false` |
| `DEEPSEEK_*`、`EMBEDDING_MODEL`、`ASR_API_KEY` | 占位符 | 后续阶段接入模型与语音服务时使用 |

生成随机 JWT 密钥：

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

所有密钥只放在本地 `.env`，仓库只保留 `.env.example`。阶段 1 不调用任何外部模型或语音 API。

## 本地开发（不使用 Docker 运行应用）

后端：

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate    # Linux/macOS 使用 source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.scripts.seed_users
uvicorn app.main:app --reload --port 8100
```

本地运行前需确保 `.env` 或环境变量中的 `DATABASE_URL` 指向可用的 PostgreSQL（默认 `localhost:5433`）。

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
- 演示账号密码仅用于本地验收，部署前必须关闭种子并修改
