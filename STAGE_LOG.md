# 阶段日志

## 阶段0 脚手架 — 2026-12-22
- 内容：仓库结构、Docker Compose（db/api/web）、.env.example、.gitignore、FastAPI `/health`、Next.js 15 前端空壳、README 启动说明
- 验收：`docker compose up --build -d` 后三容器均 healthy；`GET http://localhost:8100/health` 返回 200，响应体 `{"status":"ok","service":"mock-interview-api","version":"0.1.0","environment":"development"}`；`GET http://localhost:3000/` 返回 200，页面显示 `/health 正常` 与 `HTTP 200`。说明：本机已有其他项目占用 8000/5432，故宿主机默认端口设为 8100/5433，容器内部仍为 8000/5432。
- Git：commit `d0b91a63964dff8834a199061735b1b47b6a2ccd`，分支 main，提交信息 `stage0: 脚手架 仓库结构与Docker Compose`
- 未完成/风险：无
- 砍功能记录：无

## 阶段1 账号与RBAC — 2026-12-22
- 内容：`users` 表 Alembic 迁移、bcrypt 注册与邮箱/学号登录、JWT（24 小时）、学生/教师/管理员三角色 RBAC、个人中心资料与求职意向编辑、教师本班脱敏汇总、音频访问角色隔离、统一错误格式、登录/注册/个人中心前端页面、演示账号种子脚本
- 验收：
  - 三账号登录：`student@example.com`、`teacher@example.com`、`admin@example.com` 均返回 HTTP 200，角色为 `student/teacher/admin`，`expires_in=86400`，`GET /api/v1/me` 均返回 200。
  - 学生查他人数据：学生访问 `GET /api/v1/users/2` 返回 HTTP 403 `{"code":"FORBIDDEN","message":"无权查看其他用户资料"}`；学生查本人 200；教师查学生 403；管理员查学生 200。
  - 教师查个人音频：教师访问 `GET /api/v1/sessions/1/replay` 返回 HTTP 403 `{"code":"AUDIO_ACCESS_FORBIDDEN","message":"教师无权访问学生个人音频记录"}`。
  - 其他 RBAC/接口：未登录与无效令牌访问 `/me` 均 401；学生访问教师班级汇总 403；教师访问 `/api/v1/teacher/class-summary` 返回 200 且仅含 `class_name/student_count/major_breakdown`；重复邮箱注册 409；新学生注册 201、学号登录 200、`PUT /me` 200、`/me/sessions` 返回空列表；教师自行修改班级 403。
  - 安全与迁移：数据库演示账号密码均为 `$2b$12$` bcrypt 哈希（长度 60），明文密码匹配计数为 0；`alembic current` 为 `0001_users (head)`，`alembic check` 输出 `No new upgrade operations detected`。
  - 浏览器：学生登录、个人资料保存、教师登录查看脱敏汇总、注册页提交成功均通过；页面控制台无错误。容器 `db/api/web` 均为 healthy，前端与 `/health` 返回 200。
- Git：commit `e93dbbcd71775d512e41f7f7e3ce0e1e981b1231`，分支 main，提交信息 `stage1: 账号与RBAC 用户表、JWT登录与三角色权限`
- 未完成/风险：`GET /api/v1/me/sessions` 当前返回真实空列表，`GET /api/v1/sessions/{id}/replay` 当前仅启用教师 403 的音频访问隔离；两者按计划在阶段 3 随面试会话接入数据，无其他风险。
- 砍功能记录：无
