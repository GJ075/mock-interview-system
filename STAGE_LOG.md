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

## 阶段3 模拟面试（文字版） — 2026-12-22
- 内容：`0003_interview` 迁移（interview_sessions、interview_turns、audit_logs）；按技能树权重与四类题配比组卷、难度档位 ±1 抽样；文字作答、单题/整场计时与超时标记；DeepSeek OpenAI 兼容客户端与规则降级追问决策（覆盖率 < 60% 或可深挖关键词，单题最多 2 次，结合 BGE-M3 RAG 片段）；决策与原因入 audit_logs；断点续面、`/me/sessions` 真实列表、结束与文字回放；前端 `/interview` 配置页、`/interview/{id}` 答题/计时/恢复页、`/interview/{id}/replay` 回放页
- 验收：
  - 组卷：6 题场次（session 1）`question_plan` 含 6 个不重复题目，类别 `tech=2, project=2, scenario=1, behavior=1`，难度分布为 2/3/3/4/4/4（适中档位目标 3，均落在 ±1 内）。
  - 完整流程：6 道主题全部作答完成，共 18 轮问答（每题 1 次主题 + 2 次追问），`followup` 决策 12 次，单题追问均未超过 2 次；最终状态 `completed`、`finished_at` 非空、`completed_main_questions=6`。决策来源 `fallback_rule/rule`，每次追问决策均带 3 条 `retrieved_chunk_ids`（BGE-M3 检索）。
  - 追问规则：`GET /sessions/1` 待答题与创建时一致，模拟刷新恢复同一题；待答状态下调用 `/next` 返回 409 `ANSWER_REQUIRED`；覆盖启发式本地验证：完整要点回答覆盖率 100%、2/5 要点回答 40%、短回答 0%。
  - 回放与列表：`GET /sessions/1/replay` 返回 18 轮问答、12 次追问、全部回答文本、用时与决策原因；`GET /me/sessions` 返回真实记录（完成后状态 `completed`、`total_turns=18`）。
  - 权限隔离：教师访问学生 `/sessions/1` 与 `/replay` 均 403 `AUDIO_ACCESS_FORBIDDEN`；管理员访问学生场次 403；其他学生访问 403；未登录 401。语音模式创建返回 400 `VOICE_NOT_AVAILABLE`。
  - 超时：将测试场次 `started_at` 回拨 10 分钟后，`GET /sessions/{id}` 返回 `session_timed_out=true, remaining_seconds=0`；提交回答返回 `is_timeout=true, session_timed_out=true`；随后 `/next` 决策 `finish`（整场面试时长已到）并置为 `completed`。
  - 审计：`audit_logs` 记录 `session_create`、`answer_submit`、`followup_decision`、`session_finish`；session 1 的 18 次决策均记录动作、原因、覆盖率、命中/缺失要点、来源与检索片段 ID。
  - 浏览器：`/interview` 创建成功；答题页显示单题/整场倒计时、降级提示与进度；提交回答后进入“追问 1/2”；刷新页面后恢复同一追问题目、剩余时间 03:48、进度 1/6；结束后完成页跳转回放页，回放展示问答与决策依据，控制台无错误。
  - 服务与迁移：`alembic check` 输出 `No new upgrade operations detected`；`/health` 返回 `version=0.4.0`；`db/api/web` 均 healthy，前端首页与 `/interview` 返回 200。
- Git：commit `f2deb977568dfc0d48f17b9a61a55ee0a1bae937`，分支 main，提交信息 `stage3: 模拟面试 组卷追问、断点续面与文字回放`
- 未完成/风险：验收环境未提供真实 DeepSeek API Key，流程以显式降级模式（模板话术 + 规则追问，会话 `degraded_events` 与前端提示）验证；DeepSeek 调用代码已按 OpenAI 兼容协议实现，但实时 LLM 调用路径未在本环境实测。语音录音/ASR 与评分/报告按计划分别在阶段 4、5 接入。无其他风险。
- 砍功能记录：无

## 阶段4 语音链路 — 2026-12-22
- 内容：`0004_voice` 迁移（`transcribed` 状态、音频 MIME 类型）；音频授权校验（`consent_audio`）、ffmpeg 解码 16k PCM、Fernet 加密私有音频卷、faster-whisper small 本地 ASR 与 OpenAI 兼容 ASR 客户端；语音作答/转写修正/确认提交接口与鉴权音频回放；表达特征计算（语速、停顿次数、静默率、填充词比例、ASR 置信度、回答时长）；ASR 关闭/异常自动切文字并记录降级事件；前端语音模式选择、录音授权弹窗、MediaRecorder 录音上传、转写修正、特征展示、录音播放与降级切文字
- 验收：
  - 语音成功链路：生成 11.19 秒中文语音 WAV，授权上传后返回 `status=transcribed, asr_status=ok`，faster-whisper small 转写文本为“这个知识点我了解一些,主要思路是围绕基本概念展开, 但是具体底层原理和项目中的优化还需要再输理。”，`asr_confidence=0.8423`；特征值 `duration_sec=11.195, speech_rate_cpm=235.8, pause_count=2, silence_ratio=0.4122, filler_count=1, filler_ratio=0.0227, filler_words={"这个":1}`。
  - 授权校验：`consent_audio=false` 上传返回 403 `AUDIO_CONSENT_REQUIRED`，题目仍为 `asking`、`has_audio=false`，未保存音频；审计记录 `audio_consent_denied`。
  - 转写修正与确认：待确认状态下调用 `/next` 返回 409 `ASR_CONFIRM_REQUIRED`；通过 `correct-asr` 修正文本并确认后状态变为 `answered`、`was_corrected=true`、`transcript_corrected=true`，语速按修正文本由 235.8 重算为 343.0；随后 `/next` 正常进入追问。`GET /sessions/{id}` 在转写待确认时返回同一 `transcribed` 状态、转写文本与 `has_audio=true`（刷新可恢复）。
  - 加密存储：`/data/audio` 私有卷中录音文件名为 UUID `.enc`，内容为非明文密文（首字节 `67414141`，非 RIFF/WAV）；数据库记录 `answer_audio_path`、`audio_mime_type=audio/wav`、`consent_audio=true`、`asr_confidence` 与完整 `speech_features`；审计记录 `audio_upload`、`asr_correction`。
  - 音频回放与权限：本人 `GET /sessions/{id}/turns/{id}/audio` 返回 200 且解密后字节与原上传文件完全一致（493734 字节）；教师访问 403 `AUDIO_ACCESS_FORBIDDEN`；未登录 401；非本人 403。
  - ASR 关停降级：以 `ASR_MODE=disabled` 重建 API 后上传授权音频返回 200 `{status:"text_fallback", asr_status:"degraded", degraded:true, fallback_mode:"text"}`，会话 `degraded_events` 增加 `asr_unavailable`，题目保持 `asking` 且 `has_audio=false`，音频卷文件数保持 1 不变（未新增落盘）；随后提交文字回答可继续追问/结束，回放保留降级事件且该轮 `has_audio=false`。
  - 浏览器：选择语音模式创建场次；点击开始录音先弹出“录音授权确认”弹窗，取消不录音；同意后通过 Web Audio 注入中文语音流并驱动 `MediaRecorder` 录音上传，页面显示 ASR 转写、置信度 84.2%、语速 236.6 字/分、停顿 2 次、静默率 43.4%、填充词 2.3%、录音时长 11.2 秒；修正文本后确认提交进入“追问 1/2”；回放页展示原始转写、特征值并可播放录音，控制台无错误。
  - 迁移与服务：`alembic check` 输出 `No new upgrade operations detected`；`/health` 返回 `version=0.5.0`；`db/api/web` 均 healthy，首页与 `/interview` 返回 200。
