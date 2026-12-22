from app.seed_data.common import COMMON_REASON_TEMPLATE

FRONTEND_CATALOG = {
    "position": {
        "code": "web_frontend",
        "name": "Web 前端开发工程师",
        "description": "负责使用 HTML、CSS、JavaScript、TypeScript 与主流框架构建高质量 Web 界面，关注组件设计、工程化、性能优化、浏览器网络与前端安全。",
        "tech_stack": [
            "HTML5",
            "CSS3",
            "JavaScript ES2023+",
            "TypeScript",
            "React/Vue 3",
            "Vite/Webpack",
            "Node.js",
            "浏览器性能",
            "HTTP/HTTPS",
            "前端安全",
        ],
        "interview_template": {
            "default_question_count": 6,
            "default_duration_minutes": 25,
            "category_ratios": {"tech": 0.4, "project": 0.3, "scenario": 0.2, "behavior": 0.1},
            "interviewer_styles": ["温和", "严格", "专业"],
            "stages": [
                {"key": "intro", "name": "开场与自我介绍", "prompt": "请用 1 分钟介绍与 Web 前端相关的经历。"},
                {"key": "technical", "name": "技术知识", "prompt": "围绕 JavaScript、TypeScript、框架、工程化与浏览器原理提问。"},
                {"key": "project", "name": "项目深挖", "prompt": "追问项目背景、个人贡献、性能指标与工程实践。"},
                {"key": "scenario", "name": "场景设计", "prompt": "给出线上或交互场景，考察定位思路与方案权衡。"},
                {"key": "behavior", "name": "行为面试", "prompt": "用 STAR 方法提问协作、质量意识与学习能力。"},
                {"key": "closing", "name": "反问与收尾", "prompt": "说明后续评估与改进流程。"},
            ],
        },
        "is_active": True,
    },
    "skill_tree": [
        {
            "name": "HTML/CSS 基础",
            "weight": 0.08,
            "children": [
                {"name": "语义化与可访问性", "weight": 0.04},
                {
                    "name": "布局与响应式",
                    "weight": 0.04,
                    "children": [
                        {"name": "CSS 现代布局与容器查询", "weight": 0.02},
                    ],
                },
            ],
        },
        {
            "name": "JavaScript 核心",
            "weight": 0.16,
            "children": [
                {
                    "name": "作用域与原型",
                    "weight": 0.08,
                    "children": [
                        {"name": "闭包与内存管理", "weight": 0.04},
                    ],
                },
                {
                    "name": "异步与事件循环",
                    "weight": 0.08,
                    "children": [
                        {"name": "Promise 原理与实现", "weight": 0.04},
                    ],
                },
            ],
        },
        {
            "name": "TypeScript",
            "weight": 0.1,
            "children": [
                {"name": "类型系统", "weight": 0.05},
                {
                    "name": "泛型与类型体操",
                    "weight": 0.05,
                    "children": [
                        {"name": "条件类型与 infer", "weight": 0.025},
                    ],
                },
            ],
        },
        {
            "name": "前端框架",
            "weight": 0.2,
            "children": [
                {
                    "name": "组件与状态管理",
                    "weight": 0.1,
                    "children": [
                        {"name": "微前端与模块联邦", "weight": 0.05},
                    ],
                },
                {
                    "name": "渲染机制与路由",
                    "weight": 0.1,
                    "children": [
                        {"name": "虚拟 DOM 与 Diff", "weight": 0.05},
                    ],
                },
            ],
        },
        {
            "name": "工程化",
            "weight": 0.12,
            "children": [
                {
                    "name": "构建工具与模块化",
                    "weight": 0.06,
                    "children": [
                        {"name": "Vite/Webpack 构建优化", "weight": 0.03},
                    ],
                },
                {"name": "Git与代码规范", "weight": 0.06},
            ],
        },
        {
            "name": "性能优化",
            "weight": 0.14,
            "children": [
                {
                    "name": "加载性能优化",
                    "weight": 0.07,
                    "children": [
                        {"name": "Core Web Vitals 与优化", "weight": 0.04},
                    ],
                },
                {
                    "name": "渲染性能与监控",
                    "weight": 0.07,
                    "children": [
                        {"name": "长任务拆分与调度", "weight": 0.035},
                    ],
                },
            ],
        },
        {
            "name": "网络与安全",
            "weight": 0.2,
            "children": [
                {
                    "name": "HTTP 与浏览器缓存",
                    "weight": 0.1,
                    "children": [
                        {"name": "HTTP2 与 HTTP3 请求优化", "weight": 0.05},
                    ],
                },
                {
                    "name": "前端安全",
                    "weight": 0.1,
                    "children": [
                        {"name": "内容安全策略 CSP", "weight": 0.05},
                    ],
                },
            ],
        },
    ],
    "competency_model": [
        {
            "dimension": "技术正确性",
            "weight": 0.25,
            "anchors": {
                "1": "核心概念错误或答非所问，关键术语混淆且无法自圆其说",
                "3": "主干结论正确，但细节存在错误或遗漏重要边界条件",
                "5": "概念准确无误，能指出常见误解并结合前端场景给出正确用法",
            },
        },
        {
            "dimension": "知识深度",
            "weight": 0.20,
            "anchors": {
                "1": "只能复述名词或结论，无法说明原因与实现机制",
                "3": "能说明基本用法和主要原理，但对边界条件与工程取舍理解有限",
                "5": "能讲清底层原理、适用边界与性能取舍，并联系实际工程案例",
            },
        },
        {
            "dimension": "逻辑严谨性",
            "weight": 0.15,
            "anchors": {
                "1": "观点零散，缺少结论与论据，前后矛盾",
                "3": "有一定结构，但论据与结论之间存在跳步或衔接不紧",
                "5": "结论先行、分层展开、因果闭合，能主动说明前提与反例",
            },
        },
        {
            "dimension": "岗位匹配度",
            "weight": 0.10,
            "anchors": {
                "1": "回答与目标岗位无关，无法体现 Web 前端所需能力",
                "3": "回答方向基本匹配，但缺少岗位场景或项目证据支撑",
                "5": "紧扣 Web 前端技能树与工程实践，能用具体项目细节证明能力",
            },
        },
        {
            "dimension": "语速",
            "weight": 0.10,
            "anchors": {
                "1": "语速明显超出 120-220 字/分钟参考区间，明显影响信息接收",
                "3": "语速略快或略慢，基本可听清，但节奏调整不够自然",
                "5": "语速处于 120-220 字/分钟参考区间，节奏平稳，重点处有停顿强调",
            },
        },
        {
            "dimension": "清晰度",
            "weight": 0.10,
            "anchors": {
                "1": "转写置信度低，填充词频繁，语句重复含糊，难以抓住要点",
                "3": "表达基本清楚，存在少量口头禅或句子不完整，要点可辨",
                "5": "吐字清晰、术语准确，填充词少，层次与要点清楚",
            },
        },
        {
            "dimension": "自信度",
            "weight": 0.10,
            "anchors": {
                "1": "长时间停顿或频繁自我否定，节奏明显犹豫（行为指标推断）",
                "3": "偶有停顿和犹豫，整体能完成回答，状态略有波动",
                "5": "停顿自然、语速稳定、语气坚定，能从容面对追问（行为指标推断）",
            },
        },
    ],
    "resources": [
        ("HTML/CSS 基础", "HTML 语义化与可访问性检查表", "知识点", "整理 landmark 标签、表单 label、alt、键盘焦点与 ARIA 使用边界，形成组件提交前的可访问性自查清单。"),
        ("HTML/CSS 基础/语义化与可访问性", "语义化标签与无障碍面试题", "面试题", "练习说明 header/nav/main/article/section 的使用场景，以及屏幕阅读器、焦点管理和对比度要求。"),
        ("HTML/CSS 基础/布局与响应式", "Flex、Grid 与响应式布局速查", "知识点", "对比 Flex 一维布局与 Grid 二维布局，掌握盒模型、BFC、移动优先断点与 clamp/minmax 的用法。"),
        ("JavaScript 核心", "JavaScript 核心机制知识地图", "知识点", "围绕执行上下文、作用域链、闭包、原型链、this、事件循环与垃圾回收建立可展开的知识地图。"),
        ("JavaScript 核心/作用域与原型", "闭包、原型链与 this 面试演练", "面试题", "准备闭包内存泄漏、原型继承、new 的过程、call/apply/bind 区别与箭头函数 this 的典型问法。"),
        ("JavaScript 核心/异步与事件循环", "事件循环与宏微任务", "知识点", "按调用栈、宏任务队列、微任务队列解释输出顺序，说明浏览器渲染时机与 setTimeout、Promise 的执行顺序。"),
        ("JavaScript 核心/异步与事件循环/Promise 原理与实现", "手写 Promise 与异步控制练习", "面试题", "掌握 Promise 三种状态、then 链式调用与值穿透，能口述或手写简化版 Promise.all 与并发控制。"),
        ("TypeScript", "TypeScript 类型系统核心清单", "知识点", "覆盖 interface/type、联合与交叉、类型收窄、unknown/never、类型断言边界与严格模式配置。"),
        ("TypeScript/类型系统", "unknown、any 与类型收窄练习", "面试题", "练习 typeof、in、instanceof、判别联合与自定义类型守卫，说明为什么公共 API 应优先使用 unknown。"),
        ("TypeScript/泛型与类型体操", "泛型与常用工具类型", "知识点", "掌握泛型约束、keyof、索引访问、映射类型、条件类型与 infer，熟悉 Partial、Pick、Omit、ReturnType 的实现。"),
        ("前端框架", "React/Vue 核心概念对照", "知识点", "对照组件化、响应式机制、生命周期/Hooks、状态提升、受控组件与副作用管理，准备按项目所用框架深入回答。"),
        ("前端框架/组件与状态管理", "组件拆分与状态管理面试题", "面试题", "练习说明展示组件与容器组件边界、状态提升、Context/Pinia/Redux 取舍以及避免不必要重渲染的方法。"),
        ("前端框架/渲染机制与路由", "渲染模式与前端路由", "知识点", "对比 CSR、SSR、SSG、同构渲染，说明 history/hash 路由、懒加载、路由守卫与首屏数据获取的差异。"),
        ("前端框架/渲染机制与路由/虚拟 DOM 与 Diff", "虚拟 DOM、Diff 与 key 的作用", "知识点", "讲清虚拟 DOM 的双重身份与性能边界，说明同层比较、key 的稳定性、列表 diff 与批量更新调度。"),
        ("工程化", "前端工程化面试框架", "知识点", "从模块化、构建工具、代码规范、测试、CI/CD 与产物分析六个维度组织回答，避免只背工具名。"),
        ("工程化/构建工具与模块化", "ESM、CommonJS 与依赖分析", "知识点", "对比静态导入与运行时加载、Tree Shaking 的前提、循环依赖表现以及依赖预构建的作用。"),
        ("工程化/构建工具与模块化/Vite/Webpack 构建优化", "Vite 与 Webpack 构建优化练习", "面试题", "练习说明 Vite 开发态 ESM 与预构建、生产态 Rollup，以及分包、缓存、压缩、Source Map 的优化取舍。"),
        ("工程化/Git与代码规范", "Git 协作规范与冲突处理", "知识点", "掌握分支模型、提交规范、rebase/merge 取舍、Code Review 检查项与回滚策略，准备一次冲突解决案例。"),
        ("性能优化", "前端性能优化指标与方法论", "知识点", "按加载、渲染、交互三个阶段梳理优化手段，强调先用 Lighthouse 与 Performance 面板定位再优化。"),
        ("性能优化/加载性能优化", "首屏加载优化清单", "知识点", "覆盖路由懒加载、图片格式与尺寸、字体加载、请求优先级、预加载、CDN 与缓存策略。"),
        ("性能优化/加载性能优化/Core Web Vitals 与优化", "Core Web Vitals 指标与案例", "面试题", "解释 LCP、INP、CLS 的定义与阈值，准备一个从指标采集到定位再到验证优化效果的完整案例。"),
        ("性能优化/渲染性能与监控", "重排重绘与长任务优化", "知识点", "理解浏览器渲染流水线、合成层、requestAnimationFrame、虚拟列表与 Web Worker，掌握 Performance 面板分析长任务。"),
        ("网络与安全", "浏览器网络与安全知识地图", "知识点", "串联 HTTP/HTTPS、缓存、跨域、Cookie 安全属性、XSS、CSRF、CSP 与供应链安全，形成分层防御思路。"),
        ("网络与安全/HTTP 与浏览器缓存", "强缓存、协商缓存与跨域", "知识点", "对比 Cache-Control、ETag、Last-Modified，说明 CORS 预检、简单请求与携带凭证的限制。"),
        ("网络与安全/前端安全", "XSS、CSRF 与前端防护面试题", "面试题", "区分存储型、反射型、DOM 型 XSS 的注入点与转义策略，说明 CSRF Token、SameSite 与 Origin 校验。"),
        ("HTML/CSS 基础/布局与响应式/CSS 现代布局与容器查询", "容器查询与现代 CSS 布局", "知识点", "掌握 container queries、:has()、subgrid 与逻辑属性的适用场景，说明组件级响应式与视口媒体查询的边界。"),
        ("JavaScript 核心/作用域与原型/闭包与内存管理", "闭包与前端内存泄漏排查", "面试题", "练习说明闭包延长变量生命周期的机制，以及定时器、事件监听、Detached DOM 导致的泄漏如何用 Memory 面板定位。"),
        ("TypeScript/泛型与类型体操/条件类型与 infer", "infer 提取类型实战", "知识点", "用 infer 实现 ReturnType、Parameters、Promise 解包与元组首尾元素提取，说明分布式条件类型的触发条件。"),
        ("前端框架/组件与状态管理/微前端与模块联邦", "微前端拆分与模块联邦", "知识点", "对比 iframe、Web Components、模块联邦与路由分发在隔离性、共享依赖、通信与独立部署上的取舍。"),
        ("性能优化/渲染性能与监控/长任务拆分与调度", "长任务拆分与 INP 优化", "面试题", "练习用 scheduler.yield、isInputPending、Web Worker 与分片渲染拆分长任务，并用 INP 与 Long Task 监控验证。"),
        ("网络与安全/HTTP 与浏览器缓存/HTTP2 与 HTTP3 请求优化", "HTTP2 多路复用与 HTTP3", "知识点", "讲清 HTTP/2 多路复用、头部压缩与队头阻塞，HTTP/3 基于 QUIC 的 0-RTT 与连接迁移，以及对资源合并策略的影响。"),
        ("网络与安全/前端安全/内容安全策略 CSP", "CSP 策略与落地实践", "知识点", "掌握 default-src、script-src、nonce/hash、report-only 灰度与报告收集，理解 CSP 不能替代输入转义。"),
        ("HTML/CSS 基础", "面试开场与自我介绍表达框架", "沟通技巧", "用 STAR 法则组织开场与经历介绍：先给结论与岗位匹配点，再按情境、任务、行动、结果展开，控制在一分钟内并留下可追问的技术细节。", "https://www.themuse.com/advice/star-interview-method"),
        ("JavaScript 核心", "技术问题回答的结构化表达方法", "沟通技巧", "回答技术题时先复述问题与结论，再分层解释原理、边界与实践，最后用项目证据收束；遇到不确定的点明确说明假设，避免堆砌名词。", "https://www.techinterviewhandbook.org/behavioral-interview/"),
        ("前端框架", "压力面试下的清晰表达与停顿控制", "沟通技巧", "面对追问先争取短暂思考时间，用“我先确认一下问题边界”组织思路；语速保持平稳，重要结论前停顿强调，遇到不会的问题如实说明已知与未知。", "https://www.indeed.com/career-advice/interviewing/interview-communication-skills"),
        ("工程化", "面试结尾的反问与沟通技巧", "沟通技巧", "准备两到三个与团队业务、技术成长或协作方式相关的问题，避免只问薪资；反问时结合面试中聊到的内容，体现对岗位的真实兴趣与思考。", "https://www.indeed.com/career-advice/interviewing/questions-to-ask-interviewer"),
    ],
    "resource_reason_template": COMMON_REASON_TEMPLATE,
}
