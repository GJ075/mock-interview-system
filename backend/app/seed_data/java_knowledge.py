JAVA_KNOWLEDGE_DOCS = [
    {
        "title": "Java 集合框架核心原理",
        "source": "自编复习资料，参考 Oracle Java SE 官方文档与 OpenJDK 源码整理",
        "content": """Java 集合框架总览
Java 集合框架主要分为 Collection 与 Map 两大体系。Collection 下又分为 List、Set、Queue 等接口。List 强调有序与可重复，常见实现有 ArrayList、LinkedList、CopyOnWriteArrayList；Set 强调不重复，常见实现有 HashSet、LinkedHashSet、TreeSet；Queue 用于队列与双端队列，常见实现有 ArrayDeque、PriorityQueue、LinkedBlockingQueue。Map 不继承 Collection，用于键值映射，常见实现包括 HashMap、LinkedHashMap、TreeMap 与 ConcurrentHashMap。面试回答时应先说明各接口的语义和取舍，再落到具体实现的数据结构、时间复杂度和线程安全性，避免只背底层类名。

ArrayList 与 LinkedList 的取舍
ArrayList 基于动态数组，支持按下标 O(1) 随机访问，尾部追加在容量足够时是均摊 O(1)，中间插入删除需要移动元素，平均 O(n)。默认无参构造使用共享空数组，第一次 add 时初始化为容量 10，容量不足时按原容量的 1.5 倍扩容，即 oldCapacity + (oldCapacity >> 1)，并通过 Arrays.copyOf 复制。扩容会带来内存分配与复制成本，已知数据量时可在构造时指定初始容量。LinkedList 基于双向链表，头尾插入删除 O(1)，按下标访问需要遍历，平均 O(n)，同时实现了 Deque。实际业务中绝大多数场景优先使用 ArrayList，因为连续内存的缓存局部性更好，且随机访问频繁。

HashMap 的底层结构
JDK 8 的 HashMap 采用数组加链表加红黑树的结构。数组称为桶数组 table，长度始终是 2 的幂。put 时先通过扰动函数计算 hash：将 key 的 hashCode 与其无符号右移 16 位的结果异或，使高位信息参与低位运算，然后用 (n - 1) & hash 计算桶下标。若桶为空，直接放入新节点；若桶不为空，先比较 hash 与 key，相等则覆盖 value；否则在链表尾部插入，或在红黑树中按 key 顺序插入。当链表长度达到 8 且数组容量至少为 64 时，链表转为红黑树；当红黑树节点数降到 6 时退化为链表。树化阈值和退化阈值之间留出缓冲，避免在临界点频繁转换。

扩容与负载因子
HashMap 默认初始容量 16，负载因子 0.75，阈值 threshold = capacity * loadFactor。元素数量超过阈值时触发扩容，容量变为原来的 2 倍。JDK 8 扩容时不需要重新计算每个节点的 hash，而是利用容量为 2 的幂这一性质，把旧桶中的链表节点按 hash 与原容量按位与的结果拆成低位链和高位链，分别放入新数组的 j 和 j + oldCap 位置。这样既提高迁移效率，也保持节点相对顺序。负载因子 0.75 是空间与时间成本的折中：过低会浪费内存并增加扩容频率，过高会提高哈希冲突概率导致链表变长。HashMap 允许一个 null key 和多个 null value，非线程安全，并发 put 可能丢数据或读到不一致状态。

ArrayList 的 fail-fast 与并发容器
ArrayList 内部维护 modCount 记录结构性修改次数。迭代器创建时把 modCount 保存为 expectedModCount，每次调用 next 时检查两者是否相等，不相等就抛出 ConcurrentModificationException。这就是 fail-fast 机制，它是一种尽力而为的错误检测，不能依赖它来保证并发安全。遍历过程中删除元素应使用 Iterator.remove 或 removeIf，而不是在 for-each 中调用集合自身的 remove。CopyOnWriteArrayList 采用写时复制，读操作无锁且直接读取 volatile 数组，写操作加锁复制新数组再替换引用，适合读多写极少的白名单、监听器列表等场景，但不适合频繁写入和大数据量集合，因为每次写入都要复制整个数组。

ConcurrentHashMap 的线程安全设计
JDK 8 的 ConcurrentHashMap 放弃分段锁，改为 CAS 加 synchronized 锁单个桶的头节点。读操作不加锁，Node 的 val 与 next 指针使用 volatile 保证可见性。写操作在桶为空时通过 CAS 放入首个节点，桶不为空时只同步该桶头节点，锁粒度更小。扩容时多个线程可以协助迁移，已迁移的桶放置 ForwardingNode 标记，其他线程读到该标记会转发到新表。size 统计采用 baseCount 加 CounterCell 数组分段计数，避免单一热点。理解 ConcurrentHashMap 时还应说明它不允许 null key 和 null value，因为并发场景下无法区分键不存在与值为 null，复合操作仍需使用 computeIfAbsent、putIfAbsent 或 merge 保证原子性。""",
    },
    {
        "title": "Java 并发编程与锁机制",
        "source": "自编复习资料，参考《Java 并发编程实战》核心概念与 OpenJDK 并发包文档整理",
        "content": """并发三大特性
并发编程的核心问题是可见性、原子性与有序性。可见性指一个线程对共享变量的修改能被其他线程及时看到，volatile 通过内存屏障和禁止指令重排提供可见性与有序性，但不保证复合操作的原子性。原子性指一个或多个操作不可被中断，synchronized、Lock 与 CAS 都能提供不同层次的原子性。有序性指程序执行顺序与代码顺序一致，编译器、处理器和缓存可能进行重排，happens-before 规则用于判断两个操作之间是否存在可见性保证。回答并发问题时应先定位共享状态，再说明采用哪种机制保护以及代价，而不是先罗列关键字。

线程状态与创建方式
Java 线程状态包括 NEW、RUNNABLE、BLOCKED、WAITING、TIMED_WAITING 与 TERMINATED。调用 start 后进入可运行状态，等待 synchronized 监视器进入 BLOCKED，调用 Object.wait、Thread.join 或无超时 LockSupport.park 进入 WAITING，带超时的等待进入 TIMED_WAITING。创建线程可通过继承 Thread、实现 Runnable 或使用线程池，生产中应避免手动创建大量线程，使用线程池统一管理生命周期、队列和拒绝策略。线程的中断是一种协作信号，调用 interrupt 设置中断标记，阻塞方法会抛出 InterruptedException，业务代码应正确恢复中断状态或优雅退出，而不是用 stop 强制终止。

synchronized 原理与锁升级
synchronized 修饰同步代码块时编译为 monitorenter 与 monitorexit 指令，修饰实例方法或静态方法时通过方法访问标志 ACC_SYNCHRONIZED 隐式获取监视器锁。每个对象关联一个 Monitor，包含持有者、重入次数和等待队列。JDK 6 之后引入偏向锁、轻量级锁等优化：无竞争时偏向锁记录线程 ID；出现竞争时升级为轻量级锁，线程在栈帧中创建锁记录并通过 CAS 尝试替换对象头 Mark Word，失败则自旋；竞争激烈时膨胀为重量级锁，未获得锁的线程阻塞。锁升级通常不可逆。JIT 还会进行锁消除与锁粗化，减少不必要的同步开销。

ReentrantLock 与 AQS
ReentrantLock 基于 AbstractQueuedSynchronizer 实现，支持可重入、公平与非公平、可中断获取、超时获取和多个 Condition 条件队列，但必须手动 unlock，通常应在 try-finally 中释放。AQS 使用 volatile int state 表示同步状态，通过 CAS 修改 state，获取失败的线程被包装为 Node 加入 CLH 变体的双向等待队列，并在适当条件下挂起。AQS 提供独占与共享两种模式，子类只需实现 tryAcquire、tryRelease、tryAcquireShared、tryReleaseShared 等模板方法。公平锁在获取前检查队列中是否有前驱节点，而非公平锁允许新线程插队，吞吐通常更高但可能造成饥饿。

CAS 与原子类
CAS 即 Compare-And-Swap，包含内存地址、期望值和新值，由处理器原子指令保证执行过程中不会被其他线程打断。Java 中通过 Unsafe 的 compareAndSwap 系列方法与 AtomicInteger、AtomicReference 等原子类使用。CAS 的典型问题有三个：一是 ABA 问题，值从 A 改为 B 又改回 A，CAS 无法感知中间变化，可用带版本号的 AtomicStampedReference 或 AtomicMarkableReference 解决；二是高竞争下自旋消耗 CPU；三是只能保证单个变量的原子性，多个变量需要封装为不可变对象用 AtomicReference 或改用锁。高并发计数场景可使用 LongAdder，通过分段 Cells 降低热点竞争。

并发容器与工具类
除 ConcurrentHashMap 外，CopyOnWriteArrayList 适用于读多写少的场景，BlockingQueue 用于生产者消费者模型，ArrayBlockingQueue 有界、LinkedBlockingQueue 可选有界、SynchronousQueue 不存储元素、PriorityBlockingQueue 按优先级出队。CountDownLatch 让一个或多个线程等待其他线程完成，计数只能减到零且不可重置；CyclicBarrier 让一组线程互相等待到屏障点并可重复使用；Semaphore 控制同时访问资源的线程数；Exchanger 用于两个线程交换数据。使用这些工具时要说明业务语义和异常处理，例如等待超时、线程中断与任务异常对计数的影响。""",
    },
    {
        "title": "线程池与 CompletableFuture 异步编排实践",
        "source": "自编复习资料，参考 ThreadPoolExecutor、CompletableFuture 官方 Javadoc 与常见工程实践整理",
        "content": """线程池解决的工程问题
直接使用 new Thread 创建线程存在资源不可控、频繁创建销毁开销大、缺少统一监控与拒绝策略等问题。线程池通过复用线程、限制并发数、缓冲任务和统一管理生命周期解决这些问题。Java 中核心实现是 ThreadPoolExecutor，Executors 工厂方法虽然方便，但 newFixedThreadPool 与 newSingleThreadExecutor 使用无界 LinkedBlockingQueue，任务堆积可能导致 OOM；newCachedThreadPool 与 newScheduledThreadPool 最大线程数过大或队列无界，生产环境更推荐手动构造 ThreadPoolExecutor 并明确线程命名、队列容量与拒绝策略。

核心参数与执行流程
ThreadPoolExecutor 的七个参数分别是 corePoolSize、maximumPoolSize、keepAliveTime、unit、workQueue、threadFactory 与 handler。提交任务时，如果当前线程数小于核心线程数，会创建核心线程执行任务，即使有空闲线程也会创建直到达到核心线程数；核心线程已满时，任务进入工作队列；队列已满时，若线程数小于最大线程数则创建非核心线程；仍无法处理时执行拒绝策略。常见队列中 ArrayBlockingQueue 是有界队列，LinkedBlockingQueue 可指定容量，SynchronousQueue 不保存任务，PriorityBlockingQueue 按优先级执行。核心线程默认不会回收，可通过 allowCoreThreadTimeOut 允许空闲回收。

拒绝策略与参数估算
四种内置拒绝策略分别是 AbortPolicy 抛出 RejectedExecutionException，CallerRunsPolicy 由提交任务的线程执行，DiscardPolicy 静默丢弃新任务，DiscardOldestPolicy 丢弃队列最老任务后重试提交。核心业务不宜静默丢弃，可以自定义拒绝策略记录日志、落库或返回明确错误。线程数估算需要区分任务类型：CPU 密集型任务线程数接近 CPU 核数加一，减少上下文切换；IO 密集型任务可按照目标利用率乘以 CPU 核数再乘以一加等待时间与计算时间之比估算，但公式只是起点，必须通过压测、监控线程池活跃数、队列长度、任务耗时与拒绝次数调整。不同业务应使用隔离线程池，避免慢任务拖垮核心链路。

CompletableFuture 基础用法
CompletableFuture 实现了 Future 与 CompletionStage，支持函数式异步编排。supplyAsync 用于有返回值的异步任务，runAsync 用于无返回值任务，默认使用 ForkJoinPool.commonPool，生产中应传入自定义线程池。thenApply 对结果做同步转换，thenCompose 用于串联另一个异步任务，thenCombine 合并两个独立异步任务的结果，allOf 等待全部完成，anyOf 取最先完成者。异常处理可用 exceptionally、handle、whenComplete，超时可用 orTimeout 或 completeOnTimeout。需要注意 thenApply 与 thenApplyAsync 的区别：前者可能由完成上一阶段的线程执行，后者提交到线程池，合理选择可以减少线程切换或避免阻塞。

异步编排中的工程问题
并行化多个下游调用前，先确认这些调用之间没有数据依赖，并评估下游容量，避免并行放大流量。必须处理单个下游失败、超时和降级，不能让一个非核心依赖拖垮整个接口。使用 allOf 时如果某个任务异常，join 会抛出 CompletionException，应逐个查询结果并合并异常信息。线程池队列要有界，拒绝策略与监控要完善，记录任务耗时、排队时间、活跃线程数与队列长度。对于有上下文传递需求的场景，例如链路追踪、租户信息，可使用 TransmittableThreadLocal 或手动包装任务传播上下文，普通 ThreadLocal 不会自动传递到线程池线程。

线程池监控与关闭
线程池应暴露活跃线程数、核心与最大线程数、队列长度、已完成任务数、拒绝次数和任务平均耗时等指标。应用关闭时要先停止接收新任务，再按策略等待已提交任务完成，最后强制关闭，避免直接中断造成数据不一致。使用 CompletableFuture 时也要在应用关闭阶段等待或取消未完成任务。面试中若被问到如何做异步优化，应给出完整链路：串行基线测量、识别独立依赖、自定义线程池并行、异常与超时兜底、压测对比指标以及上线后的监控告警，而不仅是写出几个异步 API。""",
    },
    {
        "title": "JVM 内存结构、垃圾回收与调优",
        "source": "自编复习资料，参考《深入理解 Java 虚拟机》核心概念与 Oracle HotSpot 文档整理",
        "content": """运行时数据区
JVM 运行时数据区分为线程私有与线程共享两类。线程私有区域包括程序计数器、虚拟机栈和本地方法栈。程序计数器记录当前线程执行的字节码指令地址，是唯一不会发生内存溢出的区域。虚拟机栈以栈帧为单位保存局部变量表、操作数栈、动态链接和方法返回地址，栈深度超过限制会抛出 StackOverflowError，动态扩展失败可能抛出 OutOfMemoryError。本地方法栈服务于 native 方法。线程共享区域包括堆和方法区，堆存放对象实例与数组，是垃圾回收的主要区域；方法区在 JDK 8 后由元空间实现，使用本地内存存放类元信息、运行时常量池等。此外还有直接内存，NIO 的 DirectByteBuffer 使用，受限于物理内存且可能触发 OOM。

对象创建与内存分配
创建对象时先进行类加载检查，然后分配内存。分配方式有指针碰撞和空闲列表，取决于堆是否规整以及使用的垃圾收集器。为解决并发分配冲突，HotSpot 使用 CAS 加失败重试或为每个线程分配 TLAB 本地线程分配缓冲。对象内存初始化零值后设置对象头，再执行构造方法。对象分配优先在 Eden 区，经历 Minor GC 后存活对象进入 Survivor 区，年龄加一，达到阈值后晋升老年代。大对象可能直接进入老年代，避免在新生代反复复制。动态年龄判定会在 Survivor 中同年龄对象总大小超过一半时，让大于等于该年龄的对象直接进入老年代。

垃圾判定与回收算法
垃圾回收通过可达性分析判断对象是否存活，从 GC Roots 出发遍历引用链，不可达对象可被回收。GC Roots 包括虚拟机栈局部变量引用、方法区静态属性与常量引用、本地方法栈 JNI 引用、活跃线程与同步监视器引用等。常见引用类型包括强引用、软引用、弱引用和虚引用，弱引用不影响回收，常用于 ThreadLocalMap 的 key 和缓存。垃圾回收算法包括标记清除、复制、标记整理和分代收集。标记清除会产生内存碎片；复制算法适合存活率低的新生代；标记整理适合存活率高的老年代。分代收集根据对象生命周期特征，把堆划分为新生代和老年代分别采用合适算法。

常见垃圾收集器
Serial 收集器单线程、简单高效，适合客户端或小内存场景。ParNew 是 Serial 的多线程版本，常与 CMS 搭配。Parallel Scavenge 与 Parallel Old 注重吞吐量，适合后台计算型应用。CMS 面向低停顿，采用并发标记清除，但存在内存碎片和 Concurrent Mode Failure 问题。G1 将堆划分为大小相等的 Region，逻辑上分代，通过记录每个 Region 的回收价值与停顿时间目标，优先回收收益高的 Region，使用 SATB 与记忆集处理跨 Region 引用，适合大内存和可预测停顿需求。ZGC 与 Shenandoah 通过并发标记、重定位和读屏障进一步降低停顿，适合超大堆低延迟场景。选择收集器要结合堆大小、停顿目标、吞吐量与 JDK 版本支持。

GC 日志与调优思路
排查 GC 问题应先开启并分析 GC 日志，关注 Young GC 频率、耗时、对象晋升速率、老年代增长趋势、Full GC 次数与停顿时间。常用参数包括 -Xms 与 -Xmx 设为相同避免动态扩容、-Xmn 或 -XX:NewRatio 设置新生代、-XX:MetaspaceSize、-XX:MaxMetaspaceSize、-XX:+UseG1GC、-XX:MaxGCPauseMillis 与 -Xlog:gc*。调优目标不是消灭 GC，而是在吞吐量、延迟和内存占用之间取得平衡。若频繁 Full GC，先判断是内存泄漏还是分配速率过高：内存泄漏通过 heapdump 与 MAT 分析支配树，定位被 GC Roots 持有的大对象；分配速率过高则考虑降低对象创建、调整新生代大小、优化缓存与批处理大小。任何参数调整都应基于压测和监控，不能只凭经验盲目设置大堆。

内存溢出类型与排查
常见内存问题包括 Java heap space 堆溢出、Metaspace 元空间溢出、Direct buffer memory 直接内存溢出、unable to create new native thread 线程创建失败以及 GC overhead limit exceeded。堆溢出通常由对象无法回收或一次性加载大量数据导致，应采集 heapdump 分析对象数量和引用链。元空间溢出常见于动态生成类过多或类加载器泄漏。直接内存溢出需检查 NIO 缓冲区是否及时释放。线程数过多可能由无界创建线程或线程池配置不当导致。排查时先用监控与日志确认问题类型，再选择 jmap、jstack、jstat、Arthas、MAT 或 async-profiler 等工具，保留现场并避免在生产环境执行高风险命令。""",
    },
    {
        "title": "类加载机制与线上性能排查",
        "source": "自编复习资料，参考 JVM 规范、HotSpot 诊断工具文档整理",
        "content": """类加载的生命周期
类从被加载到虚拟机内存开始，到卸载出内存为止，生命周期包括加载、验证、准备、解析、初始化、使用和卸载七个阶段。加载阶段通过类加载器获取类的二进制字节流，转换为方法区中的运行时数据结构，并在堆中生成 Class 对象。验证阶段检查文件格式、元数据、字节码和符号引用，确保不会危害虚拟机安全。准备阶段为类变量分配内存并设置零值，注意此时不执行赋值语句，final 常量在编译期已确定的值除外。解析阶段把常量池中的符号引用替换为直接引用。初始化阶段执行类构造器 clinit，按源码顺序执行静态变量赋值和静态代码块，父类先于子类初始化。虚拟机规范严格规定了主动引用的触发时机，例如 new 对象、访问静态字段、反射调用、初始化子类等。

类加载器与双亲委派
Java 类加载器通常包括 Bootstrap 启动类加载器、Platform 平台类加载器、Application 应用类加载器以及自定义类加载器。Bootstrap 由 C++ 实现，加载核心类库；Platform 加载部分扩展模块；Application 加载 classpath 下的类。双亲委派模型指类加载器收到加载请求时，先委派父加载器尝试加载，只有父加载器无法完成时才由自己加载。其好处是避免核心类被重复加载或篡改，保证类型安全。判断两个类是否相同，需要类全限定名和类加载器都相同。打破双亲委派的典型场景包括 JDBC 的 SPI 机制通过线程上下文类加载器加载驱动、Tomcat 为每个 Web 应用提供独立类加载器实现隔离、OSGi 实现模块化热部署。理解这些场景比单纯背诵委派流程更能体现深度。

类初始化与常见陷阱
类初始化时机包括访问静态非常量字段、调用静态方法、new 实例、反射、初始化子类以及作为程序入口主类。通过子类访问父类静态字段只初始化父类；通过数组定义引用不会初始化类；访问编译期常量不会触发初始化。静态代码块只执行一次，且按文本顺序执行，静态变量声明在静态块之后时可能读到默认值，这是常见面试陷阱。类加载器泄漏常发生在应用服务器、热部署或动态代理生成类场景：自定义类加载器加载的类若被线程上下文类加载器、ThreadLocal、静态缓存或 JDBC 驱动持有，旧类加载器无法回收，导致元空间持续增长。排查元空间溢出需要分析类加载器数量、动态代理类数量与引用链。

CPU 使用率高的排查步骤
线上出现 CPU 使用率高时，先通过监控确认是单机还是集群、哪个进程、从什么时间开始。进入容器或主机后使用 top 找到高 CPU 的 Java 进程，再用 top -Hp 查看线程级 CPU 占用，将占用最高的线程 ID 转为十六进制，结合 jstack 输出的 nid 定位堆栈。如果堆栈显示业务代码热点，结合 async-profiler 或 Arthas profiler 生成火焰图，区分死循环、频繁 GC、锁竞争、正则回溯、序列化或加密计算等原因。若堆栈停留在 GC 线程，需要查看 GC 日志与内存曲线，判断是否频繁 Full GC。Arthas 的 dashboard、thread -n、profiler、trace、watch 等命令可以在不重启应用的情况下辅助诊断。排查过程中要保留现场并注意对生产性能的影响。

内存问题与线程问题排查
内存持续增长时，先用 jstat -gcutil 观察 Eden、Old、Metaspace 使用率和 GC 次数，判断是堆内还是元空间增长。使用 jmap -dump 或 Arthas heapdump 导出堆快照，在 MAT 中查看 Leak Suspects、Dominator Tree 与对象引用链，重点排查静态集合、缓存无上限、ThreadLocal 未 remove、监听器未注销、连接或流未关闭等问题。线程数异常增长时使用 jstack 或 Arthas thread 查看线程状态与堆栈，常见原因是每次请求新建线程、线程池无界、阻塞队列堆积或下游超时未设置。排查完成后应形成可复现的结论，并通过监控指标、压测和代码改进验证，不能只停留在工具输出。

性能排查的方法论
线上问题排查应遵循先止损再定位、先观测再假设、先复现再修复的原则。首先确认影响范围与业务指标，必要时通过限流、降级、回滚或扩容止损；然后收集日志、指标、链路追踪和现场转储；接着按资源维度排查 CPU、内存、磁盘、网络、连接池、线程池和下游依赖；最后针对根因修复，并补充监控告警与回归测试。面试回答性能问题时，要能把工具使用、指标变化、根因判断和验证结果串成完整故事，同时说明方案局限与未解决的问题，体现工程判断力。""",
    },
    {
        "title": "Spring IoC、AOP 与事务机制",
        "source": "自编复习资料，参考 Spring Framework 官方文档与常见源码解析整理",
        "content": """IoC 容器与 Bean 定义
Spring IoC 容器负责创建、配置和管理 Bean 的生命周期与依赖关系，降低组件间耦合。BeanDefinition 描述 Bean 的类名、作用域、是否懒加载、构造参数、属性值和初始化销毁方法等元信息。容器启动时读取配置类、注解或 XML，注册 BeanDefinition，然后通过 BeanFactoryPostProcessor 修改定义，再实例化非懒加载单例 Bean。依赖注入方式包括构造器注入、setter 注入和字段注入，构造器注入便于保证依赖不可变且非空，也便于测试，是官方推荐方式。Bean 作用域有 singleton、prototype、request、session 等，单例 Bean 应保持无状态或线程安全，避免把请求级数据放在成员变量中造成并发问题。

Bean 生命周期
单例 Bean 的生命周期大致包括：实例化、属性填充、Aware 接口回调、BeanPostProcessor 前置处理、初始化方法调用、BeanPostProcessor 后置处理、Bean 可用、容器关闭时销毁。初始化阶段会依次执行 @PostConstruct、InitializingBean 的 afterPropertiesSet 和自定义 init-method，销毁阶段执行 @PreDestroy、DisposableBean 的 destroy 和自定义 destroy-method。BeanPostProcessor 可以修改或替换 Bean 实例，AOP 代理通常在后置处理阶段生成。理解生命周期有助于解释循环依赖、事务代理、缓存注解和异步注解的生效时机，也便于定位初始化顺序相关的问题。

循环依赖与三级缓存
Spring 通过三级缓存解决单例 Bean 的 setter 或字段注入循环依赖：singletonObjects 存放完整成品 Bean，earlySingletonObjects 存放提前暴露的早期引用，singletonFactories 存放 ObjectFactory。创建 A 时实例化后把工厂放入三级缓存，填充属性发现依赖 B，转去创建 B；B 填充属性需要 A 时，从三级缓存获取 A 的工厂生成早期引用并放入二级缓存，B 完成创建后 A 继续完成初始化。三级缓存的核心目的是在存在 AOP 代理时保证注入的是同一个代理对象。构造器注入无法解决循环依赖，因为对象尚未实例化就需要参数；prototype 作用域也无法通过三级缓存解决。Spring Boot 2.6 之后默认禁止循环依赖，应通过重构消除循环，而不是依赖配置开启。

AOP 与代理机制
AOP 将横切关注点如事务、日志、权限、缓存从业务逻辑中分离。Spring AOP 基于动态代理实现，目标类实现接口时默认使用 JDK 动态代理，否则使用 CGLIB；也可通过配置统一使用 CGLIB。代理对象在方法调用前后执行通知逻辑，通知类型包括 Before、AfterReturning、AfterThrowing、After 和 Around。切点表达式匹配方法，多个切面通过 @Order 控制顺序。AOP 的局限是只能代理方法调用，无法拦截同类内部自调用、私有方法或 final 方法；JDK 代理只能代理接口方法。理解代理边界是解释事务、缓存和异步注解失效的关键。

声明式事务与传播行为
Spring 声明式事务基于 AOP，通过 TransactionInterceptor 和 PlatformTransactionManager 管理连接、提交与回滚。事务管理器从 DataSource 获取连接并绑定到 ThreadLocal，同一线程内传播行为决定是否复用事务。常见传播行为：REQUIRED 有事务则加入否则新建；REQUIRES_NEW 总是新建并挂起当前事务；NESTED 通过保存点实现嵌套；SUPPORTS 有则加入无则以非事务运行；NOT_SUPPORTED 挂起事务；MANDATORY 必须存在事务；NEVER 不允许事务。默认只对 RuntimeException 和 Error 回滚，受检异常需要配置 rollbackFor。事务超时、只读标记与隔离级别也需要结合业务说明。

事务失效场景与解决方案
常见事务失效包括：同类内部方法自调用绕过代理；方法不是 public；异常被 catch 吞掉未抛出；抛出受检异常但未配置 rollbackFor；传播行为设置为 NOT_SUPPORTED、NEVER 等不支持事务；多数据源未配置对应事务管理器；异步线程或新线程不在同一事务；数据库引擎不支持事务。解决方案包括拆分到独立 Bean、通过 AopContext 或 TransactionTemplate 调用、显式配置回滚规则、缩短事务范围避免远程调用和长耗时操作、用编程式事务处理复杂边界。使用时还应注意大事务导致的锁等待、连接占用和 undo 膨胀，查询操作可标记 readOnly 以利用优化。""",
    },
    {
        "title": "Spring Boot、Spring MVC 与接口设计",
        "source": "自编复习资料，参考 Spring Boot 官方文档与 REST API 设计实践整理",
        "content": """Spring Boot 自动配置
Spring Boot 的核心价值是约定优于配置和快速启动。@SpringBootApplication 组合了 @SpringBootConfiguration、@EnableAutoConfiguration 与 @ComponentScan。自动配置通过 @EnableAutoConfiguration 导入 AutoConfigurationImportSelector，读取 META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports 中列出的自动配置类，再结合 @ConditionalOnClass、@ConditionalOnMissingBean、@ConditionalOnProperty 等条件注解决定是否生效。用户自定义 Bean 通常优先于自动配置，因为自动配置类大量使用 @ConditionalOnMissingBean。理解 starter 依赖、配置属性绑定和条件装配，可以解释为什么引入依赖后只需少量配置即可工作，也有助于排查自动配置未生效的问题。

Spring MVC 请求处理流程
一次 HTTP 请求到达 DispatcherServlet 后，先由 HandlerMapping 找到匹配的 Handler 和拦截器链，再通过 HandlerAdapter 调用具体控制器方法。参数解析由 HandlerMethodArgumentResolver 完成，例如 @RequestBody 使用消息转换器反序列化 JSON，@PathVariable、@RequestParam 解析路径与查询参数，@Valid 触发参数校验。控制器返回对象后由 HandlerMethodReturnValueHandler 处理，@RestController 会把返回值通过 HttpMessageConverter 写为 JSON。过程中抛出的异常交给 HandlerExceptionResolver，@RestControllerAdvice 可以统一转换为业务错误码与消息。拦截器适合鉴权、日志、耗时统计，过滤器位于 Servlet 容器层，能处理编码、跨域和请求包装等更底层问题。

接口设计与参数校验
后端接口应遵循资源导向的 REST 风格，使用合适的 HTTP 方法与状态码，路径表达资源，查询参数表达过滤分页排序。请求和响应使用明确的 DTO，不直接暴露数据库实体，避免敏感字段泄漏和耦合。参数校验使用 Bean Validation 注解如 @NotBlank、@Size、@Min、@Pattern，并结合 @Valid 或 @Validated 触发，嵌套对象和分组校验要明确。校验失败应返回统一错误结构，例如 code、message 和必要的字段信息，方便前端处理。分页接口要限制最大页大小，复杂查询避免深层分页，写接口考虑幂等键和重复提交。接口版本、废弃策略与文档同步也应纳入设计。

全局异常与统一响应
统一异常处理可以避免控制器中重复 try-catch。通过 @RestControllerAdvice 与 @ExceptionHandler 捕获业务异常、参数校验异常、认证异常、权限异常和未预期异常，分别映射为合适的 HTTP 状态码与业务码。业务异常应区分用户可理解的错误与系统内部错误，后者记录日志和追踪 ID，对外返回通用提示，避免泄露堆栈和敏感信息。响应结构需要稳定，错误格式统一为 code 与 message，必要时增加 traceId。对于下游调用失败、超时和限流，应转换为明确的业务错误并触发降级，而不是直接返回 500。日志记录要包含请求路径、用户标识、耗时、业务码与异常摘要，方便审计和排查。

数据访问与事务边界
Spring Boot 中常用 JPA、MyBatis 或 JdbcTemplate 访问数据库。MyBatis 灵活控制 SQL，适合复杂查询和性能优化；JPA 开发效率高，但需要关注 N+1 查询、懒加载和 SQL 可预测性。无论使用哪种框架，都应将事务边界放在 Service 层，避免 Controller 直接操作多个 Repository 导致事务范围不清。写操作尽量短小，避免在事务中调用远程接口或发送消息；需要保证数据库与消息一致性时采用本地消息表或事务消息。批量写入要分批提交并监控耗时，防止长事务和大事务锁表。分页查询应使用稳定排序，避免数据重复或遗漏。

配置、日志与可观测性
Spring Boot 外部化配置支持 application.yml、环境变量、命令行参数和配置中心，敏感信息应通过环境变量或密钥管理注入，不提交到仓库。Profile 用于区分开发、测试和生产环境。日志使用 SLF4J 门面，合理设置级别、输出格式和滚动策略，生产环境避免输出敏感数据。健康检查、指标和链路追踪是线上可观测性的基础，可集成 Actuator、Micrometer 与 OpenTelemetry，暴露健康状态、JVM、HTTP 请求、数据库连接池和自定义业务指标。排查问题时结合日志、指标和追踪，而不是仅依赖单机日志。面试中应强调配置可复现、错误可观测和故障可隔离。""",
    },
    {
        "title": "MySQL 索引、事务与 MVCC",
        "source": "自编复习资料，参考 MySQL 8.0 Reference Manual 与 InnoDB 存储引擎公开资料整理",
        "content": """InnoDB 索引结构
InnoDB 默认使用 B+ 树索引。B+ 树非叶子节点只保存键值和子节点指针，不保存数据行，因此单页可以容纳更多键，树高通常为 3 到 4 层，磁盘 IO 次数少且稳定。叶子节点按键有序并通过双向链表连接，适合范围查询、排序和分页。相比 B 树，B+ 树所有数据都在叶子节点，查询路径长度一致，范围扫描只需遍历叶子链表。相比哈希索引，B+ 树支持范围查询和最左前缀匹配。页是 InnoDB 磁盘管理的基本单位，默认 16KB，索引页、数据页和 undo 页都按页组织，理解页结构有助于理解回表和覆盖索引。

聚簇索引与二级索引
InnoDB 表是索引组织表，主键索引即聚簇索引，叶子节点直接存储整行数据。如果没有显式主键，InnoDB 会选择第一个非空唯一索引，否则生成隐藏的 6 字节 row_id。二级索引叶子节点存储索引列和主键值，通过二级索引查询非索引列时需要先拿到主键再回聚簇索引查找，称为回表。如果查询需要的列都包含在二级索引中，则无需回表，称为覆盖索引，EXPLAIN 的 Extra 会出现 Using index。联合索引遵循最左前缀原则，索引列顺序应结合等值条件、范围条件和排序需求设计。索引不是越多越好，每个索引都会增加写入维护成本与存储占用，低选择性列单独建索引收益有限。

事务特性与隔离级别
事务具有原子性、一致性、隔离性和持久性。InnoDB 通过 undo log 实现原子性与 MVCC，通过 redo log 与 WAL 机制实现持久性，通过锁与 MVCC 实现隔离性。SQL 标准定义四种隔离级别：读未提交可能脏读；读已提交避免脏读但可能不可重复读；可重复读保证同一事务内多次读取结果一致，InnoDB 通过 MVCC 与间隙锁在很大程度上避免幻读；串行化最严格但并发度最低。MySQL 默认隔离级别是可重复读。不同隔离级别下 ReadView 的生成时机不同：读已提交在每次快照读时生成新 ReadView，可重复读在事务首次快照读时生成并复用。

MVCC 实现原理
InnoDB 每行记录有隐藏字段 DB_TRX_ID 表示最近修改事务 ID，DB_ROLL_PTR 指向 undo log 中的历史版本，以及可能的 DB_ROW_ID。undo log 把每次修改前的数据串成版本链。ReadView 包含当前活跃事务 ID 列表 m_ids、最小活跃事务 ID、下一个将分配的事务 ID 和创建者事务 ID。可见性判断规则大致为：如果行的 trx_id 小于最小活跃事务 ID 或等于当前事务 ID，则可见；如果大于等于下一个事务 ID，说明是之后开启的事务修改，不可见；若处于活跃列表之间，则不可见，需要沿 undo 版本链寻找更早版本。通过这种机制，读操作不加锁也能读到一致性快照，写操作与读操作互不阻塞。

锁机制与死锁
InnoDB 行锁包括记录锁、间隙锁和临键锁，临键锁是记录锁与间隙锁的组合，用于阻止范围内插入从而避免幻读。插入意向锁用于标记即将插入的间隙，多个插入意向锁之间兼容但与间隙锁冲突。共享锁 S 与排他锁 X 通过 SELECT ... LOCK IN SHARE MODE、FOR UPDATE 或写操作加锁。意向锁是表级锁，用于快速判断表中是否存在行锁冲突。死锁通常由不同事务以不同顺序获取锁引起，InnoDB 有死锁检测机制并回滚代价较小的事务，也可通过 innodb_lock_wait_timeout 控制等待超时。降低死锁的方法包括统一加锁顺序、缩短事务、减少一次锁定行数、使用合适索引避免锁升级为大量记录锁，以及业务层对死锁错误进行有限重试。

索引优化实践
设计索引前先明确高频查询、写入比例与数据分布。联合索引列顺序通常把等值过滤、高选择性列放前面，范围条件列放后面；排序和分组可利用索引顺序避免 filesort。避免在索引列上使用函数、表达式或隐式类型转换，避免前导模糊查询，注意字符集与排序规则一致。长字符串可使用前缀索引并评估区分度。UPDATE 和 DELETE 要带索引条件，避免锁住大量记录。通过 EXPLAIN 观察 type、key、key_len、rows、filtered 与 Extra，结合慢查询日志和执行计划分析，不要只凭感觉加索引。""",
    },
    {
        "title": "MySQL 慢查询、SQL 优化与分库分表",
        "source": "自编复习资料，参考 MySQL 8.0 优化器文档与线上 SQL 优化实践整理",
        "content": """慢查询定位
线上 SQL 变慢时，首先通过慢查询日志、APM 链路追踪和数据库监控定位具体语句、执行频率、平均耗时与扫描行数。开启 slow_query_log 并设置合理的 long_query_time，配合 pt-query-digest 汇总分析。需要区分偶发慢查询与高频慢查询：偶发可能由锁等待、刷脏页或备份任务引起，高频则通常是索引设计或 SQL 写法问题。查看当前连接与执行中的语句可使用 SHOW PROCESSLIST 或 information_schema，定位阻塞源。分析前要确认数据量、表结构、索引定义和统计信息，避免在错误前提上优化。

EXPLAIN 执行计划
EXPLAIN 的关键列包括 id、select_type、table、type、possible_keys、key、key_len、ref、rows、filtered 与 Extra。type 从好到差大致为 system、const、eq_ref、ref、range、index、ALL，至少应避免核心查询出现全表扫描。key 表示实际使用的索引，key_len 可帮助判断联合索引用到了哪些列。rows 是优化器估算扫描行数，filtered 表示过滤后剩余比例。Extra 中 Using index 表示覆盖索引，Using where 表示服务端过滤，Using filesort 表示需要额外排序，Using temporary 表示使用临时表，Using index condition 表示索引条件下推。EXPLAIN ANALYZE 可以看到实际执行耗时与行数，适合深入分析执行偏差。

索引失效与改写
常见索引失效场景包括：对索引列使用函数或表达式；发生隐式类型转换，例如字符串列传数字；前导模糊查询 LIKE '%abc'；违反最左前缀原则；OR 条件中有列未建索引；使用 NOT IN、!= 等导致优化器判断全表扫描更便宜；统计信息过期导致优化器选择错误索引；数据分布极不均匀。优化时要让 WHERE、ORDER BY、GROUP BY 尽量命中索引顺序，必要时使用覆盖索引、延迟关联或 FORCE INDEX 验证，但不要长期依赖强制索引。对于计数、存在性判断、分页和多表连接，应结合数据量选择合适写法，减少回表和临时表。

深分页与批量操作
LIMIT offset, size 在 offset 很大时需要扫描并丢弃前面大量记录，越往后越慢。常见优化方案是使用游标分页，例如 WHERE id > last_id ORDER BY id LIMIT size，要求有稳定唯一排序键；或者使用延迟关联，先在覆盖索引中查出目标主键，再回表关联获取完整数据；业务上也可限制最大可翻页数或改用导出与搜索。批量插入应控制单批大小、关闭不必要的自动提交或使用批量语句，但要避免一次事务过大导致锁等待与 undo 膨胀。批量更新删除要分批并带索引条件，避免长事务。统计类查询可考虑预聚合、缓存或离线计算，而不是每次实时扫描大表。

分库分表基础
当单表数据量持续增长导致索引膨胀、写入瓶颈或维护困难时，可考虑分库分表。垂直拆分按业务或字段拆分，水平拆分按分片键把数据分散到多个库表。分片键选择要兼顾数据均匀、高频查询能命中单分片以及避免跨分片事务；订单类业务常用用户 ID 或订单 ID 结合时间维度。分片后需要解决分布式 ID、跨分片查询、分页排序、全局唯一约束、分布式事务和数据迁移等问题，可通过基因法、异构索引表、ES 搜索、最终一致方案与双写迁移逐步落地。分库分表显著增加复杂度，应优先通过索引优化、归档冷数据、读写分离和缓存缓解，不到万不得已不轻易拆分。

数据库高可用与监控
生产数据库需要关注主从复制延迟、连接数、缓冲池命中率、慢查询数、锁等待、事务提交延迟、磁盘空间和备份恢复演练。读写分离可分担读流量，但要处理主从延迟导致的读写不一致，关键读可强制走主库或等待位点。连接池要设置最大连接数、空闲超时与获取超时，避免应用连接数打满数据库。备份策略应包含全量备份、binlog 增量备份与定期恢复演练。任何结构变更都要评估锁表风险，大表变更可采用在线 DDL 工具或分批迁移。回答数据库优化问题时，应形成从定位、分析、改写、验证到监控防回归的闭环。""",
    },
    {
        "title": "Redis 缓存设计与高可用实践",
        "source": "自编复习资料，参考 Redis 官方文档与缓存架构公开实践整理",
        "content": """Redis 数据结构与适用场景
Redis 是内存键值数据库，支持 String、Hash、List、Set、Sorted Set、Bitmap、HyperLogLog、Stream 等数据结构。String 适合缓存对象、计数和分布式锁；Hash 适合存储对象的多个字段并支持部分更新；List 可实现简单队列和最新列表；Set 适合去重与交并差；Sorted Set 适合排行榜和延迟队列；Bitmap 适合签到与布尔状态统计；HyperLogLog 适合基数估算；Stream 适合消息流。选择数据结构时要根据访问模式和内存开销，而不是把所有数据序列化成 String。大 key 会造成网络阻塞、删除卡顿和集群倾斜，应拆分或压缩；热 key 会造成单节点压力，应使用本地缓存或多副本。

缓存穿透、击穿与雪崩
缓存穿透是请求查询数据库中不存在的数据，缓存无法命中导致每次请求直达数据库。解决方案包括参数校验、布隆过滤器拦截不存在的 key、缓存空值并设置较短过期时间，同时做好接口限流。缓存击穿是某个热点 key 过期瞬间大量并发请求同时回源，压垮数据库。可使用互斥锁或分布式锁保证只有一个请求重建缓存，也可采用逻辑过期加异步刷新，保证读请求快速返回旧值。缓存雪崩是大量 key 在同一时间过期或 Redis 实例宕机，导致数据库瞬时压力激增。解决方案包括设置随机过期时间打散失效点、多级缓存、Redis 高可用集群、限流熔断与缓存预热。三种问题容易混淆，回答时要先明确定义和触发条件，再给出组合方案。

缓存与数据库一致性
常用模式是 Cache Aside：读时先读缓存，未命中读数据库并回填缓存；写时先更新数据库，再删除缓存。先删缓存再更新数据库在并发读场景下可能把旧值回填，先更新缓存再更新数据库则可能因并发写导致缓存脏数据，因此通常选择更新数据库后删除缓存。删除失败可通过重试、消息队列补偿或订阅 MySQL binlog 删除缓存来兜底。延迟双删是在更新数据库后延迟一段时间再次删除缓存，降低主从延迟和并发读导致的不一致概率。强一致要求高的场景可加互斥锁、版本号或直接读数据库。缓存本质是最终一致，业务需要明确可接受的短暂不一致窗口与不一致时的兜底策略。

过期删除与内存淘汰
Redis 过期键删除采用惰性删除加定期删除：访问 key 时检查是否过期，过期则删除；定期任务从设置了过期时间的 key 中随机采样并删除过期键。若采样比例超过阈值会继续循环，避免长时间阻塞。内存达到 maxmemory 后触发淘汰策略，包括 noeviction、allkeys-lru、volatile-lru、allkeys-lfu、volatile-lfu、allkeys-random、volatile-random、volatile-ttl。缓存场景常用 allkeys-lru 或 allkeys-lfu，lfU 更适合访问频率差异明显的场景。淘汰策略只作用于达到内存上限时，不应把 Redis 当持久化数据库使用，重要数据仍需数据库保存。监控应关注 used_memory、evicted_keys、expired_keys 与命中率。

持久化与高可用
Redis 持久化有 RDB 与 AOF 两种方式。RDB 在指定时间间隔生成内存快照，文件紧凑、恢复快，但宕机可能丢失最近一次快照后的数据；bgsave 通过 fork 子进程执行，需要关注内存与 fork 阻塞。AOF 记录写命令，可配置 appendfsync always、everysec、no，everysec 是性能和可靠性的折中，文件较大时会触发 AOF 重写。Redis 4.0 之后支持 RDB 与 AOF 混合持久化。高可用可采用主从复制加 Sentinel 哨兵实现自动故障转移，Redis Cluster 通过哈希槽实现数据分片与去中心化集群。主从复制存在异步延迟，主节点故障时可能丢失少量数据，关键业务需结合业务容忍度评估。

分布式锁与性能实践
Redis 分布式锁通过 SET key value NX PX milliseconds 实现互斥并设置过期时间，value 使用唯一标识，释放时用 Lua 脚本比较 value 后删除，避免误删其他客户端锁。锁续期可使用看门狗机制，但必须处理业务超时与锁过期不一致。对于强一致场景，Redis 主从异步复制可能在故障切换时出现锁丢失，需要评估 RedLock 或改用数据库、ZooKeeper 等方案。性能优化方面，使用 pipeline 减少往返次数，避免大 key 与热 key，合理使用批量命令，连接池复用连接，监控慢查询与内存碎片。Redis 是提升性能的重要组件，但必须配合缓存治理、降级和容量评估。""",
    },
    {
        "title": "消息队列与微服务稳定性设计",
        "source": "自编复习资料，参考 Kafka、RabbitMQ、RocketMQ 官方文档与微服务治理公开资料整理",
        "content": """消息队列的核心价值
消息队列主要解决异步解耦、削峰填谷和事件驱动三类问题。同步调用链中，非核心步骤如发短信、写日志、更新推荐数据会拉长响应时间并增加失败面，引入消息队列后主流程只需保证消息成功发送，下游异步消费。秒杀或大促场景中，消息队列可把瞬时高峰流量缓冲为平滑消费，保护数据库和下游服务。事件驱动架构中，多个消费者订阅同一事件实现业务解耦。引入消息队列也会带来系统复杂度：消息可靠性、幂等、顺序、延迟、堆积与运维成本都必须考虑，不能为了使用中间件而使用。

消息丢失与可靠性
消息可能在三个阶段丢失：生产者发送失败、Broker 存储丢失、消费者处理失败未确认。生产端可使用同步发送并检查结果、异步发送回调、本地消息表或事务消息保证业务与消息一致，发送失败要重试并告警。Broker 端开启持久化与多副本，合理配置刷盘策略和确认级别。消费端采用手动确认，业务处理成功后再 ack，处理失败则 nack 进入重试队列，超过最大重试次数进入死信队列并告警。需要注意自动确认模式下消费者收到消息即确认，进程崩溃会丢消息；手动确认模式下如果业务已成功但 ack 前崩溃，消息会重复投递，因此消费端必须具备幂等能力。

幂等、重复消费与顺序
网络超时、重试和故障恢复都会导致消息重复，因此消费逻辑必须幂等。常见幂等方案包括业务唯一键加去重表、数据库唯一约束、状态机条件更新、Redis 去重记录加过期时间。去重表与业务操作应尽量在同一本地事务中提交。顺序消息要求同一业务实体的事件按顺序处理，通常通过按业务键分区，保证同一键路由到同一队列或分区，再由单消费者或按 key 串行处理。全局严格顺序会牺牲吞吐量，大多数业务只需要分区有序。需要说明重试、并发消费与扩容对顺序的影响，避免口头保证无法落地。

消息堆积与延迟
消息堆积常见原因包括消费者宕机、消费逻辑变慢、下游依赖超时、流量突增或分区数不足。处理时应先查看堆积量、消费速率、生产速率与单条耗时，判断是消费者能力不足还是上游异常。临时扩容消费者前要确认分区数是否足够，以及消费是否依赖顺序。优化消费逻辑可批量处理、并行化独立步骤、设置合理超时和重试策略。不能处理的消息应快速进入死信队列而不是无限重试阻塞正常消息。延迟消息可通过延迟队列、定时任务或消息中间件原生延迟级别实现，例如订单超时关闭，需注意延迟精度、重复消费和补偿机制。

微服务稳定性治理
微服务架构将单体拆分为多个独立部署的服务，带来技术异构、独立扩容和故障隔离等收益，也引入服务发现、配置管理、调用链路治理、分布式事务和数据一致性等挑战。稳定性治理的核心是限制故障扩散：设置合理超时，避免线程和连接被慢调用耗尽；对幂等操作进行有限重试并加入退避与抖动；使用熔断器在错误率超阈值时快速失败，经过冷却后半开探测；使用限流保护系统容量；通过线程池或信号量隔离不同依赖；非核心功能降级返回兜底数据。治理策略要结合业务优先级，避免所有接口一刀切。

网关、链路追踪与容量评估
API 网关承担统一鉴权、路由转发、限流、灰度发布、日志与协议转换等职责，是南北向流量的入口。服务间通信可使用 REST、RPC 或消息队列，需要明确同步与异步边界。可观测性包括日志、指标和链路追踪，链路追踪通过 traceId 串联跨服务调用，帮助定位慢调用和异常节点。容量评估要基于压测和业务峰值，明确每个服务的 QPS、P99 延迟、资源水位和降级预案。微服务治理不是堆砌组件，而是围绕故障场景设计超时、重试、熔断、限流、隔离、降级与可观测性的组合，并通过演练验证预案有效。""",
    },
]