- Git：commit `95faaeae865c82f15af9fec16f3d5e003535cb7c`，分支 main，提交信息 `stage4: 语音链路 授权加密录音、ASR转写修正与表达特征`
- 未完成/风险：ASR 验收使用本地 faster-whisper small（CPU int8，模型缓存于 `asr_models` 卷约 464MB）；OpenAI 兼容 ASR 分支已实现但无真实 Key，未做实时调用验证。音频删除接口与统一数据删除按设计书在阶段 7 实现；表达 3 维评分映射、逐题得分与报告在阶段 5 实现。无其他风险。
- 砍功能记录：无


## 阶段5 评分引擎与报告 — 2026-12-22
- 内容：`0005_evaluation` 迁移（`evaluations` 逐题逐维得分/依据/检索片段/模型与提示词版本/温度，`reports` 总分级/维度分/亮点不足建议/同岗位均值快照）；评分引擎（内容 4 维：技术正确性 25%、知识深度 20%、逻辑严谨性 15%、岗位匹配度 10%；表达 3 维：语速 10%、清晰度 10%、自信度 10%）；DeepSeek 低温度 0.1 单维评分与显式规则降级（`rule-fallback-v1`/`rule-content-v1`/T=0.0）；表达 3 维原始特征规则映射（`rule-expression-v1`/`expr-map-v1`，自信度声明非心理测量）；权重归一与等级（≥85 优秀/70–84 良好/55–69 合格/<55 待提升）；同岗位均值快照；亮点/不足/建议；评估与导出权限校验；Markdown 与 reportlab PDF（STSong-Light 中文字体）导出；前端 `/interview/{id}/report` 报告页（自绘 SVG 雷达图、同岗位均值、逐题依据卡片、导出按钮）与完成页/回放/列表/个人中心/首页入口改造
- 验收：
  - 自动化接口验收（`.tmp/stage5_verify.py`，62 项断言全部通过）：未登录访问评估/报告/导出均 401；报告未生成返回 404 `REPORT_NOT_FOUND`；进行中场次评估返回 409 `SESSION_NOT_COMPLETED`；不存在场次 404 `SESSION_NOT_FOUND`；教师评估返回 403 `FORBIDDEN`；管理员/非本人访问报告 403；非法导出格式 400 `UNSUPPORTED_EXPORT_FORMAT`；无有效回答场次评估 400 `NO_ANSWERS`；重复评估幂等（返回同一 report id，72 条评估不重复）。
  - 文字场次（session 1，18 轮有效作答）：生成 72 条评估（18 轮 × 内容 4 维），`expression_available=false`、`expression_score=null`，表达说明含「无语音数据（文字作答不计算表达 3 维），总分按内容 100% 归一」，总分=内容分=31.0（技术正确性 24.3、知识深度 30.9、逻辑严谨性 37.9、岗位匹配度 37.6，等级 待提升）；72 条 `evidence` 全部含「回答原句」「检索片段编号」（如实测片段 28、27、29），模型 `rule-fallback-v1` / 提示词 `rule-content-v1` / 温度 0.0；会话 `degraded_events` 记录 `scoring_llm/llm_not_configured`；表格/导出对表达 3 维显示「无语音数据」。
  - 语音场次（session 6，1 个有效语音轮）：生成 7 维评分（内容 4 维 + 语速 38.5、清晰度 86.5、自信度 36.3），内容分 32.1、表达分 53.8，总分 38.6（0.7×32.1+0.3×53.8 归一）；共 7 条评估（4 内容 + 3 表达）；表达证据含原始特征（语速 343.0 字/分、停顿 2 次、静默率 41.2%、填充词 1 次/1.6%、ASR 置信度 84.2%、时长 11.2 秒），模型 `rule-expression-v1` / `expr-map-v1`，自信度含「非心理测量」声明；内容证据同样引用回答原句。
  - 语音降级场次（session 7，ASR 关闭兜底无语音特征）：`expression_available=false`、表达 3 维标注「无语音数据」，验证无特征时不编造表达分；session 2 无有效回答返回 400 `NO_ANSWERS`。
  - 同岗位均值：session 1 首次评估时同岗位样本数 0；session 3 评估时同岗位已有 2 份报告，快照 `sample_size=2, total_score=34.8, content_score=31.6, expression_score=53.8` 及 7 维均值（如技术正确性 24.8、知识深度 30.7）；session 7 为 Web 前端岗位首份报告，样本数 0 并明确提示暂无样本；浏览器中 session 4 报告同岗位样本数 3。
  - 导出：`GET /sessions/1/report/export?format=markdown` 返回 `text/markdown; charset=utf-8` 与 `attachment; filename="report-1.md"`（63,833 字节），含总分/等级、7 维权重与归一后权重、亮点/不足/建议、逐题评分与依据；`format=pdf` 返回 `application/pdf` 与 `attachment; filename="report-1.pdf"`，文件头 `%PDF-1.4`、含 `%%EOF`，pypdf 打开成功并提取中文文本（13 页、26,387 字符，验证包含「模拟面试评估报告」「无语音数据」「回答原句」「同岗位均值」「非心理测量」等）；session 6 的 PDF 2 页、3,051 字符，含语速/清晰度/自信度、原始特征、非心理测量声明；Markdown/PDF 均含模型名、提示词版本与温度。
  - 数据库与审计：`reports=5`（session 1/3/4/6/7），`evaluations=91`（内容 22 轮×4 维=88 条，全部 `evidence LIKE '%回答原句%'`；表达 3 条），`audit_logs` 中 `session_evaluate=5`；`alembic current` 为 `0005_evaluation (head)`，`alembic check` 输出 `No new upgrade operations detected`；`/health` 返回 `version=0.6.0`，`db/api/web` 均 healthy，首页 200。
  - 浏览器验收：学生登录后打开 `/interview/4`（completed，1 轮有效作答），点击「生成评估报告」自动跳转 `/interview/4/report`；文字报告显示总分 29.7、内容 29.7、表达「无语音数据」，自绘 SVG 雷达图渲染 4 轴（5 圈 + 本人 + 同岗位均值共 7 个 polygon）并显示同岗位样本数 3；`/interview/6/report` 渲染 7 维雷达（技术正确性、知识深度、逻辑严谨性、岗位匹配度、语速、清晰度、自信度）、7 张逐维评估卡（4 内容 + 3 表达）、语音原始特征与「非心理测量」声明；`/interview/2/report` 显示“本场评估报告尚未生成”，点击生成后提示“本场面试没有可评分的有效回答”；`/interview` 最近场次显示「已评估」并提供报告链接；控制台无 error/warn。
  - 构建说明：本机对 Docker Hub 与默认 pypi/npm 源访问不稳定，后端构建使用阿里云 pip 源（`PIP_INDEX_URL` 默认值）；前端构建时 Docker Hub 元数据不可达，临时将本机已有 node:22-alpine 镜像打 tag 为 `mock-interview-node-base:22` 并通过本地 `.env` 的 `NODE_IMAGE` 指向它，npm 使用腾讯镜像（`NPM_REGISTRY`）；仓库默认仍为 `node:22-alpine` 与 `https://registry.npmjs.org/`，构建参数已写入 `.env.example` 与 README。该事项为构建网络环境问题，不影响功能验收。
