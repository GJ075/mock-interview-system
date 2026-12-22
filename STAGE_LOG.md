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
