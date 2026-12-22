from app.seed_data.common import COMMON_REASON_TEMPLATE

JAVA_CATALOG = {
    "position": {
        "code": "java_backend",
        "name": "Java 后端开发工程师",
        "description": "负责使用 Java 与 Spring 生态构建高可用后端服务，覆盖并发、JVM、数据库、缓存与分布式系统设计，强调代码质量、性能意识与线上问题排查能力。",
        "tech_stack": [
            "Java 17/21",
            "Spring Boot",
            "Spring MVC",
            "MyBatis",
            "MySQL",
            "Redis",
            "RabbitMQ/RocketMQ",
            "JVM",
            "Docker",
            "微服务",
        ],
        "interview_template": {
            "default_question_count": 6,
            "default_duration_minutes": 25,
            "category_ratios": {"tech": 0.4, "project": 0.3, "scenario": 0.2, "behavior": 0.1},
            "interviewer_styles": ["温和", "严格", "专业"],
            "stages": [
                {"key": "intro", "name": "开场与自我介绍", "prompt": "请用 1 分钟介绍与 Java 后端相关的经历。"},
                {"key": "technical", "name": "技术知识", "prompt": "围绕技能树覆盖 Java、并发、JVM、Spring 与数据库核心知识。"},
                {"key": "project", "name": "项目深挖", "prompt": "追问项目背景、个人贡献、技术难点与可量化结果。"},
                {"key": "scenario", "name": "场景设计", "prompt": "给出线上或架构场景，考察分析路径与权衡意识。"},
                {"key": "behavior", "name": "行为面试", "prompt": "用 STAR 方法提问协作、复盘与学习能力。"},
                {"key": "closing", "name": "反问与收尾", "prompt": "说明后续评估与改进流程。"},
            ],
        },
        "is_active": True,
    },
    "skill_tree": [
        {
            "name": "Java 语言基础",
            "weight": 0.08,
            "children": [
                {
                    "name": "面向对象与封装",
                    "weight": 0.04,
                    "children": [
                        {"name": "接口、抽象类与多态设计", "weight": 0.02},
                    ],
                },
                {"name": "异常与泛型", "weight": 0.04},
            ],
        },
        {
            "name": "集合框架",
            "weight": 0.08,
            "children": [
                {
                    "name": "List/Set/Map 原理",
                    "weight": 0.04,
                    "children": [
                        {"name": "HashMap 源码与树化", "weight": 0.02},
                    ],
                },
                {"name": "集合源码与并发容器", "weight": 0.04},
            ],
        },
        {
            "name": "并发编程",
            "weight": 0.16,
            "children": [
                {
                    "name": "线程与锁",
                    "weight": 0.05,
                    "children": [
                        {"name": "synchronized 与锁升级", "weight": 0.025},
                        {"name": "AQS 与 CAS", "weight": 0.025},
                    ],
                },
                {
                    "name": "线程池与并发工具",
                    "weight": 0.05,
                    "children": [
                        {"name": "CompletableFuture 异步编排", "weight": 0.025},
                    ],
                },
            ],
        },
        {
            "name": "JVM",
            "weight": 0.12,
            "children": [
                {
                    "name": "内存区域与GC",
                    "weight": 0.07,
                    "children": [
                        {"name": "垃圾回收器与调优", "weight": 0.04},
                    ],
                },
                {
                    "name": "类加载与性能调优",
                    "weight": 0.05,
                    "children": [
                        {"name": "JVM 故障诊断与火焰图", "weight": 0.025},
                    ],
                },
            ],
        },
        {
            "name": "Spring 生态",
            "weight": 0.18,
            "children": [
                {
                    "name": "Spring IoC与AOP",
                    "weight": 0.09,
                    "children": [
                        {"name": "Bean 生命周期与循环依赖", "weight": 0.045},
                    ],
                },
                {"name": "Spring Boot与MVC", "weight": 0.09},
            ],
        },
        {
            "name": "数据库与缓存",
            "weight": 0.2,
            "children": [
                {
                    "name": "MySQL索引与事务",
                    "weight": 0.11,
                    "children": [
                        {"name": "SQL优化与执行计划", "weight": 0.06},
                    ],
                },
                {
                    "name": "Redis缓存设计",
                    "weight": 0.09,
                    "children": [
                        {"name": "缓存一致性与分布式锁", "weight": 0.045},
                    ],
                },
            ],
        },
        {
            "name": "分布式与微服务",
            "weight": 0.18,
            "children": [
                {"name": "消息队列", "weight": 0.09},
                {
                    "name": "微服务与网关",
                    "weight": 0.09,
                    "children": [
                        {"name": "分布式事务与一致性", "weight": 0.045},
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
                "5": "概念准确无误，能指出常见误解并结合岗位场景给出正确用法",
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
                "1": "回答与目标岗位无关，无法体现 Java 后端所需能力",
                "3": "回答方向基本匹配，但缺少岗位场景或项目证据支撑",
                "5": "紧扣 Java 后端技能树与工程实践，能用具体项目细节证明能力",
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
        ("Java 语言基础", "Java 语言基础高频考点清单", "知识点", "梳理重载与重写、接口与抽象类、值传递、异常体系与泛型擦除等高频考点，每个考点配一个可口述的 30 秒答案。"),
        ("Java 语言基础/面向对象与封装", "面向对象五大原则与封装实践", "知识点", "结合单一职责、开闭原则、依赖倒置说明如何拆分服务类与接口，并准备一个重构前后的代码例子。"),
        ("Java 语言基础/异常与泛型", "泛型通配符 PECS 与异常处理规范", "知识点", "掌握 ? extends / ? super 的读写边界，区分受检异常与运行时异常，说明统一异常处理与业务错误码设计。"),
        ("集合框架", "Java 集合框架面试速记", "知识点", "对比 ArrayList、LinkedList、HashSet、TreeSet、HashMap、ConcurrentHashMap 的底层结构、时间复杂度与线程安全策略。"),
        ("集合框架/List/Set/Map 原理", "HashMap JDK8 源码精讲", "知识点", "按 put、扩容、树化、get 四条主线复述 HashMap，重点讲清容量为 2 的幂、负载因子 0.75 与红黑树转换阈值。"),
        ("集合框架/集合源码与并发容器", "ArrayList 扩容与 fail-fast 机制练习", "面试题", "口述 ArrayList 扩容 1.5 倍的过程、modCount 与 ConcurrentModificationException 的关系，并对比 CopyOnWriteArrayList 的取舍。"),
        ("并发编程", "Java 并发编程知识地图", "知识点", "从可见性、原子性、有序性三条主线串联 volatile、synchronized、CAS、AQS、线程池与并发容器，形成可展开的知识地图。"),
        ("并发编程/线程与锁", "synchronized 与 ReentrantLock 对比卡", "知识点", "对比两者在实现层面、可中断、公平锁、条件队列与锁升级上的差异，并准备一个必须使用 ReentrantLock 的场景。"),
        ("并发编程/线程与锁/synchronized 与锁升级", "锁升级路径与对象头记忆卡", "知识点", "记住无锁、偏向锁、轻量级锁、重量级锁的升级路径与适用场景，说明锁消除、锁粗化等 JIT 优化。"),
        ("并发编程/线程与锁/AQS 与 CAS", "AQS 与 CAS 面试题演练", "面试题", "练习解释 state、CLH 队列、acquire/release 流程，以及 CAS 的 ABA 问题与 AtomicStampedReference 解决方案。"),
        ("并发编程/线程池与并发工具", "线程池参数与拒绝策略实战", "知识点", "掌握 ThreadPoolExecutor 七个参数、任务提交执行流程、四种拒绝策略与核心线程数估算方法。"),
        ("并发编程/线程池与并发工具/CompletableFuture 异步编排", "CompletableFuture 编排模板", "知识点", "准备 supplyAsync、thenCompose、thenCombine、exceptionally、allOf 的典型用法，说明默认线程池风险与自定义线程池方案。"),
        ("JVM", "JVM 面试主线：内存、GC、类加载", "知识点", "用一张图串联运行时数据区、对象创建与晋升、GC Roots、常见收集器与类加载过程，便于结构化回答。"),
        ("JVM/内存区域与GC", "运行时数据区与对象晋升路径", "知识点", "区分线程私有与共享区域，说明 Eden、Survivor、老年代比例，以及大对象直接进入老年代的场景。"),
        ("JVM/内存区域与GC/垃圾回收器与调优", "G1 收集器与 GC 调优指标", "知识点", "理解 Region、SATB、Mixed GC 与停顿时间目标，熟记 Young GC、Full GC 频率与堆内存使用率等排查指标。"),
        ("JVM/类加载与性能调优", "线上 CPU 高与 OOM 排查步骤", "知识点", "练习 top、jstack、jmap、Arthas dashboard/thread/heapdump 的排查顺序，准备一次真实问题定位案例。"),
        ("Spring 生态", "Spring 核心原理面试路线", "知识点", "从 IoC 容器、Bean 生命周期、循环依赖三级缓存、AOP 代理到事务传播与失效场景，形成完整回答链路。"),
        ("Spring 生态/Spring IoC与AOP", "Bean 生命周期与事务失效场景", "面试题", "口述 Bean 从实例化到销毁的关键扩展点，并总结自调用、异常被吞、非 public、传播行为不当等事务失效原因。"),
        ("Spring 生态/Spring Boot与MVC", "Spring Boot 自动配置与请求链路", "知识点", "掌握 @SpringBootApplication 组合注解、自动配置加载机制、MVC 请求处理流程与全局异常处理。"),
        ("数据库与缓存", "MySQL 与 Redis 联合考点", "知识点", "围绕索引、事务、锁、缓存一致性、缓存异常与持久化建立联合知识框架，准备跨存储一致性案例。"),
        ("数据库与缓存/MySQL索引与事务", "InnoDB 索引、MVCC 与锁", "知识点", "讲清 B+ 树、聚簇索引、回表、覆盖索引、MVCC ReadView 与间隙锁，结合隔离级别说明并发问题。"),
        ("数据库与缓存/MySQL索引与事务/SQL优化与执行计划", "EXPLAIN 与慢 SQL 优化练习", "面试题", "按 possible_keys、key、rows、Extra 解读执行计划，练习最左前缀、深分页、函数导致索引失效等优化。"),
        ("数据库与缓存/Redis缓存设计", "Redis 缓存异常与持久化方案", "知识点", "整理穿透、击穿、雪崩的成因与解决方案，掌握 RDB/AOF 取舍、过期删除与内存淘汰策略。"),
        ("分布式与微服务", "分布式系统稳定性面试包", "知识点", "围绕消息队列、幂等、限流熔断、服务降级与链路追踪准备场景化回答，突出权衡而非堆砌名词。"),
        ("分布式与微服务/消息队列", "消息队列可靠性、幂等与顺序", "知识点", "从生产者确认、Broker 持久化、消费者手动确认梳理消息丢失场景，并说明去重表与顺序消息的约束。"),
        ("Java 语言基础/面向对象与封装/接口、抽象类与多态设计", "接口与抽象类的取舍", "知识点", "对比接口与抽象类在多继承、状态持有、默认方法与演进兼容上的差异，准备一个用接口隔离变化点的重构例子。"),
        ("集合框架/List/Set/Map 原理/HashMap 源码与树化", "HashMap 树化与扩容源码走读", "面试题", "按 put、resize、treeifyBin 三条主线走读 JDK8 HashMap，讲清树化阈值 8、最小树化容量 64 与退化阈值 6。"),
        ("JVM/类加载与性能调优/JVM 故障诊断与火焰图", "火焰图与低延迟 GC 调优", "知识点", "练习用 async-profiler 生成 CPU/alloc 火焰图，区分分配速率过高、晋升过快与停顿目标冲突，说明 G1/ZGC 的选型边界。"),
        ("Spring 生态/Spring IoC与AOP/Bean 生命周期与循环依赖", "三级缓存解决循环依赖", "面试题", "口述 singletonObjects、earlySingletonObjects、singletonFactories 三级缓存的协作过程，以及构造器注入为何无法解决循环依赖。"),
        ("数据库与缓存/Redis缓存设计/缓存一致性与分布式锁", "缓存一致性与分布式锁实践", "知识点", "整理 Cache Aside、延迟双删、binlog 订阅删除的一致性取舍，以及 Redisson 看门狗续期、锁误删防护与 fencing token。"),
        ("分布式与微服务/微服务与网关/分布式事务与一致性", "分布式事务方案对比", "知识点", "对比 2PC/XA、TCC、Saga、本地消息表与事务消息在一致性强度、侵入性与补偿复杂度上的取舍，准备一个下单链路案例。"),
        ("分布式与微服务/微服务与网关", "微服务雪崩治理与网关职责", "知识点", "说明超时、重试、熔断、限流、隔离舱与降级的组合使用，以及网关鉴权、路由与灰度发布职责。"),
        ("Java 语言基础", "面试开场与自我介绍表达框架", "沟通技巧", "用 STAR 法则组织开场与经历介绍：先给结论与岗位匹配点，再按情境、任务、行动、结果展开，控制在一分钟内并留下可追问的技术细节。", "https://www.themuse.com/advice/star-interview-method"),
        ("Spring 生态/Spring Boot与MVC", "技术问题回答的结构化表达方法", "沟通技巧", "回答技术题时先复述问题与结论，再分层解释原理、边界与实践，最后用项目证据收束；遇到不确定的点明确说明假设，避免堆砌名词。", "https://www.techinterviewhandbook.org/behavioral-interview/"),
        ("数据库与缓存", "压力面试下的清晰表达与停顿控制", "沟通技巧", "面对追问先争取短暂思考时间，用“我先确认一下问题边界”组织思路；语速保持平稳，重要结论前停顿强调，遇到不会的问题如实说明已知与未知。", "https://www.indeed.com/career-advice/interviewing/interview-communication-skills"),
        ("分布式与微服务/微服务与网关", "面试结尾的反问与沟通技巧", "沟通技巧", "准备两到三个与团队业务、技术成长或协作方式相关的问题，避免只问薪资；反问时结合面试中聊到的内容，体现对岗位的真实兴趣与思考。", "https://www.indeed.com/career-advice/interviewing/questions-to-ask-interviewer"),
    ],
    "resource_reason_template": COMMON_REASON_TEMPLATE,
}