- Git：commit `5b1a978d36b6e4be96a1cd4532ec38fd677dd032`，分支 main，提交信息 `stage5: 评分引擎与报告 逐题逐维评分、雷达图与报告导出`
- 未完成/风险：验收环境未配置真实 DeepSeek API Key，内容 4 维以显式规则降级模式（`rule-fallback-v1`/`rule-content-v1`/T=0.0，会话与报告明示降级）验证；DeepSeek 低温度 0.1 单维评分与 evidence 原句校验代码路径已实现（`content-score-v1`），但实时 LLM 评分未在本环境实测。表达 3 维固定由语音原始特征规则映射，不依赖 LLM；自信度为行为指标推断并在证据与页面声明非心理测量。PDF 中文字体使用 reportlab 内置 CID 字体 `STSong-Light`，不嵌入字体文件（依赖阅读器内置中文字体映射，本机 pypdf/Chrome 打开与文本提取正常）。闭环反馈（短板诊断、资源推荐、周计划、成长曲线、复测）与管理后台、音频/数据删除接口按设计书在阶段 6–7 实现。无其他风险。
- 砍功能记录：无


## 阶段6 闭环反馈 — 2026-12-22
- 内容：`0006_feedback` 迁移（`diagnoses`、`practice_plans`、`plan_tasks`）；短板诊断（聚合最近 2 场已评估面试，按技能节点计算内容失分率前 3 与低于本人总均值的短板维度，记录依据场次并落库）；资源推荐（按短板节点匹配 `resources`，使用资源 `reason_template` 填充真实失分率与场次数）；一周练习计划（周一至周日 7–14 项、每天 1–2 项、绑定节点与资源、勾选完成/取消、逾期天数与进度统计、同周幂等）；成长曲线（历次总分序列与首场/最近场雷达 7 维数据，缺失语音数据为 null）；复测（同岗位同难度档同题量同作答模式、优先同节点同难度不同题并记录回退匹配方式、`is_retest_of` 关联前测）与复测对比（总分/内容/表达及 7 维提升幅度、平行题目对照、练习效应与测量误差说明）；前端 `/feedback` 闭环反馈页、`/feedback/retest` 复测对比页，报告页新增「基于本场开始复测」「查看闭环反馈」，导航/首页/个人中心/面试配置文案更新为阶段 6
- 验收：
  - 文字链路端到端（新注册学生 `stage6.student.1797935499@example.com`，user id=7；自动化脚本 73 项断言全部通过）：前测 session #9（2 题适中文字，6 轮作答，总分 24.8，内容分 24.8：技术正确性 22.4、知识深度 18.6、逻辑严谨性 35.1、岗位匹配度 27.4）；`POST /feedback/retest` 生成后测 session #10（同岗位/难度/题量/模式，`is_retest_of=9`），2 题平行匹配均为「同节点同难度」：前测题 #14→#12（Redis缓存设计，难度 3）、前测题 #9→#18（类加载与性能调优，难度 4），且前后测题目文本不同；用结构化长回答完成前测 6 轮/后测 6 轮并评估，后测总分 44.9（技术正确性 30.0、知识深度 42.0、逻辑严谨性 67.0、岗位匹配度 55.0），总分提升 +20.1，内容分提升 +20.1，各维 +7.6 / +23.4 / +31.9 / +27.6；文字场次表达 3 维均为 null 并注明「无语音数据」，对比接口 7 维表完整，notes 含「练习效应」「测量误差」「无语音数据」；对比结果在 `compare` 接口与页面均按真实报告差值计算。
  - 权限与异常：未登录闭环接口 401；教师/管理员访问诊断、成长、创建计划等 403 `FORBIDDEN`；其他学生创建复测（前测 #9）403、修改任务 403、查看对比 403；0 场报告时诊断/推荐/创建计划均 409 `INSUFFICIENT_EVALUATED_SESSIONS`，成长返回空序列；未生成计划 404 `PLAN_NOT_FOUND`；后测未评估时对比 409 `RETEST_NOT_EVALUATED`；反向场次对比 400 `NOT_A_RETEST_PAIR`；前测不存在 404 `SESSION_NOT_FOUND`；任务不存在 404 `TASK_NOT_FOUND`。
  - 诊断与推荐（依据场次 #9、#10）：`based_on_sessions=[9,10]`；短板节点 2 个：类加载与性能调优（均分 34.9、失分率 65.1%、6 轮、2 题）、Redis缓存设计（均分 34.9、失分率 65.1%、6 轮、2 题）；维度均分 技术正确性 26.2、知识深度 30.3、逻辑严谨性 51.0、岗位匹配度 41.2（总均值 37.2），短板维度为技术正确性（gap -11.0）与知识深度（gap -6.9），与两场报告人工均值一致；重复请求返回同一诊断（diagnoses id=2）；推荐接口为每个短板节点返回资源池资源，推荐理由为真实聚合文本，例如“你在「类加载与性能调优」节点最近 2 场面试中的失分率为 65.1%，建议通过本资源针对性补强。”，无未填充占位符。
  - 计划：POST 生成 plan id=2（用户 7、岗位 1、2026-12-21 周一至 2026-12-27 周日），12 项任务覆盖 7 天且每天 1–2 项，全部绑定短板节点与资源池资源，任务标题包含节点名；重复 POST 返回同一 plan id；GET 一致；PATCH 任务 done=true 后 `done_at` 非空、计划已完成数 1/12，done=false 后 `done_at` 清空；周一（12-21）未完成任务标记 `is_overdue=true, overdue_days=1`，当日及之后任务不逾期。
  - 语音链路与 7 维雷达（新注册学生 `stage6.voice.1797935544@example.com`，user id=9；自动化脚本 22 项断言全部通过）：复用阶段 4 已加密样本音频解密出的 WAV（11.2 秒）通过真实语音上传接口完成两场 Web 前端语音面试（session #11、#12，medium、1 题），faster-whisper 返回 `transcribed` 与特征值；按题目真实参考要点修正转写后完成追问并评估，两场均生成 7 维报告（总分 80.5、内容分 94.1、表达分 48.7：语速 20.0、清晰度 89.7、自信度 36.3）；`GET /feedback/growth?position_id=2` 返回 2 场序列，`radar.active_dimensions` 为全部 7 维（技术正确性、知识深度、逻辑严谨性、岗位匹配度、语速、清晰度、自信度），`expression_available_both=true`，首场/最近场 7 维均为数值；诊断包含 7 个维度均分（含表达 3 维），推荐与计划（plan id=3，9 项）正常。说明：测试复用 11.2 秒样本音频并修正为 231 字长文本，导致语速特征 1238.1 字/分、语速维 20.0，属语音测试数据构造方式所致，真实录音作答链路不受影响。
  - 浏览器验收：文字学生登录 `/feedback` 显示依据场次 #9/#10、TOP 技能节点失分率 65.1%、短板维度、维度均分；资源推荐显示真实推荐理由；一周计划 7 天 12 项，勾选第 1 项后页面显示「已完成 1/12」；成长曲线渲染总分折线 SVG 与 4 维雷达（文字场次明确提示表达 3 维未绘制，共 7 个 polygon：5 圈 + 首场 + 最近）；点击「查看复测对比 →」进入 `/feedback/retest?pre=9&post=10`，页面显示综合总分 +20.1、内容 +20.1、表达「无语音数据」、内容 4 维提升 +7.6/+23.4/+31.9/+27.6、表达 3 维无语音数据、2 组同节点同难度平行题与练习效应/测量误差说明，控制台无错误。语音学生 `/feedback?position_id=2` 显示 7 维维度均分与 7 轴雷达（7 个标签，首场/最近多边形各 7 个顶点）；无评估数据学生 `/feedback` 显示「需先完成至少 2 场已评估」提示并禁用计划按钮。`/interview/11/report` 显示新增的「基于本场开始复测」按钮与指向 `/feedback?position_id=2` 的「查看闭环反馈」链接。
  - 数据库与审计：`diagnoses=3`、`practice_plans=3`、`plan_tasks=30`（计划 1/2/3 分别 9/12/9 项，已完成 0/1/0）、`reports=9`；复测场 session #10 `is_retest_of=9`、状态 evaluated；`audit_logs` 中 `feedback_diagnosis_generate=3`、`feedback_plan_create=3`、`feedback_retest_create=1`、`feedback_task_update=3`；`alembic current` 为 `0006_feedback (head)`，`alembic check` 输出 `No new upgrade operations detected`；`/health` 返回 `version=0.7.0`，`db/api/web` 均 healthy，前端首页 200。
