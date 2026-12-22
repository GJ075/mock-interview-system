# 阶段日志

## 阶段0 脚手架 — 2026-12-22
- 内容：仓库结构、Docker Compose（db/api/web）、.env.example、.gitignore、FastAPI `/health`、Next.js 15 前端空壳、README 启动说明
- 验收：`docker compose up --build -d` 后三容器均 healthy；`GET http://localhost:8100/health` 返回 200，响应体 `{"status":"ok","service":"mock-interview-api","version":"0.1.0","environment":"development"}`；`GET http://localhost:3000/` 返回 200，页面显示 `/health 正常` 与 `HTTP 200`。说明：本机已有其他项目占用 8000/5432，故宿主机默认端口设为 8100/5433，容器内部仍为 8000/5432。
- Git：commit `d0b91a63964dff8834a199061735b1b47b6a2ccd`，分支 main，提交信息 `stage0: 脚手架 仓库结构与Docker Compose`
- 未完成/风险：无
- 砍功能记录：无
