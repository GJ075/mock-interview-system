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

## 阶段2 岗位题库与知识库 — 2026-12-22
- 内容：`0002_catalog` 迁移（positions、skill_nodes、competency_models、questions、knowledge_docs、knowledge_chunks、resources 与 pgvector 扩展、users.target_position_id 外键）；BGE-M3/OpenAI/hash Embedding 客户端、300–600 字切分与 50 字重叠、pgvector 余弦检索；岗位/技能树/能力模型/题库/资源 CRUD、JSON/CSV 题库批量导入、知识导入；两岗位完整种子数据（`seed_catalog`）；前端 `/positions` 岗位库页面与导入模板
- 验收：
  - SQL 数据规模：`positions=2`、`skill_nodes=52`（每岗位 26，3 层）、`competency_models=14`（每岗位 7 维，权重合计 1.0）、`questions=60`、`resources=52`（无技能节点缺资源）、`knowledge_docs=23`、`knowledge_chunks=106`。
  - 题库四类计数：Java 后端 `tech=12, project=6, scenario=6, behavior=6, total=30`；Web 前端 `tech=12, project=6, scenario=6, behavior=6, total=30`。
  - 知识库与向量：每片段 `vector_dims=1024`，`embedding_model=BAAI/bge-m3`，片段长度 310–588 字；23 篇文档（Java 11 篇 54 片段、前端 12 篇 52 片段），总片段 106 ≥ 100。
  - 样例检索（`POST /api/v1/knowledge/search`，top_k=3）：`HashMap 扩容 红黑树 负载因子 0.75` 首位 `Java 集合框架核心原理`（0.6432）；`MVCC ReadView 可重复读 间隙锁 幻读` 首位 `MySQL 索引、事务与 MVCC`（0.6859）；`线程池 核心参数 拒绝策略 队列` 首位 `线程池与 CompletableFuture 异步编排实践`（0.7286）；`Core Web Vitals LCP INP CLS 阈值` 首位 `前端性能优化与线上监控`（0.6298）；`事件循环 宏任务 微任务 Promise 执行顺序` 首位 `JavaScript 异步编程与事件循环`（0.6648）；`XSS CSRF CSP 前端安全 防御` 首位 `前端安全：XSS、CSRF 与内容安全策略`（0.7398）。
  - 管理端与权限：未登录访问岗位列表 401；学生调用 `POST /admin/positions` 403；临时岗位 CRUD、技能树 CRUD（循环父子返回 422）、能力维度 CRUD（锚点不全 422）、题库 CRUD、资源 CRUD 均通过；JSON 导入 2 题、CSV 导入 1 题成功，非法 JSON 与非法 CSV 路径均返回 422 且不产生部分数据；临时岗位知识导入 3 片段且模型为 `BAAI/bge-m3`，检索相似度 0.7831；删除临时岗位返回 204 后查询 404，关联数据级联清理。
  - 幂等与迁移：再次执行 `seed_catalog` 输出 `reembedded=0, skipped=11/12`，各表计数不变；`alembic check` 输出 `No new upgrade operations detected`。
  - 浏览器：`/positions` 岗位切换、26 节点技能树、7 维能力模型、锚点展开、BGE-M3 知识检索结果正常，控制台无错误；`db/api/web` 均 healthy，前端与 `/health` 返回 200。
- Git：commit `d9a71bc1e959c14c5a10f8ad7f3774ad53a7890d`，分支 main，提交信息 `stage2: 岗位题库与知识库 两岗位配置、CRUD导入与BGE-M3检索`
- 未完成/风险：本机验收接入本地 BGE-M3 HTTP 服务（模型 `BAAI/bge-m3`，1024 维）并将真实向量写入数据库；仓库 `.env.example` 默认 `EMBEDDING_MODE=hash` 仅为无模型开发降级（模型名 `dev-hash-1024`）。Embedding 服务停止或切换 provider 时检索会返回 `EMBEDDING_UNAVAILABLE`（完整降级链路按计划在阶段 7 实现），切换后需重新运行 `seed_catalog`。无其他风险。
- 砍功能记录：无