- Git：commit `282e20e8e3db9673c84e0b102063bcd618e00481`，分支 main，提交信息 `stage6: 闭环反馈 短板诊断、练习计划、成长曲线与复测对比`
- 未完成/风险：验收环境仍未配置真实 DeepSeek API Key，前测/后测的内容评分继续使用阶段 5 规则降级评分（报告与审计明确标注模型/提示词版本/温度），复测提升幅度包含规则评分与测试回答差异，属真实系统输出；语音 7 维雷达验证复用阶段 4 样本音频并修正为长文本，语速维偏低为测试数据构造所致。系统管理（统计、模型配置、审计日志查询、备份脚本、数据删除、降级全链路）按设计书在阶段 7 实现。无其他风险。
- 砍功能记录：无


## 阶段7 系统管理与降级安全 — 2026-12-22
- 内容：`0007_admin` 迁移（`model_configs`：provider/model_name/base_url/quota/degrade_policy/is_active，预置 deepseek/embedding/asr 三条登记，密钥不入库）；管理员统计（用户角色分布、场次状态/模式/难度、岗位分布与平均分、报告平均分与等级分布、常见短板节点/维度、知识库与闭环计数）；模型配置 GET/PUT（密钥只读 .env 状态与运行时参数展示、模型/接口/配额/降级策略登记并写 `model_config_update` 审计、不返回密钥明文）；审计日志查询（按动作/用户筛选与分页，含操作者与详情 JSON）；`DELETE /api/v1/me/data` 本人数据删除（先删私有卷加密音频，再级联删除会话/问答/评估/报告/诊断/练习计划，保留账号与审计日志）；`scripts/backup_db.sh` 数据库 pg_dump + gzip 备份脚本与恢复说明；降级审计增强（`session_create`/`followup_decision`/`session_evaluate` 审计详情记录 `degraded_events`、`llm_fallback_used`、`rag_available`）；前端 `/admin` 系统管理页（统计、模型配置表单、审计日志筛选分页、备份与降级说明）与 `/me` 删除数据确认弹窗；导航/首页/个人中心文案更新为阶段 7
- 验收：
  - 管理员与权限（自动化脚本 `.tmp/stage7_verify.py` 62 项断言全部通过）：未登录访问 `/admin/*` 401；学生/教师访问 `/admin/stats`、`/admin/model-config`、`/admin/audit-logs` 及 PUT 配置均 403 `FORBIDDEN`；教师 `GET /teacher/class-summary` 返回 200 且键严格为 `class_name/student_count/major_breakdown`（不含姓名、学号、邮箱、密码），学生访问 403。
  - 统计核对（脚本执行时快照）：用户 total=9（学生 7、教师 1、管理员 1）；场次 total=12（by_status: evaluated 9、in_progress 2、completed 1；文字 6/语音 6；难度 easy 3/medium 9/hard 0）；岗位 Java 后端 8 场/6 已评估/6 报告/平均总分 32.3/平均内容 31.2，Web 前端 4/3/3/62.2/71.2；报告 9 份，平均总分 42.2、平均内容 44.5、平均表达 50.4，等级 良好 2/待提升 7；知识库 60 题、23 文档、106 片段、52 资源；闭环 诊断 3、计划 3、任务 1/30 完成、复测 1；常见短板节点（List/Set/Map 原理 72.9%、Redis缓存设计 65.1%、类加载与性能调优 65.1%、布局与响应式 5.9%）与维度（技术正确性出现 2 次均分 24.6、知识深度 2 次 26.8、语速 1 次 20.0、自信度 1 次 36.3）均与数据库逐项核对一致（报表/用户/场次/知识计数与 SQL 查询相等）。
  - 模型配置与密钥安全：GET 返回 3 个 provider（deepseek/embedding/asr），`key_source=.env（只读）`；当前环境显示 deepseek 未配置（占位符）并提示降级、embedding `bge_http` 内部 token 已配置、asr `whisper_local` 本地模型无需云端密钥；检查响应与审计日志均不包含 `.env` 中 JWT_SECRET/AUDIO_ENCRYPTION_KEY/DEEPSEEK_API_KEY/EMBEDDING_API_KEY/ASR_API_KEY 的任何值；PUT 将 deepseek quota 设为 120、degrade_policy 增加 `admin_note=stage7-test` 后返回更新值且 runtime 不变（仍取自 .env），随后 PUT 恢复原值；未知 provider 返回 404 `MODEL_CONFIG_NOT_FOUND`，quota=-1 与空 model_name 返回 422；`model_config_update` 审计含 provider 与变更前后值（脚本期间 2 条，浏览器操作后累计 6 条）。
  - 审计日志：接口按 `page_size=5` 分页，total 与 SQL `audit_logs` 计数一致，`pages=ceil(total/size)`，第 2 页与第 1 页无重复 ID；`action=model_config_update` 筛选结果全部匹配且条数与 SQL 一致；`user_id=7` 筛选全部属于该用户；`page=0` 返回 422；可用动作包含 session_create/session_evaluate/feedback_*/model_config_update 等；详情无 password 字段；最终数据库审计动作 15 类（answer_submit 42、asr_correction 11、asr_degraded 3、audio_consent_denied 2、audio_upload 11、feedback_diagnosis_generate 4、feedback_plan_create 4、feedback_retest_create 1、feedback_task_update 3、followup_decision 53、me_data_delete 2、model_config_update 6、session_create 16、session_evaluate 14、session_finish 14）。
  - 删除数据与音频（测试账号 `stage7.delete.1797936164@example.com`，user id=10）：创建并评估 1 场语音（含加密音频，3 轮均上传录音）与 1 场文字面试，并生成短板诊断与 12 项练习计划；删除前验证加密音频文件存在于 `/data/audio`。`DELETE /api/v1/me/data` 返回 200：`sessions=2, turns=6, evaluations=33, reports=2, diagnoses=1, practice_plans=1, plan_tasks=12, audio_files_found=3, audio_files_deleted=3`；3 个 `.enc` 文件在卷内全部不存在，卷内音频文件数相应减少 3（11→8）；数据库该用户 sessions/turns/reports/diagnoses/plans 计数均为 0；其他学生（user id=1）场次数不受影响；账号 `/me` 仍返回 200，`GET /me/sessions` 返回空列表；旧场次报告返回 404 `SESSION_NOT_FOUND`，诊断返回 409 `INSUFFICIENT_EVALUATED_SESSIONS`，计划 404 `PLAN_NOT_FOUND`，成长曲线返回空序列；写入 `me_data_delete` 审计（含删除计数，audit_logs 保留）。
  - 备份脚本：`./scripts/backup_db.sh .tmp/backups` 生成 `mock_interview-20261222-184150.sql.gz`（682,817 字节）；`gzip -t` 通过；解压内容包含 `PostgreSQL database dump` 与 18 条 `CREATE TABLE`（含 users、interview_sessions、evaluations、reports、diagnoses、model_configs 等）；脚本已设置可执行位（100755），`backups/` 已 gitignore，验收备份文件已删除。
  - 降级全链路故障注入（自动化脚本 `.tmp/stage7_degrade.py` 26 项断言全部通过；临时将 `.env` 改为无效 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL=http://127.0.0.1:9`、`EMBEDDING_BASE_URL=http://127.0.0.1:9`、`ASR_MODE=disabled` 并重启 API，测试后恢复 `.env` 且 `cmp` 校验一致并重启）：测试账号 `stage7.degrade.1797936237@example.com`（user id=11）。
    - 文字场次 #15（1 题 3 轮，总分 28.2、等级待提升）：开场 LLM 调用失败自动模板话术；追问决策来源为 `fallback_rule/fallback_rule/rule`（无 llm 来源）；会话 `degraded_events` 记录 `llm/llm_request_failed`、`rag/embedding_unavailable`、`scoring_rag/embedding_unavailable`、`scoring_llm/llm_request_failed`；评估仍生成 4 内容维报告，`scoring.llm_fallback_used=true`、`rag_available=false`、`content_models=["rule-fallback-v1"]`，所有证据仍引用回答原句；`session_create`/`followup_decision`/`session_evaluate` 审计详情分别记录对应降级事件与标志。
    - 语音场次 #16：`ASR_MODE=disabled` 时上传授权音频返回 200 `text_fallback`、`asr_status=degraded`、`fallback_mode=text`、`degraded_event=asr/asr_unavailable`，卷内音频文件数未增加（不保存音频）；会话保持 `asking` 并提示改文字输入；随后文字作答完成并评估，报告表达 3 维标注「无语音数据」，`degraded_events` 记录 ASR 与 LLM/RAG 降级；`asr_degraded` 审计含 `asr_mode=disabled, fallback_mode=text`。
    - 降级环境期间 `GET /admin/model-config` 如实显示 deepseek 密钥已配置（来自临时 .env 无效 Key）、base_url 为故障注入地址、ASR mode=disabled、Embedding base_url 为故障注入地址；恢复 `.env` 并重启后 admin model-config 恢复 deepseek 未配置/默认地址、embedding `bge_http` 原地址、asr `whisper_local`。
  - 浏览器验收：管理员登录 `/admin` 显示真实统计（脚本后累计：注册用户 11、场次 14、已评估 11、报告 11 平均总分 39.6、诊断 3、任务 1/30、岗位分布与常见短板）、三张模型配置卡、审计日志 181 条/10 页/15 类动作与备份说明；在 DeepSeek 配置卡将 quota 设为 100 保存后出现「deepseek 配置已保存并写入审计日志（密钥仍只读自 .env）」，审计列表自动刷新出现 `model_config_update`；恢复 quota 为空后数据库恢复 quota=NULL 与原 degrade_policy；动作筛选 `model_config_update` 返回 4 行且全部匹配，筛选 `answer_submit` 每页 20 行、下一页不同并显示「第 2 / 3 页」，控制台无错误。教师登录访问 `/admin` 显示「无权访问系统管理」。降级测试学生打开 `/interview/15/report` 显示「降级与数据说明」，包含模型调用失败、评分时知识库检索不可用、模型评分失败并重试 1 次后切换规则降级、`rule-fallback-v1` 与总分 28.2，控制台无错误。新注册空数据学生在 `/me` 点击「删除我的面试数据」弹出确认框，取消可关闭，确认后显示删除统计（0 场）与保留审计日志说明，页面页脚为阶段 7，控制台无错误。
  - 服务与迁移：`alembic current` 为 `0007_admin (head)`，`alembic check` 输出 `No new upgrade operations detected`；`/health` 返回 `version=0.8.0`；`db/api/web` 均 healthy，前端 200；最终数据库 users=12、sessions=14、reports=11、diagnoses=3、practice_plans=3、plan_tasks=30，音频卷 8 个 `.enc` 文件。
