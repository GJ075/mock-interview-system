# 大学生模拟面试智能评估与闭环反馈系统

面向 Java 后端与 Web 前端两个岗位，提供“模拟面试 — 智能评估 — 闭环反馈”的岗位配置驱动 Web 系统。

> 当前进度：**阶段 0 脚手架**。本阶段只实现可复现的运行底座、后端健康检查与前端空壳页面；账号、题库、面试、评分、闭环与管理模块均未实现。

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI（Python 3.12，满足 3.11+） |
| 前端 | Next.js 15 + TypeScript + Tailwind CSS |
| 数据库 | PostgreSQL 16 + pgvector |
| 模型与语音（后续阶段接入） | DeepSeek、BGE-M3、ASR |
| 部署 | Docker Compose（db + api + web） |

## 快速开始

环境要求：Docker Desktop（含 Docker Compose v2）、可用端口 `3000`、`8100`、`5433`。宿主机端口可通过 `.env` 调整，容器内部仍使用 API `8000`、PostgreSQL `5432`。

```bash
cd mock-interview-system
cp .env.example .env
docker compose up --build -d
```

等待容器健康检查通过后访问：

| 服务 | 地址 | 预期 |
|---|---|---|
| 前端空壳 | http://localhost:3000 | HTTP 200 |
| 后端健康检查 | http://localhost:8100/health | HTTP 200，返回 `{"status":"ok",...}` |
| API 文档 | http://localhost:8100/docs | Swagger UI |
| PostgreSQL | localhost:5433 | 容器健康（`pgvector/pgvector:pg16`） |

验证命令：

```bash
docker compose ps
curl -i http://localhost:8100/health
curl -I http://localhost:3000
```

停止服务：

```bash
docker compose down
```

如需同时清空本地数据库卷，再执行 `docker compose down -v`（会删除本地数据库数据）。

## 当前阶段（阶段 0）交付范围

- 仓库结构：`backend/`、`frontend/`、`docker-compose.yml`、`.env.example`、`.gitignore`、`README.md`、`STAGE_LOG.md`
- 后端：FastAPI 应用与 `GET /health` 健康检查
- 前端：Next.js 15 App Router 空壳页面，服务端实时请求后端 `/health` 并展示状态
- Compose：`db`（PostgreSQL 16 + pgvector）、`api`、`web` 三服务与健康检查、依赖顺序、持久化卷
- 文档：启动说明、环境变量说明、阶段日志

本阶段**不包含**：数据库表迁移、种子数据、注册登录、RBAC、题库、面试流程、评分、闭环反馈、管理后台。上述功能按设计书阶段 1–8 依次实施。

## 目录结构

```text
mock-interview-system/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI 应用入口
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── health.py        # GET /health
│   │   └── core/
│   │       ├── __init__.py
│   │       └── config.py        # 环境变量配置
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .dockerignore
├── frontend/
│   ├── app/
│   │   ├── globals.css
│   │   ├── layout.tsx
│   │   └── page.tsx             # 阶段 0 空壳页面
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
| `NEXT_PUBLIC_API_URL` | `http://localhost:8100` | 浏览器访问 API 的地址（用于文档链接） |
| `API_INTERNAL_URL` | Compose 中为 `http://api:8000` | 前端服务端请求 API 的内部地址 |
| `WEB_PORT` / `API_PORT` / `POSTGRES_PORT` | `3000` / `8100` / `5433` | 宿主机映射端口（容器内部为 `3000` / `8000` / `5432`） |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | 本地开发默认值 | 数据库账号、密码与库名 |
| `JWT_SECRET` | 占位符 | 阶段 1 起使用的会话签名密钥 |
| `DEEPSEEK_*`、`EMBEDDING_MODEL`、`ASR_API_KEY` | 占位符 | 后续阶段接入模型与语音服务时使用 |

所有密钥只放在本地 `.env`，仓库只保留 `.env.example`。阶段 0 不调用任何外部模型或语音 API。

## 本地开发（不使用 Docker 运行应用）

后端：

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate    # Linux/macOS 使用 source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8100
```

前端（另开终端）：

```bash
cd frontend
npm install
npm run dev
```

默认访问 `http://localhost:3000`，前端会请求 `http://localhost:8100/health`。

## 数据安全约定

- `.env`、录音与音频文件、数据库文件、备份文件均已写入 `.gitignore`
- 音频与数据库文件不进入 Git 仓库
- 演示账号与真实模型密钥在后续对应阶段配置，不在阶段 0 预置