- Git：commit `c979d74ed244479c175eda91c218969dd9648641`（提交信息 `stage7: 系统管理与降级安全 统计、模型配置、审计日志、备份与数据删除`）与 `d6112313c89f20b1dac906907b932a64062ec595`（`stage7: 备份脚本 设置可执行权限`），分支 main；阶段日志随本次独立提交 `stage7: 阶段日志 记录系统管理与降级安全验收结果` 记录
- 未完成/风险：`model_configs` 中模型名/接口/配额/降级策略为管理员登记与审计用途，实际运行时参数仍以容器 `.env`/进程环境为准（接口 `runtime` 字段如实返回，页面与 README 已说明；密钥从不入库）；降级验收通过临时修改本地 `.env` 注入无效 Key/不可达地址/关闭 ASR 完成，未使用真实 DeepSeek/云端 ASR Key；音视频私有卷备份需运维单独处理（README 已说明）。阶段 8 测试用例、演示数据与答辩材料按计划后续完成。无其他风险。
- 砍功能记录：无


## 阶段8 测试与答辩准备 — 2026-12-22
- 内容：新增评分合理性验证脚本 `backend/app/scripts/validate_scoring.py`（真实题库 5 题高/中/低三档排序、同回答重复 3 次一致性、两维拉开对照）；新增演示数据预置脚本 `backend/app/scripts/seed_demo.py`（幂等，为学生 `student@example.com` 预置 3 场已评估面试含平行复测，并生成诊断与一周计划）；新增 `TEST_REPORT.md`（测试环境/总览、六模块功能用例表、§11 评分合理性验证、三类降级独立故障注入、安全测试、Chrome 录音兼容、第三岗位配置驱动证明、演示数据、§12 审核清单 13 项与 §1 对照 20 条、未验证限制与复现命令）；新增 `DEMO_SCRIPT.md`（10 分钟答辩演示脚本与应急降级预案）；版本升至 0.9.0，更新首页/页脚/录音授权文案（删除能力已在个人中心上线）与导航文案；`.gitignore` 增补 `*.enc`；README 增补阶段 8 说明与 `seed_demo`/测试材料入口
- 验收：
  - 全量功能/安全/配置驱动回归（`.tmp/stage8_suite.py`，62 项断言全部通过）：账号与 RBAC 15/15（未登录/无效令牌 401、错误密码 401、学生查他人资料/教师查学生/学生教师访问管理接口/学生访问教师汇总/跨用户场次报告 403、管理员查用户无密码哈希、教师汇总仅 3 个聚合键、全部密码 `$2b$12$` 长度 60、无明文密码）；岗位题库与知识库 14/14（两岗位数据 52 节点/14 能力/60 题/52 资源/23 文档/106 片段、Java 四类题齐全、BGE-M3 检索 Top1>0.4）；语音链路 13/13（未授权上传 403 `AUDIO_CONSENT_REQUIRED` 且不落盘、授权上传转写 `transcribed`、修正确认、追问决策、本人回放为 RIFF WAV、教师/其他学生 403、未登录 401、回放含特征与音频标记）；评估与报告 8/8（语音场次 7 维报告、evidence 均含回答原句、模型/提示词/温度落库、亮点/不足/建议/同岗位均值、PDF `%PDF-` 与 `%%EOF`、Markdown 含逐维依据、教师导出 403）；安全测试 2/2（加密音频存在且删除后不存在、删除会话与音频计数一致）；闭环反馈 6/6（演示前测 #17→复测 #18 对比提升 +69.7 与 7 维表、诊断依据最近 2 场、推荐真实失分率、计划可读、成长曲线含 #17/#18/#19 且标注 #18 复测、后测报告 96.1 优秀含原句证据）；系统管理 3/3（统计字段齐全、三 provider 密钥只读 .env、审计分页与动作齐全）。
  - 配置驱动第三岗位（零代码改动）：管理员 API 创建岗位 `stage8_third_937159`（id=4，名称「数据分析工程师（第三岗位配置演示）」）→ 添加技能节点「数据分析基础」→ 7 维能力模型（权重合计 1.0 与 1/3/5 锚点）→ 1 道技术题（4 条参考要点）→ 新学生建场（文字 1 题适中）→ 作答/追问/结束→评估报告 4 维（总分 42.6、表达 3 维标注无语音数据）→ 回放可读；随后删除测试学生会话数据并删除岗位（204、技能树 404），岗位表恢复 2 个、残留场次 0。
  - 评分合理性验证（`docker compose exec -T api python -m app.scripts.validate_scoring`，输出见 `.tmp/out8/scoring_validation.json`）：模式 `rule_fallback`（`llm_configured=false`，`rule-fallback-v1 / rule-content-v1 / T=0.0`）。5 道真实 Java 技术题高/中/低三档内容总分：低档均为 24.5；中档 61.9/59.5/54.8/53.5/54.4（平均 56.8）；高档均为 96.1；**排序 5/5 全部满足 高>中>低**。维度平均（低/中/高）：技术正确性 22.2/56.9/95.0、知识深度 18.2/58.1/97.0、逻辑严谨性 34.8/59.0/97.5、岗位匹配度 27.2/50.9/95.0。同一高档回答重复评分 3 次，4 维与内容总分最大分差均为 0.0（报告已明确标注为确定性规则降级结果，不代表 LLM 评分者内一致性）。维度区分对照（第 1 题）：技术要点型 技术正确性 95.0、知识深度 85.0、逻辑严谨性 77.5、岗位匹配度 75.0、内容总分 85.5；结构/深度词堆砌型（几乎不覆盖要点）技术正确性 30.0、知识深度 42.0、逻辑严谨性 75.0、岗位匹配度 55.0、内容总分 46.6；技术要点型 技术−逻辑 +17.5，结构型 逻辑−技术 +45.0、深度−技术 +12.0，两维可明显区分。
  - 三类降级独立故障注入（各场景临时修改本地 `.env` 单独注入并重启 API，测试后恢复且 `cmp` 校验一致；`.tmp/out8/degrade_*.json`）：LLM 不可用（临时无效 Key + 不可达 LLM 地址，RAG/ASR 正常）9/9 通过，文字会话 #22 总分 33.7，事件 `llm/llm_request_failed`、`scoring_llm/llm_request_failed`，`llm_fallback_used=true`、`rag_available=true`；Embedding 不可用（不可达 Embedding 地址，LLM 默认占位符）8/8 通过，文字会话 #23 总分 33.7，事件含 `rag/embedding_unavailable`、`scoring_rag/embedding_unavailable`，`rag_available=false`；ASR 关闭（`ASR_MODE=disabled`）8/8 通过，语音会话 #24 总分 33.7，上传返回 `text_fallback`、不保存音频（卷内文件数不变）、转文字完成并评估、报告表达 3 维「无语音数据」、`asr_degraded` 审计已记录。
  - 演示数据预置：`seed_demo` 首次执行创建预置学生 `student@example.com` 的 #17 前测（2 题、文字、总分 26.4 待提升）、#18 复测（`is_retest_of=17`，总分 96.1 优秀，提升 +69.7；平行匹配：前测题 #10→#6 同类别同难度、#14→#12 同节点同难度）、#19 第三场（总分 56.8 合格），生成诊断 id=5（依据 #18/#19；短板节点 SQL优化与执行计划 43.3%、Spring IoC与AOP 43.0%、AQS 与 CAS 3.9%；短板维度 岗位匹配度、技术正确性）与计划 id=1（9 项，因该演示学生当前周已存在计划按幂等返回）；重复执行输出 `skipped=true` 并返回同一组场次 ID；数据库核对 #17/#18/#19 均 evaluated，#18 `is_retest_of=17`，报告分数 26.4/96.1/56.8 一致。
  - 备份脚本复测：`./scripts/backup_db.sh .tmp/backups8` 生成 711,672 字节 `.sql.gz`，`gzip -t` 通过，解压含 18 条 `CREATE TABLE`；验收备份已删除。
  - 安全与仓库扫描：`git ls-files` 敏感文件检查仅 `.env.example`（无 `.env`、`.enc/.wav/.mp3/.webm/.ogg/.flac`、`.db/.sqlite/.dump`、`backups/`、`.tmp/`、`node_modules`）；`git grep` 检索本地 `.env` 中 JWT_SECRET/AUDIO_ENCRYPTION_KEY/EMBEDDING_API_KEY 的值命中 0 次，`sk-` 形态字符串命中 0 次；`.gitignore` 已加入 `*.enc`，`git check-ignore` 确认 `.env`、`backups/*.sql.gz`、`.tmp/*.wav`、`*.enc` 均被忽略。
  - 浏览器验收：学生登录 `/feedback?position_id=1` 显示诊断（依据 #18/#19）、资源推荐真实失分率、7 天计划、成长曲线含 #17/#18/#19（#18 标注复测前测 #17）与复测对比入口；打开 `/feedback/retest?pre=17&post=18` 显示总分提升 +69.7、内容 4 维提升 +71.9/+75.9/+61.4/+64.4、表达 3 维「无语音数据」、2 张平行题卡与练习效应/测量误差说明，控制台无错误。Chrome 语音授权流程：`isSecureContext=true`、`navigator.mediaDevices.getUserMedia` 与 `MediaRecorder` 可用；点击「开始录音」弹出录音授权确认（说明用途、加密私有存储、仅本人回放与个人中心删除入口），点击「取消」不进入录音状态且弹窗关闭；再次点击并同意后弹窗关闭并调用录音接口；本机无物理麦克风，headless Chrome 未能完成真实硬件采集，阶段 4 已通过 Web Audio 注入中文语音流 + 真实 MediaRecorder 走通上传/转写/修正/回放链路，已在测试报告如实注明需在有麦克风的桌面 Chrome 复核。更新后的首页显示“阶段 8 测试与答辩准备”、`/health` 版本 0.9.0、六模块均“已交付并通过阶段验收”，控制台无错误。
  - 服务与状态：`alembic current` 为 `0007_admin (head)`；`/health` 返回 `version=0.9.0`；`db/api/web` 均 healthy，前端 200；最终数据库 users=18、sessions=20、reports=17、diagnoses=4、practice_plans=3、plan_tasks=30、positions=2，音频私有卷 8 个 `.enc`；测试报告 `TEST_REPORT.md` 与演示脚本 `DEMO_SCRIPT.md` 已入库，README 增补阶段 8 入口与 `seed_demo` 说明。
- Git：commit `2b26db70ba7a7a24467494f423870613c16af722`，分支 main，提交信息 `stage8: 测试与答辩准备 全量回归、评分验证与演示预置`；阶段日志随本次独立提交 `stage8: 阶段日志 记录测试与答辩准备验收结果` 记录
- 未完成/风险：本环境未提供真实 DeepSeek API Key，开场/追问/内容评分的 LLM 在线调用与对应模型日志未实测（代码已实现并通过显式规则降级路径验收）；云端 ASR（`ASR_MODE=openai`）无 Key 未实测，使用本地 faster-whisper small 验证；Chrome 真实物理麦克风硬件采集与系统权限弹窗未在本机完成（授权弹窗/取消/同意调用与 MediaRecorder 可用性已测，阶段 4 注入流链路已验证），答辩前建议在有麦克风的桌面 Chrome 复核一次；评分合理性验证（排序/重复/维度区分）结果来自规则降级评分器，配置真实 Key 后需重新运行 `validate_scoring` 记录 LLM 结果；`model_configs` 仅作登记与审计，运行时参数仍以 `.env` 为准；论文侧材料（综述/开题/外文翻译/正文）不在本系统仓库范围。
- 砍功能记录：无


## P0-1 修 LLM 评分 evidence 校验 bug — 2026-12-22
- 改动文件：`backend/app/services/scoring_engine.py`
- 改动内容：新增 `_normalize_for_match`（去标点空白并转小写）与 `_extract_quoted_fragments`（支持中英文双引号/书名式引号片段提取）；`_validate_llm_payload` 不再要求 LLM evidence 精确包含代码预选截断句（`_select_excerpt(...max_len=24)`），改为要求 evidence 中至少一个引号片段去标点空白后是回答原文子串（长度≥4），无引号或引号内容非原文子串均判定失败；保持失败重试 1 次（共 2 次调用）后降级规则分并记录 `scoring_llm/llm_request_failed` 降级事件；系统提示词补充“引号引用原文连续片段，不得改写或编造”。
- 验收结果：
  - 单元验证（容器内调用 `_validate_llm_payload`）：长回答中间句引号片段（非自动选句）通过；引号内含空格/标点差异（去标点空白后包含）通过；编造引号片段拒绝（`evidence 引号片段不是回答原文子串`）；无引号拒绝（`evidence 未引用回答原句`）；缺 score 拒绝。
  - 评分路径验证（monkeypatch `llm_client.chat_json` 模拟 LLM 返回，不依赖外网）：有效 evidence 走 LLM 路径 `source=llm, score=86.0, model=deepseek-chat, prompt=content-score-v1, temperature=0.1`，证据含“回答原句”与原始引用；首次返回编造引号、第二次返回合法引号时重试 1 次成功（调用 2 次，`source=llm`）；两次均非法时降级 `source=rule_fallback, model=rule-fallback-v1, temperature=0.0, degraded_reason=llm_request_failed`，调用 2 次，规则说明包含“模型评分失败并重试 1 次，已降级为规则评分”。
  - 局限：本机 `.env` 的 `DEEPSEEK_API_KEY` 仍为占位符、无真实 DeepSeek Key，未能执行“真实 Key 下 3 道长回答走 LLM 路径”的外部验收；已用本地可控的 OpenAI 兼容接口实现完成逻辑验证，真实 Key 验收需配置后重跑。
- commit 哈希：`7eac0016f5e3852fd09fb111a330c038d2f2dae7`（`fix: 评分引擎 修复LLM evidence校验按原句子串匹配`；阶段日志随本次独立提交记录）
- 遗留问题：真实 DeepSeek Key 下 3 道长回答的 LLM 在线调用与模型调用日志待配置真实 Key 后验证。


## P0-2 真实链路跑通 — 2026-12-22
- 改动文件：`backend/app/services/llm_log.py`（新增）、`backend/app/services/scoring_engine.py`、`backend/app/services/evaluation.py`、`backend/app/services/interview.py`、`backend/app/services/feedback.py`、`README.md`
- 改动内容：新增 `llm_call` 审计日志（`log_llm_call`）：在开场生成、过渡语、追问决策、内容分维度评分实际调用 LLM 时记录 purpose/model/success/latency_ms/prompt_version/temperature/attempts/error/session_id/turn_id 等，失败也记录；`DimensionScoreResult` 增加 `llm_attempts/llm_latency_ms/llm_error`，评估服务逐维落 `llm_call` 审计；README 新增“真实模式配置步骤（DeepSeek / BGE-M3 / ASR）”与验收方法。
- 验收结果：
  - 当前本地 `.env` 真实模式状态：`EMBEDDING_MODE=bge_http`（`BAAI/bge-m3`，`http://host.docker.internal:8002`，1024 维可用）、`ASR_MODE=whisper_local`（faster-whisper small，CPU int8，启用）；`DEEPSEEK_API_KEY` 仍为占位符 `replace-with-deepseek-api-key`，**本机无真实 DeepSeek Key，无法执行真实云端 LLM 调用验收（P0-2 阻塞项）**。
  - 真实本地语音全链路（不依赖 Mock，BGE-M3 + faster-whisper 实际运行；`.tmp/p02_voice.py` 21/21 通过）：测试学生 `p02.voice.1797940393@example.com`（user id=19）完成两场语音面试（场次 #26 3 轮含追问、3 次真实 WAV 上传转写；场次 #27 1 轮），流程覆盖组卷→语音作答→ASR 转写→表达特征→追问→逐题逐维评分→7 维报告→闭环（诊断 7 维均分、推荐、12 项练习计划）。两场报告均 `expression_available=true`、内容 4 维 + 表达 3 维（语速/清晰度/自信度）、总分 43.5；`scoring.rag_available=true`、`content_models=["rule-fallback-v1"]`（因无 LLM Key 显式降级），无 `rag/scoring_rag` 降级事件；逐题证据含“回答原句”与真实 BGE 检索片段编号（非“无”）；数据库 `interview_turns` 留存 `asr_raw_text/asr_confidence/speech_features/answer_audio_path`（≥4 条）；本场因 `llm_client.is_configured=false` 无 `llm_call` 审计行（符合预期）。
  - LLM 调用路径与日志（本机无真实 Key，使用临时本地 OpenAI 兼容 Mock 服务模拟 DeepSeek 响应验证代码与留档链路；`.tmp/p02_mock_llm.py` 14/14 通过，测试后恢复 `.env` 并 `cmp` 校验一致）：会话 #29（2 题 6 轮，总分 85.0，内容分 85.0 = 技术 86.0/深度 82.0/逻辑 88.0/岗位 84.0）；开场与过渡语由模型生成（`【Mock LLM 开场】`/`【Mock LLM 过渡】`），4 次追问/换题决策 `source=llm`（达到单题 2 次追问上限时的结束决策按规则，符合既有上限逻辑）；6 轮长回答的 24 条内容维度评估全部走 LLM 路径（model=`deepseek-chat`、prompt_version=`content-score-v1`、temperature=0.1），evidence 含原句引用且无降级；`audit_logs` 新增 `llm_call` 30 条（opening 1、transition 1、followup_decision 4、content_scoring 24），均含 model/success/latency_ms/prompt_version/temperature，全部 success=true；`session_evaluate` 审计 `llm_fallback_used=false`、`rag_available=true`。
  - 局限：上述 Mock 验证只证明“配置了 Key 时”的调用、解析、日志与证据校验代码路径；**真实 DeepSeek 在线调用、真实响应质量与真实调用日志待用户提供真实 `DEEPSEEK_API_KEY` 后按 README 真实模式步骤复验**（本环境严格遵守密钥仅进 `.env`、不索要/不编造 Key）。P0-1 的“真实 Key 下 3 道长回答”同样待真实 Key 复核。
- commit 哈希：`90e09e79811ba68c841f4ce5bfdcac9a8efae4a9`（`fix: 真实链路 接入LLM调用审计日志与真实模式配置说明`；阶段日志随本次独立提交记录）
- 遗留问题：真实 DeepSeek Key 缺失导致 P0-2“配 DeepSeek Key + 真实云端模型调用日志”未完成；本地 BGE-M3 / faster-whisper 真实链路已跑通；P0-1 真实 Key 复核同样待办。


## P0-3 RAG 降级明示 — 2026-12-22
- 改动文件：`backend/app/core/config.py`、`backend/app/services/knowledge.py`、`backend/app/services/evaluation.py`、`backend/app/services/interview.py`、`backend/app/schemas/catalog.py`、`backend/app/services/report_export.py`、`docker-compose.yml`、`.env.example`、`frontend/lib/api.ts`、`frontend/app/interview/[id]/report/page.tsx`、`frontend/app/positions/page.tsx`、`README.md`
- 改动内容：新增 `KNOWLEDGE_MIN_SIMILARITY`（默认 0.35，compose/env 可配），`search_knowledge` 取更多候选并按余弦相似度阈值过滤，低于阈值的结果不返回、不进入提示词/证据；新增 `rag_mode_info()` 返回 `embedding_mode/embedding_model/rag_semantic/rag_mode_label`（hash 模式标注“降级：哈希检索（非语义，仅开发兜底）”）；hash 模式下追问与评分跳过 RAG 引用，记录 `rag/hash_embedding_degraded` 与 `scoring_rag/hash_embedding_degraded` 降级事件，报告 `scoring.rag_available=false`、`rag_semantic=false`、`rag_degraded_reason=hash_embedding_degraded`，不再以 `rag_available=true` 冒充语义 RAG；报告 `dimension_scores.scoring` 增加 embedding 模式/模型/语义标志/标签/阈值字段；Markdown/PDF 导出增加 Embedding 模式与 RAG 状态说明；前端报告页新增 `rag-mode` 区块（BGE 语义可用 / hash 降级明示），岗位库知识检索展示 Embedding 模式、RAG 标签、阈值与过滤数量；README 增补阈值变量说明。
- 验收结果：
  - BGE-M3 模式（`.env` 默认 `EMBEDDING_MODE=bge_http`，`BAAI/bge-m3`）：`.tmp/p03_rag.py bge_http` 11/11 通过。检索 API `embedding_mode=bge_http`、`rag_semantic=true`、`rag_mode_label=语义检索（BAAI/bge-m3）`、`min_similarity=0.35`，主查询返回片段相似度均 ≥0.35（Top1 ≥0.5）；低相关查询（“量子力学诗歌与烹饪菜谱”）仅返回阈值以上的 1 条（0.3785），过滤低于阈值候选 39 个。新建文字场次 #30（测试学生 `p03.bge_http.1797940697@example.com`）评估报告：内容证据含真实检索片段编号，`rag_available=true`、`rag_semantic=true`、`rag_degraded_reason=null`，无 rag/scoring_rag 降级事件；Markdown 导出含“Embedding 模式”和“语义检索”；PDF 导出 200 且 `%PDF-`。
  - hash 模式（临时将 `EMBEDDING_MODE=hash` 并重启 API，测试后恢复 `.env` 且 `cmp` 校验一致）：`.tmp/p03_rag.py hash` 10/10 通过。检索 API `embedding_mode=hash`、`embedding_model=dev-hash-1024`、`rag_semantic=false`、标签为“降级：哈希检索（非语义，仅开发兜底）”；当前知识片段为 BGE-M3 向量，hash 模式无匹配片段返回 0 条。新建文字场次 #31（测试学生 `p03.hash.1797940709@example.com`）报告：`rag_available=false`、`rag_semantic=false`、`rag_degraded_reason=hash_embedding_degraded`，降级事件包含 `rag/hash_embedding_degraded` 与 `scoring_rag/hash_embedding_degraded`，所有内容证据“检索片段编号：无”，Markdown 导出含“降级：哈希检索”与 Embedding 模式 hash。
  - 浏览器验收：学生 `/positions` 知识检索展示 `Embedding 模式：bge_http（BAAI/bge-m3） · 语义检索（BAAI/bge-m3） · 相似度阈值 0.35`；BGE 报告页 `rag-mode` 显示“语义 RAG 可用：评分依据中已引用相似度阈值以上的检索片段编号”；hash 报告页显示“降级：哈希检索（非语义）——不视为语义 RAG，未引用检索片段”，控制台无错误。
- commit 哈希：`22461a7527ca938fe8099f176bb59a5bb0898e54`（`fix: RAG降级明示 哈希检索标注与相似度阈值过滤`；阶段日志随本次独立提交记录）
- 遗留问题：无（hash 模式下因库内向量为 BGE-M3 无匹配片段返回空属预期；未重新向量化 hash 语料，未影响 BGE 主路径）。


## P0-4 chunks 补齐 — 2026-12-22
- 改动文件：`backend/app/seed_data/java_knowledge.py`、`backend/app/seed_data/frontend_knowledge.py`、`backend/app/seed_data/java_catalog.py`、`backend/app/seed_data/frontend_catalog.py`、`backend/app/scripts/seed_catalog.py`
- 改动内容：Java 知识文档由 21 篇扩至 35 篇（新增 JVM 调优、并发容器与阻塞队列、NIO、设计模式与分层、缓存一致性、消息中间件、Stream、Spring Boot 启动流程、性能压测、Spring MVC 请求链路、线程池源码、类加载机制、MySQL 锁、Redis 数据结构与分布式锁等主题，并追加工程落地补充段落）；Web 前端知识文档由 12 篇扩至 43 篇（新增 CSS 布局、作用域闭包原型链、事件循环异步、虚拟 DOM、渲染流程、TypeScript、状态管理、工程化、测试、安全进阶、监控、移动可访问性、路由缓存、组件设计、WebSocket、表单交互、SSR/SEO、国际化、离线 PWA、性能预算、Vue 响应式、Hooks 深入、路由权限、CORS、图片字体优化、错误边界、CSS 动画、设计模式、鉴权、微前端、数据结构算法等主题）；种子校验删除合计口径 `total_chunks_all` 及其输出，改为按岗位校验 `chunk_count >= 100`，并新增资源类型齐全（知识点/面试题/沟通技巧）与沟通技巧资源必须带 URL 的校验；`sync_resources` 支持第 5 个元组元素写入 `resources.url`；两岗位资源池各补 4 条“沟通技巧”资源并填入真实外部链接（The Muse STAR、Tech Interview Handbook、Indeed 沟通与反问技巧）。
- 验收结果：
  - 种子脚本输出（BGE-M3 真实向量化后复跑，二次运行全部 skipped 幂等）：`java_backend: nodes=26, competencies=7, questions=30 {'tech': 12, 'project': 6, 'scenario': 6, 'behavior': 6}, resources=30 {'知识点': 22, '面试题': 4, '沟通技巧': 4} (with_url=4), docs=35, chunks=101 (reembedded=0, skipped=35)`；`web_frontend: nodes=26, competencies=7, questions=30 {'tech': 12, 'project': 6, 'scenario': 6, 'behavior': 6}, resources=30 {'知识点': 18, '面试题': 8, '沟通技巧': 4} (with_url=4), docs=43, chunks=102 (reembedded=0, skipped=43)`。每岗位 chunks 均 ≥100（Java 101、前端 102），原合计口径校验与输出已删除；数据库核对 `java_backend chunks=101 docs=35`、`web_frontend chunks=102 docs=43`，4 条沟通技巧资源 URL 均已落库。
  - 修正首次补文档时前端两篇同名文档（《JavaScript 作用域、闭包与原型链》《TypeScript 类型系统与工程实践》）因 `ingest_document(replace=True)` 覆盖原有长文导致切片回落的问题：将新增短文重命名为《JavaScript 作用域链、闭包与原型继承进阶》《TypeScript 类型设计与严格模式实践》，重跑后 43 篇文档标题全部唯一、切片 102。
  - 口径说明：任务指令写“四类资源齐全”，但设计书 §5 `resources.type(知识点/面试题/沟通技巧)`、数据库 `ck_resources_type` 约束与 `ResourceType` schema 均只定义三类资源；本项未擅自新增第四类或修改设计书口径，已确保设计书定义的三类资源齐全（每岗位均有知识点、面试题、沟通技巧且沟通技巧带真实外链）及四类题库齐全（tech/project/scenario/behavior 均在阈值以上），列为遗留问题待确认。
- commit 哈希：`41db5366fd0cf0577838d66a0c8502b0387b5250`（`fix: 种子数据 两岗位知识库补齐与沟通技巧资源`；阶段日志随本次独立提交记录）
- 遗留问题：“四类资源齐全”与设计书/数据库仅有三类资源类型（知识点/面试题/沟通技巧）存在口径差异，需确认第四类资源名称并同步设计书与迁移后再补；其余知识文档为自编复习资料（source 已注明），并非外部版权原文。
