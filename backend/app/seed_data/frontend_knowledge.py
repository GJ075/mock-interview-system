FRONTEND_KNOWLEDGE_DOCS = [
    {
        "title": "HTML 语义化与 Web 可访问性",
        "source": "自编复习资料，参考 MDN Web Docs、W3C WAI-ARIA 规范整理",
        "content": """语义化 HTML 的价值
HTML 语义化是指根据内容含义选择恰当的标签，例如用 header、nav、main、article、section、aside、footer 描述页面结构，用 h1 到 h6 表达标题层级，用 ul、ol、dl 表达列表，用 table 表达二维数据。语义化带来三方面收益：屏幕阅读器等辅助技术可以理解页面结构并支持跳转；搜索引擎更容易识别内容主题与层级；团队协作和样式维护更清晰，减少无意义的 div 嵌套。语义化不是要求每个容器都必须有专门标签，而是优先选择表达含义最准确的原生元素。比如可点击操作优先使用 button 或 a，而不是给 div 绑定点击事件后模拟按钮行为。

可访问性基础
Web 可访问性目标是让不同能力、设备与环境的用户都能使用页面。常见实践包括：保证键盘可操作与可见焦点；为图片提供有意义的 alt，装饰图片使用空 alt；表单控件与 label 关联；错误提示与输入框通过 aria-describedby 关联；模态框打开后管理焦点并限制焦点循环，关闭后把焦点还给触发按钮；颜色对比度满足 WCAG 要求，不仅依赖颜色传达信息；尊重 prefers-reduced-motion。原生按钮自动支持键盘与焦点，若必须自定义组件，需要补全 role、tabindex、键盘事件与 aria 状态，不能只加 aria 属性却忽略交互行为。

ARIA 使用原则
ARIA 可以补充原生 HTML 无法表达的语义，例如 aria-label、aria-expanded、aria-controls、aria-live、aria-current。使用原则是优先使用原生语义元素，只有原生元素无法满足时才使用 ARIA；不要给已有语义的元素添加重复或冲突的角色；ARIA 只改变辅助技术感知，不会自动增加键盘行为或焦点管理。aria-live 区域用于动态提示，例如表单提交结果或异步加载消息，普通轮询更新应使用 polite，紧急错误才用 assertive，并避免频繁播报。隐藏纯装饰内容可用 aria-hidden，但被隐藏的元素不应包含可交互控件。

表单与可访问性
表单是可访问性问题高发区。每个输入控件都应有可访问名称，可以通过 label 的 for 属性关联，或把输入框包裹在 label 中。占位符不能替代 label，因为输入后占位符消失，屏幕阅读器也不总是依赖它。必填字段使用 required 和必要的说明，错误信息应明确描述问题和修复方式，并在提交失败时把焦点移到错误摘要或首个错误字段。输入类型和 autocomplete 应准确设置，便于移动端键盘与密码管理器。自定义下拉框、日期选择器需要完整的键盘导航、角色与状态同步，实现成本高时优先使用成熟组件库。

结构与导航实践
页面应有清晰的主标题和标题层级，避免跳级；main 区域通常只出现一次，导航使用 nav 并配合 aria-label 区分多个导航。跳到主内容链接在长页面和键盘用户场景很有价值。语言属性 lang 应正确设置，帮助屏幕阅读器选择发音。表格表头使用 th 与 scope，复杂表格增加 caption 与 headers 关联。图片、图标按钮、音视频都需要替代文本或字幕。可访问性应纳入组件验收清单，配合 axe、Lighthouse 与键盘手工测试，而不是上线后补救。

常见误区与检查清单
常见误区包括：认为无障碍只服务视障用户；用 div 模拟按钮却不支持 Enter 和空格；移除所有 outline 导致键盘用户失去焦点位置；使用正 tabindex 打乱自然顺序；把重要信息只放在 hover 效果中；模态框背景仍可被聚焦；动态内容更新没有 live region。检查时应从键盘、屏幕阅读器、缩放、对比度和弱网多个维度验证，并关注触控目标尺寸。语义化与可访问性不是额外负担，而是前端工程质量的一部分，良好的语义结构也会让样式和测试更稳定。""",
    },
    {
        "title": "CSS 布局体系与响应式设计",
        "source": "自编复习资料，参考 MDN CSS 文档与 W3C 布局规范整理",
        "content": """盒模型与层叠上下文
CSS 盒模型由内容区、内边距、边框和外边距组成。标准盒模型下 width 只表示内容区宽度，设置 padding 和 border 会让元素实际占用变大；box-sizing: border-box 使 width 包含 padding 与 border，更符合布局直觉，通常在全局重置中统一设置。外边距折叠发生在相邻块级元素垂直方向、父子元素之间等场景，可通过 border、padding、overflow、display: flow-root 或 BFC 隔离。层叠上下文决定元素在 z 轴上的绘制顺序，position 配合 z-index、opacity、transform、filter 等属性可能创建新的层叠上下文。排查遮挡问题时应查看层叠上下文边界，而不是不断增大 z-index。

Flex 布局
Flex 是一维布局模型，适合行或列方向的排列、对齐与空间分配。容器设置 display: flex 后，主轴由 flex-direction 决定，justify-content 控制主轴对齐，align-items 控制交叉轴对齐，gap 控制间距。子项的 flex 属性是 flex-grow、flex-shrink、flex-basis 的简写，常用 flex: 1 表示可伸缩占满剩余空间。flex-shrink 默认 1 会导致子项被压缩，input 等元素需要 min-width: 0 才能在弹性布局中正确收缩并出现省略号。margin: auto 在 flex 中可以吸收剩余空间，实现局部推右或居中。Flex 适合导航栏、工具栏、卡片内对齐与垂直居中。

Grid 布局
Grid 是二维布局模型，适合页面整体骨架、仪表盘和规则网格。display: grid 配合 grid-template-columns、grid-template-rows 定义轨道，repeat、minmax、auto-fit、auto-fill 可创建响应式网格，fr 单位按比例分配剩余空间。grid-template-areas 可以直观描述页面区域，子项通过 grid-area 放置。Grid 与 Flex 可以组合使用：外层 Grid 划分区域，内部 Flex 处理一维排列。Grid 的 min-content、max-content、auto 和 align-content 等概念需要结合具体例子理解。对于未知数量的卡片列表，repeat(auto-fit, minmax(240px, 1fr)) 可以在不写媒体查询的情况下实现自适应列数，但要注意容器宽度与 gap。

响应式设计
响应式设计不是简单地写几个媒体查询，而是让页面在不同视口、设备能力和内容长度下都可用。首先需要正确设置 viewport meta，其次采用移动优先的渐进增强策略，以内容断点为主而不是绑定具体设备型号。布局上结合流式容器、百分比、fr、minmax、clamp 与媒体查询；图片使用 srcset、sizes 和现代格式，根据 DPR 与视口选择合适资源；字体使用相对单位和回退栈，避免文本溢出。移动端还需考虑软键盘、安全区 env(safe-area-inset-*)、点击热区、横向溢出和横竖屏切换。响应式不仅关注宽度，也应覆盖深色模式、减少动画偏好和触控与鼠标的不同交互方式。

定位、浮动与常见布局问题
position 取值包括 static、relative、absolute、fixed、sticky。relative 保留文档流位置并作为绝对定位包含块；absolute 脱离文档流，相对最近的非 static 祖先定位；fixed 相对视口；sticky 在滚动到阈值前表现为相对定位，之后固定。粘性定位受父容器边界限制，父元素 overflow 设置可能导致失效。浮动最初用于文字环绕，现在主要用 BFC 清除浮动或 flex/grid 替代。常见问题包括高度塌陷、margin 塌陷、绝对定位居中、等宽高卡片、文本截断多行、宽高比保持等。应优先使用现代布局能力，减少魔法数字和脆弱的负边距。

工程中的 CSS 组织
随着项目增长，CSS 需要可维护的组织方式。常见方案包括设计变量、组件作用域样式、CSS Modules、Tailwind 等原子化方案、CSS-in-JS 与 BEM 命名约定。关键是建立间距、颜色、字体、圆角、阴影等设计令牌，避免随意硬编码；控制选择器复杂度，避免深层嵌套与全局污染；利用 @layer 或组件样式隔离管理优先级。性能方面要关注首屏关键 CSS、避免过大的未使用样式、动画尽量使用 transform 与 opacity 以减少重排重绘。可访问性与响应式测试应成为样式交付的一部分。""",
    },
    {
        "title": "JavaScript 作用域、闭包与原型链",
        "source": "自编复习资料，参考 MDN JavaScript 指南与 ECMAScript 规范整理",
        "content": """执行上下文与作用域
JavaScript 代码执行前会创建执行上下文，包括变量环境、词法环境和 this 绑定。作用域分为全局作用域、函数作用域和块级作用域，var 只有函数作用域并存在变量提升，let 与 const 具有块级作用域和暂时性死区。函数声明会整体提升，函数表达式按变量提升规则处理。作用域链在函数定义时确定，而不是调用时确定，这决定了闭包捕获的是词法作用域中的变量。理解提升、暂时性死区和作用域链，可以解释很多看似反直觉的输出题，也能避免循环中使用 var 绑定事件导致共享同一变量的问题。

闭包原理与实践
闭包是函数与其词法作用域的组合，即使外层函数已经返回，内部函数仍能访问外层变量。闭包常用于封装私有状态、函数工厂、防抖节流、柯里化和模块模式。每次调用外层函数都会创建新的词法环境，因此不同闭包实例之间的状态相互独立。闭包的代价是被引用的变量无法按常规回收，如果闭包被长期持有，可能造成内存占用。典型风险包括事件监听未移除、定时器未清理、缓存无上限和循环引用。使用闭包时应明确生命周期，在组件卸载或不再需要时释放引用。

this 绑定规则
this 的值取决于函数调用方式，而不是定义位置。普通函数调用在非严格模式下指向全局对象，严格模式为 undefined；对象方法调用指向调用对象；call、apply、bind 可以显式指定 this；new 调用时 this 指向新创建的实例；箭头函数没有自己的 this，继承外层词法作用域的 this。绑定优先级通常是 new 高于显式绑定，显式绑定高于方法调用，方法调用高于默认绑定。箭头函数适合回调中保留外层 this，但不能作为构造函数，也没有 arguments 和 prototype。理解 this 规则比背输出题更重要，实际开发中应保持函数调用上下文清晰。

原型与继承
每个对象都有内部属性 [[Prototype]] 指向原型对象，访问属性时若自身不存在会沿原型链向上查找，直到 null。函数的 prototype 属性是实例的原型对象，实例的 constructor 指向构造函数。原型链可实现方法共享，避免每个实例重复创建函数。class 是构造函数与原型继承的语法糖，extends 会设置子类原型链并建立构造函数关联，子类构造器必须先调用 super。ES6 类的本质仍是原型继承，但语义更清晰，且类声明不会提升到可用状态。判断属性来源可使用 hasOwnProperty 或 Object.hasOwn，遍历时注意 for...in 会枚举继承的可枚举属性。

对象创建与常用方法
创建对象的方式包括对象字面量、工厂函数、构造函数、class 和 Object.create。Object.create(proto) 可以显式指定原型，适合实现干净的原型继承。属性描述符可以控制可写、可枚举、可配置，Object.defineProperty 支持 getter 与 setter。展开运算符和 Object.assign 都是浅拷贝，嵌套对象仍共享引用，深拷贝需要根据数据类型选择 structuredClone 或业务定制实现，注意函数、循环引用和特殊对象。Object.keys、values、entries、fromEntries 是常用数据转换方法。数组方法中 map、filter、reduce 不应产生副作用，sort 默认按字符串排序且会修改原数组，需要传递比较函数并使用 toSorted 等不可变方法。

内存管理与垃圾回收
JavaScript 使用自动垃圾回收，常见策略是标记清除和分代回收。判断对象是否可回收看是否从根可达，而不是引用计数。全局变量、闭包、事件监听、定时器、DOM 引用、WebSocket 和缓存是常见泄漏源。单页应用中组件卸载后应取消订阅、清除定时器、断开观察者并释放大对象。WeakMap 和 WeakSet 持有弱引用，适合给对象附加元数据而不阻止回收。使用 Chrome DevTools Memory 面板的堆快照和分配时间线可以定位泄漏。理解作用域与引用关系，是写出可靠 JavaScript 和处理内存问题的基础。""",
    },
    {
        "title": "JavaScript 异步编程与事件循环",
        "source": "自编复习资料，参考 HTML Living Standard 事件循环、MDN Promise 文档整理",
        "content": """单线程与事件循环
JavaScript 主线程是单线程的，但浏览器通过事件循环协调脚本执行、渲染、用户交互与网络任务。调用栈执行同步代码，异步任务完成后回调被放入任务队列。事件循环每轮会取出一个宏任务执行，随后清空所有微任务队列，再根据需要进行渲染，然后进入下一轮。宏任务包括 setTimeout、setInterval、I/O、用户事件、MessageChannel 等；微任务包括 Promise.then、queueMicrotask、MutationObserver 等。微任务会在当前宏任务结束后立即全部执行，因此递归创建微任务可能饿死渲染和宏任务。理解这一机制可以解释为什么 Promise.then 先于 setTimeout 执行，以及为何大量微任务会影响页面响应。

定时器与调度
setTimeout 和 setInterval 的延迟不是精确时间，只是最早可执行的等待时间，实际执行受主线程阻塞、最小延迟限制和页面后台节流影响。需要稳定帧率动画时应使用 requestAnimationFrame，它在浏览器下次重绘前执行，并自动适配刷新率与页面可见性。requestIdleCallback 适合在空闲时间执行低优先级任务，但兼容性和调度时机需评估。对于 CPU 密集计算，可拆分任务或使用 Web Worker，把计算移出主线程，避免阻塞事件循环。取消异步操作可使用 clearTimeout、AbortController 或任务令牌，避免组件卸载后更新状态。

Promise 基础与状态机
Promise 表示异步操作的最终结果，具有 pending、fulfilled、rejected 三种状态，状态一旦改变不可逆转。then 注册成功和失败回调并返回新的 Promise，支持链式调用，回调返回值会被解析为下一个 Promise，抛出异常则进入拒绝状态。catch 等价于 then(undefined, onRejected)，finally 无论成功失败都会执行且不改变原结果。Promise 构造函数中的执行器同步执行，resolve 一个 Promise 会采用其状态。常见错误包括忘记 return 导致链断裂、在 then 中混用回调风格、未处理拒绝导致 unhandledrejection。应始终处理错误或在上层统一兜底。

Promise 组合与并发控制
Promise.all 接收可迭代对象，全部成功时按输入顺序返回结果，任一失败则立即拒绝；Promise.allSettled 等待全部结束并返回每个任务的状态与值；Promise.race 返回最先落定的结果；Promise.any 返回最先成功的 Promise，全部失败时抛出 AggregateError。并发请求需要控制并发数，避免瞬时打满连接或下游服务。可以实现一个任务池：维护运行中数量、等待队列和结果数组，每完成一个任务就从队列取下一个，直到全部完成。业务中还需处理超时、取消和重试，重试应限制次数并使用指数退避与抖动，只对幂等操作重试。

async/await 与错误处理
async 函数总是返回 Promise，await 会把后续代码放入微任务中恢复执行。使用 try/catch 捕获 rejected Promise 时要注意循环中的并行与串行差异：在循环里 await 是串行，先 map 成 Promise 数组再 Promise.all 是并行，但要控制并发上限。await 一个非 Promise 值会立即继续，但仍可能产生一次微任务调度。错误处理应区分可恢复错误与需要中断的错误，避免吞掉异常。对于独立任务，可使用 Promise.allSettled 并在结果中统一决定成功或失败，避免一个失败导致其他结果丢失。顶层 await 只适用于模块环境。

手写 Promise 与常见面试题
实现简化版 Promise 的核心包括：维护 state、value 和回调列表；resolve 与 reject 只能生效一次；then 返回新 Promise，根据回调返回值决定新 Promise 的状态；回调需要通过微任务异步执行；处理 thenable 与循环引用。手写时不必追求完整规范，但要讲清状态不可逆、链式调用、值穿透与异常捕获。常见输出题如 async 函数中 await 前后执行顺序、Promise.resolve().then 与 setTimeout 的顺序、then 中抛出异常后的捕获位置，应通过事件循环和微任务队列逐步分析，不靠死记结论。""",
    },
    {
        "title": "TypeScript 类型系统与工程实践",
        "source": "自编复习资料，参考 TypeScript 官方手册与严格模式最佳实践整理",
        "content": """TypeScript 的定位
TypeScript 是 JavaScript 的超集，在编译期提供静态类型检查，最终编译为 JavaScript 运行。类型系统的价值不是消灭所有运行时错误，而是在开发阶段提前暴露接口不匹配、空值访问、拼写错误和重构遗漏，同时提升代码可读性与编辑器智能提示。引入 TypeScript 应循序渐进，开启 strict 后可能暴露大量历史问题，可通过 tsconfig 分阶段迁移。类型设计应服务于业务建模，避免无意义的类型体操与大量 any。类型检查发生在编译期，不能替代运行时输入校验，尤其是来自接口、URL、本地存储和表单的数据。

基础类型与对象类型
基础类型包括 string、number、boolean、null、undefined、symbol、bigint、unknown、never、void 和 object。interface 用于描述对象结构并支持声明合并，type 可以为对象、联合、交叉、元组、函数签名等创建别名。可选属性使用 ?，只读属性使用 readonly，索引签名用于动态键。联合类型表示多种可能，交叉类型组合多个类型。字面量类型和 as const 可以保留更精确的类型信息。类型断言 as 只告诉编译器相信开发者，不进行运行时转换，滥用会掩盖真实问题；非空断言 ! 同样应谨慎使用。

类型收窄与安全边界
类型收窄是指通过运行时检查把联合类型缩小为更具体类型。常见方式包括 typeof、instanceof、in、Array.isArray、判别联合属性、自定义类型守卫和断言函数。判别联合通过一个公共字段区分不同变体，是建模请求状态、结果和表单状态的常用方式。unknown 是安全的任意类型，使用前必须收窄，适合作为 catch 变量和外部输入类型；any 会关闭检查并传播，应尽量避免。never 可用于穷尽检查，确保分支覆盖所有情况。函数重载与泛型帮助公共 API 表达更精确的输入输出关系。

泛型与工具类型
泛型使函数、接口和类能够复用逻辑同时保持类型关联。约束 extends 限定类型参数能力，默认类型参数减少调用方负担，keyof、索引访问和映射类型可以派生出精确类型。常用内置工具类型包括 Partial、Required、Readonly、Pick、Omit、Record、Exclude、Extract、NonNullable、ReturnType、Parameters 和 Awaited。理解其实现方式比只会调用更重要，例如 Pick<T, K extends keyof T> 通过映射类型选择属性。条件类型与 infer 可以实现类型提取和分发，但过度复杂的类型体操会降低可读性、增加编译耗时，团队应约定复杂度边界。

工程配置与类型声明
tsconfig 中 strict 会开启 noImplicitAny、strictNullChecks、strictFunctionTypes、strictBindCallApply、noImplicitThis 等选项，建议新项目启用。路径别名应同时配置 baseUrl/paths 与打包工具解析。第三方库缺少类型时可安装 @types 包，或编写最小声明文件，避免用 any 逃避。类型声明应尽量精确但不追求完美，公共组件 Props、API DTO、事件回调和状态类型应重点建模。运行时 schema 校验库可以从类型生成校验器，或从 schema 推导类型，保证编译期类型与运行时数据一致。

类型与业务建模
良好的类型建模能把不可能状态排除在代码之外。例如接口响应可以建模为加载中、成功、失败三种状态，避免多个布尔值组合出非法状态；表单字段使用可选与联合类型表达校验状态；权限使用字面量联合而非任意字符串。避免把后端数据库实体直接当作前端类型，DTO 与视图模型应显式转换。重构时类型系统能提示所有受影响调用点，但要注意类型断言、any 和过宽类型会削弱保护。面试中应展示如何用 TypeScript 降低协作成本、提前发现问题，而不是仅罗列语法。""",
    },
    {
        "title": "React 核心原理、Hooks 与状态管理",
        "source": "自编复习资料，参考 React 官方文档与常见工程实践整理",
        "content": """React 的设计理念
React 是用于构建用户界面的 JavaScript 库，核心理念是声明式、组件化和单向数据流。开发者描述某个状态下界面应该是什么样，React 负责把变化高效更新到 DOM。组件是 UI 的基本单元，可以是函数组件或类组件，现代开发以函数组件和 Hooks 为主。Props 是父组件传入的只读数据，State 是组件内部管理的可变数据，状态变化触发重新渲染。React 鼓励状态提升与组合，避免通过继承复用组件。理解渲染是状态与 props 的函数，可以避免直接操作 DOM 和依赖隐式共享状态。

渲染与协调
组件渲染时返回 JSX，JSX 经编译后生成 React 元素对象，React 通过协调算法比较新旧树并提交必要的 DOM 更新。首次渲染会创建 Fiber 树，更新时根据优先级调度工作单元。React 17 之前事件委托在 document，React 18 起多根节点场景改为挂载容器。状态更新可能是异步批量处理的，事件处理函数中的多次 setState 会合并，React 18 的自动批处理覆盖 Promise、setTimeout 等场景。严格模式下开发环境会故意重复调用部分生命周期和函数以暴露副作用问题，因此副作用必须正确清理。渲染函数应保持纯函数，不修改外部状态。

虚拟 DOM 与 Diff
虚拟 DOM 是 React 元素的树形描述，协调时 React 比较新旧 Fiber 树。Diff 策略基于经验假设：不同类型元素直接替换子树，同类型元素保留 DOM 节点并更新属性；列表通过 key 建立新旧节点映射，尽可能复用。key 必须稳定唯一，使用数组下标在插入、删除、排序时可能导致状态错位和不必要更新。虚拟 DOM 并非在所有场景都比手动 DOM 操作快，其核心价值是声明式抽象、可预测更新和跨平台能力。React Fiber 将渲染工作拆分为可中断单元，支持优先级调度、时间切片与并发特性。

Hooks 规则与常见问题
Hooks 只能在组件或自定义 Hook 顶层调用，不能放在条件、循环或嵌套函数中，因为 React 依赖调用顺序匹配状态。useState 的初始化函数只在首次渲染执行，函数式更新可避免闭包读到旧状态。useEffect 用于同步外部系统，依赖数组要完整，返回清理函数取消订阅、定时器或请求。不要为了派生状态滥用 useEffect，能计算的值直接计算。useMemo 和 useCallback 用于稳定引用与避免昂贵计算，应在有性能证据时使用，并配合 React.memo。useRef 保存不触发渲染的可变值或引用 DOM。自定义 Hook 用于抽取可复用状态逻辑，但每次调用拥有独立状态。

状态管理与服务端数据
状态按来源可分为组件本地状态、提升后的共享状态、全局 UI 状态和服务端数据。应尽量让状态靠近使用它的组件，避免把所有状态放入全局 Store。跨组件共享可使用 Context 或状态库，Context 值变化会触发所有消费者更新，需拆分 Context 或配合选择器优化。服务端数据通常使用请求库管理缓存、失效、重试和乐观更新，与 UI 状态分离。状态设计遵循单一数据源、最小状态、可推导不重复存储。表单、弹窗、多步骤流程等复杂状态可使用 reducer 统一管理转移逻辑。

性能优化与测试
React 性能优化首先定位瓶颈：使用 React DevTools Profiler 查看渲染次数与耗时，避免在渲染函数中创建大对象或进行昂贵计算。组件拆分、状态下沉、稳定 props、列表虚拟化和路由懒加载往往比随意加 memo 更有效。错误边界用于捕获渲染阶段错误并展示降级 UI，但无法捕获事件处理与异步错误。测试可分为单元测试、组件交互测试和端到端测试，优先测试用户可见行为而非实现细节。可访问性同样重要：使用语义元素、管理焦点、提供标签与键盘操作。""",
    },
    {
        "title": "Vue 3 响应式与组件化开发",
        "source": "自编复习资料，参考 Vue 3 官方文档与组合式 API 指南整理",
        "content": """Vue 的核心设计
Vue 是渐进式 JavaScript 框架，核心包括声明式模板、响应式系统、组件化与生态工具。Vue 3 使用组合式 API 和基于 Proxy 的响应式系统，相比 Vue 2 的 Object.defineProperty 能更好地支持新增删除属性、数组索引和 Map/Set，并减少递归初始化开销。模板语法接近 HTML，通过指令如 v-if、v-for、v-model、v-bind、v-on 声明视图与数据关系。Vue 的核心优势是上手成本低、文档完善、单文件组件组织清晰。回答 Vue 问题应结合项目实际使用版本与写法，避免混淆选项式 API 与组合式 API。

响应式原理
Vue 3 的 reactive 使用 Proxy 拦截对象读写，读取时 track 收集依赖，修改时 trigger 触发更新。ref 用于包装基本类型，通过 .value 访问，在模板中自动解包。依赖收集发生在组件渲染或 computed 求值期间，每个响应式属性关联一组 effect。computed 具有缓存，只有依赖变化时才重新计算；watch 用于执行副作用，可配置 immediate、deep 和 flush。ref 深层对象也会转为响应式，shallowRef 可避免深层代理。响应式转换是惰性的，嵌套对象在访问时再代理。理解依赖追踪有助于避免不必要的深度监听与性能问题。

组件通信与插槽
父子通信通过 props 向下传递数据、emit 事件向上通知，props 应保持单向数据流，不要在子组件直接修改。v-model 是 prop 与事件结合的语法糖，可自定义多个 v-model。跨层级通信可使用 provide/inject，适合主题、表单上下文和插件配置，但要注意注入响应式数据与默认值。插槽用于内容分发，具名插槽和作用域插槽提升组件复用性。模板 ref 用于访问 DOM 或子组件暴露的方法。组件设计应明确输入输出，避免通过事件总线或全局状态造成耦合。

组合式 API 与逻辑复用
setup 或 script setup 中组织逻辑，组合式函数将相关状态、计算属性、监听与生命周期封装成可复用单元，例如 useRequest、usePagination、useForm。Composition API 解决了大型组件中逻辑分散和 mixin 命名冲突问题，但也要避免一个文件堆积过多职责，应按业务域拆分组件与组合式函数。生命周期钩子对应创建、挂载、更新、卸载，onMounted 适合访问 DOM 和发起初始化请求，onUnmounted 清理定时器、监听器和连接。使用 watchEffect 会自动追踪依赖，适合简单副作用；watch 更明确地指定来源和回调。

状态管理与路由生态
小型项目优先使用组件状态和 provide/inject；中大型项目常用 Pinia。Pinia 的 store 包含 state、getters、actions，支持模块化和 TypeScript 类型推导，不推荐在组件外直接解构失去响应性的状态，可使用 storeToRefs。Vue Router 支持嵌套路由、动态路由、导航守卫、懒加载路由组件和滚动行为。导航守卫中需处理登录态恢复与异步权限校验，避免重复跳转和死循环。路由懒加载配合代码分割可减少首屏体积。服务端渲染场景可使用 Nuxt 等框架，注意服务端与客户端状态一致性。

性能与工程实践
Vue 模板编译会进行静态提升、PatchFlag 标记与事件缓存，减少运行时 Diff 开销。性能优化包括路由懒加载、组件按需加载、使用 v-show 与 v-if 的合理选择、v-for 稳定 key、虚拟列表、避免不必要的大响应式对象和深度 watch。大型列表应减少渲染节点并使用分页或虚拟滚动。使用异步组件和 Suspense 改善加载体验。测试可使用 Vitest 与 Vue Test Utils，端到端使用 Playwright 或 Cypress。组件库按需引入，关注样式体积和可访问性。""",
    },
    {
        "title": "前端路由、渲染模式与首屏数据",
        "source": "自编复习资料，参考 React Router、Vue Router、Next.js 与 Nuxt 官方文档整理",
        "content": """前端路由的基本原理
单页应用的路由由浏览器地址与视图映射组成，常见模式有 hash 和 history。hash 路由通过 URL 中 # 后面的部分变化触发 hashchange，不向服务器发送请求，兼容性好但 URL 不够简洁；history 路由使用 pushState、replaceState 修改地址并监听 popstate，需要服务器配置 fallback 把未知路径都返回入口 HTML，否则刷新会 404。前端路由负责匹配路径、渲染对应组件、管理嵌套路由和导航守卫。路由参数变化时组件可能复用，需要监听参数变化重新加载数据，或在框架中使用 key 强制重建。路由元信息可用于权限、标题和面包屑。

路由权限与登录态
受保护路由需要在进入前确认登录态和角色权限。常见流程是在应用启动时恢复令牌并请求用户信息，恢复期间展示加载态，避免刷新瞬间误判未登录。未登录访问受保护页面时记录原始目标路径，登录成功后跳回；无权限时展示 403 页面而不是无限重定向。动态菜单可由权限数据生成，按钮级权限控制展示与禁用，但前端权限只负责用户体验，所有敏感操作必须由服务端再次校验。退出登录时清理令牌、用户信息、缓存和订阅，并跳转登录页。嵌套路由的守卫要注意父子执行顺序与异步守卫的错误处理。

懒加载与代码分割
路由级懒加载通过动态 import 把页面拆分为独立 chunk，首屏只加载当前路由所需代码，能显著减少初始 JavaScript 体积。配合 Suspense、加载骨架或过渡动画提升体验。过度拆分会导致请求数量过多，应按页面和稳定业务域拆分，公共依赖通过合理分包策略复用缓存。预加载可以在空闲时提前加载可能访问的路由，但需结合网络状况与用户行为，避免浪费带宽。组件级懒加载适用于体积大且非首屏的编辑器、图表和弹窗。构建工具的分包策略和缓存哈希会影响长期缓存效果。

渲染模式比较
CSR 在浏览器执行 JavaScript 渲染页面，开发部署简单但首屏依赖 JS 下载与执行，SEO 较弱。SSR 在服务端生成 HTML 后发送到浏览器，首屏内容更快可见且利于 SEO，但增加服务端压力与 hydration 复杂度。SSG 在构建时生成静态页面，适合内容变化不频繁的博客、文档和营销页，可配合 ISR 增量更新。同构渲染需要保证服务端与客户端渲染结果一致，避免直接访问 window、document 或使用随机数导致 hydration mismatch。选择渲染模式要结合内容更新频率、SEO 需求、服务器成本与交互复杂度，而不是默认所有项目都用 SSR。

首屏数据获取
不同框架提供不同的数据获取方式，例如服务端组件直接请求、getServerSideProps、loader、setup 中 await 或客户端请求库。首屏关键数据可在服务端获取并注入，减少客户端瀑布请求；非关键数据可延迟加载或流式渲染。需要注意服务端请求的鉴权、缓存和错误处理，避免把敏感令牌暴露给客户端。客户端请求应处理加载、空态、错误、取消和竞态，接口失败时提供重试或降级。缓存策略要区分用户私有数据与公共数据，防止不同用户间数据串用。

常见问题与调试
路由相关问题包括刷新 404、部署子路径资源加载失败、路由切换不重新请求、浏览器前进后退状态丢失、内存泄漏和导航守卫死循环。排查时查看 Network、Router 状态与控制台告警，确认 basename、publicPath、history fallback 和服务端重写配置一致。对于滚动位置恢复、锚点跳转和页面标题更新，应在路由变化后统一处理。路由设计应保持 URL 可读、可分享、可回退，参数与查询字符串有明确语义。良好的路由结构也是前端架构可维护性的基础。""",
    },
    {
        "title": "前端工程化与构建优化",
        "source": "自编复习资料，参考 Vite、Webpack、Rollup 官方文档与前端工程实践整理",
        "content": """模块化演进
JavaScript 模块化经历了全局变量、IIFE、CommonJS、AMD、CMD 到 ES Modules 的演进。CommonJS 使用 require 和 module.exports，运行时加载，适合 Node.js，但静态分析能力弱，不利于 Tree Shaking。ES Modules 使用 import/export，静态结构、编译期可分析，支持循环依赖的实时绑定和顶层 await，是现代前端标准。浏览器通过 type="module" 原生支持 ESM，构建工具负责兼容旧浏览器、依赖解析与产物优化。模块设计中要避免循环依赖、隐藏副作用和过深相对路径，公共模块应有清晰边界与稳定接口。

包管理与依赖治理
npm、pnpm、yarn 负责依赖安装、版本锁定与脚本管理。lock 文件必须提交以保证可复现构建，依赖版本应遵循语义化版本并定期审计安全漏洞。Monorepo 可使用 pnpm workspace、Turborepo 等工具共享包与增量构建。依赖治理包括移除未使用依赖、控制依赖体积、评估维护活跃度与许可证、锁定大版本升级节奏。引入一个大型依赖前应评估包体积、Tree Shaking 支持、浏览器兼容性与替代方案。安全方面关注供应链攻击、typosquatting 与 postinstall 脚本，使用私有源或审计工具降低风险。

Vite 与 Webpack
Vite 开发模式利用浏览器原生 ESM 按需加载源码，依赖通过 esbuild 预构建，启动和热更新速度快；生产模式使用 Rollup 打包，输出优化后的静态资源。Webpack 通过入口构建依赖图，使用 loader 转换非 JS 资源、plugin 扩展能力，生态成熟、配置灵活，适合复杂历史项目。选型时需要考虑团队经验、生态兼容、构建性能和迁移成本。无论使用哪种工具，都应理解入口、输出、模块解析、loader/plugin、开发服务器、环境变量、Source Map 和生产优化等核心概念。

Tree Shaking 与代码分割
Tree Shaking 依赖 ES Modules 的静态结构、无副作用声明与压缩工具分析，移除未被使用的导出。要让 Tree Shaking 生效，应避免 CommonJS 转换、避免模块顶层不可消除的副作用、在 package.json 正确声明 sideEffects，并按需引入组件库而不是整包引入。代码分割通过动态 import 把代码拆成按需加载的 chunk，常见策略包括路由级拆分、大组件异步加载、第三方依赖单独分包。分包不是越细越好，需要平衡首屏体积、请求数量与缓存命中率。使用构建分析工具查看产物体积与依赖占比，定位优化重点。

缓存、环境与发布
生产构建需要内容哈希文件名以支持长期缓存，HTML 入口保持短缓存或协商缓存，静态资源部署到 CDN。环境变量区分开发、测试和生产，敏感配置不能打入前端包。Source Map 应上传到错误监控平台，是否公开取决于安全要求。构建应保证可复现，锁定 Node 版本与依赖版本，在 CI 中执行类型检查、Lint、单元测试和构建。发布流程包括灰度、回滚、版本标记和变更记录。旧版本资源在一段时间内保留，避免用户未刷新 HTML 时请求已删除的 chunk 导致白屏。

代码规范与质量门禁
工程化不仅是构建工具，还包括统一的代码规范和质量门禁。ESLint 负责静态检查，Prettier 负责格式，Stylelint 检查样式，TypeScript 提供类型检查，提交前通过 lint-staged 只检查变更文件。提交信息规范与变更日志便于追踪发布内容。Code Review 关注可维护性、边界状态、可访问性、安全与性能影响。测试分层包括单元测试、组件测试与端到端测试，关键路径优先覆盖。监控与错误上报是工程闭环的一部分，让问题在上线后能被及时发现和定位。""",
    },
    {
        "title": "浏览器网络、HTTP 缓存与跨域",
        "source": "自编复习资料，参考 MDN HTTP 文档、RFC 9110 与浏览器安全实践整理",
        "content": """HTTP 请求与响应基础
HTTP 是无状态应用层协议，请求由方法、URL、请求头和可选请求体组成，响应由状态码、响应头和响应体组成。常见方法有 GET、POST、PUT、PATCH、DELETE、HEAD、OPTIONS，各自语义不同，GET 应安全且幂等，PUT 和 DELETE 通常幂等，POST 不保证幂等。状态码分为 1xx 信息、2xx 成功、3xx 重定向、4xx 客户端错误、5xx 服务端错误，常用 200、201、204、301、302、304、400、401、403、404、409、422、429、500、502、503、504。HTTPS 在 HTTP 与 TCP 之间加入 TLS，提供加密、完整性校验和身份认证，防止窃听与篡改。

连接复用与协议演进
HTTP/1.1 默认支持持久连接与管道化，但存在队头阻塞，浏览器对同域名并发连接数有限制。HTTP/2 引入二进制分帧、多路复用、头部压缩和服务器推送，减少连接开销，但 TCP 层仍可能队头阻塞。HTTP/3 基于 QUIC 和 UDP，实现连接建立更快、流级多路复用和更好的弱网表现。实际优化中可通过 CDN、域名分片历史策略、资源合并或拆分、预连接 dns-prefetch、preconnect 和合理缓存提升体验。理解协议差异有助于解释为什么现代站点使用多路复用后不再盲目合并所有资源。

浏览器缓存
浏览器缓存分为强缓存与协商缓存。强缓存由 Cache-Control 的 max-age、s-maxage、public、private、immutable 等控制，命中后浏览器直接使用本地缓存，不发起请求，响应显示 200 from disk/memory cache。Expires 是旧式绝对时间，受客户端时钟影响。协商缓存通过 ETag/If-None-Match 或 Last-Modified/If-Modified-Since 向服务器验证，未变化返回 304，浏览器复用缓存体。带内容哈希的静态资源适合长期强缓存，HTML 入口应使用 no-cache 或较短缓存，确保用户能获取最新资源引用。Cache-Control 优先级高于 Expires，CDN 缓存还需考虑 s-maxage 与回源策略。

跨域与 CORS
浏览器同源策略限制不同协议、域名或端口之间的资源访问。CORS 是服务端授权的跨域机制，简单请求满足特定方法和请求头时直接发送并检查响应头；非简单请求会先发送 OPTIONS 预检，服务端返回 Access-Control-Allow-Origin、Allow-Methods、Allow-Headers、Max-Age 等。携带 Cookie 或 Authorization 等凭证时，前端需设置 credentials，服务端必须返回具体 Origin 且 Allow-Credentials 为 true，不能使用通配符 *。开发环境常用代理或 Vite/Next 的 rewrites 避免跨域。JSONP 只支持 GET 且存在安全风险，已不推荐。跨域报错应查看预检请求与响应头，而不是只看业务请求。

Cookie 与登录态
Cookie 是浏览器存储的小段数据，每次同域请求会自动携带。常用属性包括 Domain、Path、Expires/Max-Age、Secure、HttpOnly 和 SameSite。HttpOnly 防止脚本读取，降低 XSS 窃取令牌风险；Secure 仅通过 HTTPS 发送；SameSite=Lax 在大多数跨站请求中不发送，Strict 最严格，None 必须配合 Secure 用于跨站场景。登录态方案包括 Session Cookie、JWT 存放在 HttpOnly Cookie 或内存、OAuth2/OIDC。前端存储令牌需权衡 XSS 与 CSRF 风险，刷新令牌应加强保护。退出登录要同时清理客户端状态与服务端会话或令牌黑名单。

网络调试与性能
调试网络问题应熟练使用浏览器 DevTools Network 面板，查看请求方法、状态码、请求头、响应头、Timing、Cookies、重定向与瀑布图。常见问题包括 DNS 慢、TLS 握手慢、TTFB 高、资源体积大、阻塞渲染、请求瀑布、缓存未命中和 CORS 预检。优化时可使用 CDN、HTTP/2 或 HTTP/3、gzip/brotli 压缩、资源预加载与懒加载、接口缓存与合并、图片响应式加载。网络性能不仅是前端问题，还需后端、网关与 CDN 协同，衡量指标包括 DNS、连接、TTFB、内容下载与整体 LCP。""",
    },
    {
        "title": "前端安全：XSS、CSRF 与内容安全策略",
        "source": "自编复习资料，参考 OWASP Top 10、MDN Web Security 与 CSP 规范整理",
        "content": """前端安全威胁模型
前端安全需要明确不可信输入来源：URL 参数、表单、接口响应、第三方脚本、本地存储、postMessage、富文本和文件上传。前端运行在用户浏览器中，任何前端校验都可被绕过，安全边界必须在服务端。常见前端相关漏洞包括 XSS、CSRF、点击劫持、开放重定向、敏感信息泄露、依赖供应链攻击、跨站脚本注入与不安全的 postMessage。防御原则是最小权限、纵深防御、默认安全和不信任输入。前端开发者应理解攻击原理，而不是只记住几个 API。

XSS 原理与分类
XSS 是攻击者把恶意脚本注入页面并在受害者浏览器执行。存储型 XSS 中恶意内容存入数据库，其他用户访问时触发，常见于评论、昵称、富文本；反射型 XSS 中恶意内容来自请求参数并直接回显；DOM 型 XSS 是前端代码把不可信数据写入 innerHTML、eval、location 或危险属性导致。XSS 可窃取 Cookie、篡改页面、发起 CSRF 请求或键盘记录。防御核心是输出编码与上下文隔离：HTML 文本、属性、URL、JavaScript、CSS 不同上下文需要不同编码。现代框架默认文本插值会转义，但 dangerouslySetInnerHTML、v-html 和直接 DOM 操作会绕过保护。

XSS 防御实践
防御 XSS 应避免使用 innerHTML、outerHTML、document.write、eval、new Function 拼接不可信内容；必须渲染富文本时使用成熟的白名单清洗库，限制允许的标签、属性和 URL 协议，禁止事件属性和 javascript: 链接。Cookie 设置 HttpOnly 降低被脚本读取风险，敏感令牌尽量不放在 localStorage。服务端也要做输入校验与输出编码，不能假设前端已过滤。Content-Security-Policy 通过限制脚本来源、禁止 inline script 或使用 nonce/hash 提供纵深防御，但配置错误可能被绕过或破坏站点，应先使用 Content-Security-Policy-Report-Only 收集报告再逐步收紧。

CSRF 原理与防御
CSRF 是攻击者诱导已登录用户在不知情情况下向目标站点发送请求，利用浏览器自动携带 Cookie 的特性。典型场景是恶意页面中的图片或表单指向银行转账接口。防御方式包括 CSRF Token：服务端生成随机令牌，前端在请求头或表单中携带，服务端校验与会话绑定；SameSite Cookie 设置为 Lax 或 Strict；校验 Origin 和 Referer；敏感操作二次确认或验证码；使用自定义请求头触发预检。对于纯 JWT 放在 Authorization 头的 API，传统 CSRF 风险较低，但若令牌存在 Cookie 中仍需防护。GET 请求不应产生副作用。

内容安全策略 CSP
CSP 通过 HTTP 响应头或 meta 标签限制页面可以加载的资源来源，减少 XSS 与数据注入影响。常见指令包括 default-src、script-src、style-src、img-src、connect-src、font-src、frame-ancestors、base-uri、form-action 和 object-src。script-src 支持 nonce、hash 和 strict-dynamic，可限制内联脚本；frame-ancestors 防御点击劫持；report-uri 或 report-to 收集违规报告。部署时应先开启 Report-Only 观察误报，逐步迁移内联脚本与第三方资源，避免直接使用 unsafe-inline 导致策略失效。CSP 是纵深防御，不能替代输出编码和输入校验。

供应链与客户端存储安全
现代前端项目依赖大量 npm 包，供应链攻击可能通过恶意包、后门版本或劫持维护者账号进入构建产物。应锁定依赖版本、使用可信源、启用依赖审计、限制安装脚本权限并定期升级。第三方脚本应评估必要性与权限，使用 SRI 校验资源完整性，避免在不必要页面加载。localStorage 中不要保存长期敏感令牌或个人信息，必须存储时评估 XSS 风险并缩短有效期。postMessage 要校验 origin 与消息结构，iframe 使用 sandbox，window.opener 设置 noopener。安全应贯穿开发、构建、发布与监控。""",
    },
    {
        "title": "前端性能优化与线上监控",
        "source": "自编复习资料，参考 web.dev Core Web Vitals 指南与浏览器 Performance 文档整理",
        "content": """性能指标体系
前端性能指标分为加载性能、交互性能与视觉稳定性。Core Web Vitals 包括 LCP 最大内容绘制、INP 交互到下一次绘制、CLS 累积布局偏移，良好阈值分别约为 2.5 秒、200 毫秒和 0.1，统计通常取第 75 百分位。其他指标包括 TTFB、FCP、TBT、长任务与资源体积。实验室数据来自 Lighthouse 或 WebPageTest，适合发现问题和回归；真实用户监控来自线上用户，反映真实网络、设备与使用路径。两者应结合使用，避免只在本地高性能设备上判断优化效果。性能目标应绑定业务场景与用户群体。

加载性能优化
加载性能首先关注关键渲染路径。减少首屏 HTML 体积、CSS 与 JavaScript 阻塞、服务端响应时间和关键资源数量。常见手段包括路由级代码分割、按需引入组件库、移除未使用依赖、使用现代图片格式并设置正确尺寸、图片懒加载、字体子集化与 font-display、预加载 LCP 资源、预连接关键域名、启用 brotli/gzip 压缩与 CDN。预加载要谨慎使用，避免争抢关键带宽。骨架屏可以改善感知性能但不能替代真实加载速度。对于首屏接口，减少串行请求、接口聚合、服务端渲染或流式渲染都能缩短 LCP。

渲染与交互性能
浏览器渲染流水线包括样式计算、布局、绘制与合成。频繁读写布局属性会触发强制同步布局，应批量读取后再写入。动画优先使用 transform 和 opacity，避免触发布局与绘制。长任务会阻塞主线程导致交互卡顿，INP 变差；应拆分任务、使用 scheduler.yield 或 setTimeout 让出主线程、把重计算移到 Web Worker。大列表使用虚拟滚动，避免一次渲染数千 DOM 节点；稳定 key 减少不必要重渲染；节流与防抖处理高频事件。使用 Performance 面板录制交互，查看长任务、火焰图和布局偏移，针对瓶颈优化。

资源与缓存策略
静态资源使用内容哈希文件名和长期强缓存，CDN 分发并配置合理的缓存规则；HTML 入口保持短缓存或协商缓存，确保新版本引用正确。接口数据根据业务实时性设置缓存与失效策略，避免过度缓存导致数据不一致。图片按视口和 DPR 响应式加载，优先使用 AVIF/WebP 并提供回退，避免尺寸过大。第三方脚本异步加载并评估性能成本，必要时延迟到空闲时加载。压缩与分包需平衡请求数量和缓存命中，构建产物应使用分析工具持续监控体积变化。

线上监控与错误处理
线上监控包括性能指标采集、JavaScript 错误、资源加载失败、接口异常、白屏检测与用户行为采样。可使用 web-vitals 采集 Core Web Vitals，通过 sendBeacon 上报；错误监控要捕获 window.onerror、unhandledrejection、资源加载失败与框架错误边界，并结合 Source Map 还原堆栈。需要采样、去重和限流，避免监控本身影响性能或泄露敏感数据。告警应结合版本、设备、浏览器与地区维度，便于快速判断影响范围。发布采用灰度与可回滚策略，观察核心指标后再扩大流量。

优化方法论与案例表达
性能优化应遵循度量、定位、假设、优化、验证、监控的闭环，而不是凭经验堆技巧。先明确业务目标与基线，例如首屏时间、转化率、长任务或包体积；再用工具定位瓶颈，优先处理收益最大的问题；优化后通过实验室和真实用户数据验证，并观察是否引入回归。面试回答性能案例时，应说明问题背景、指标基线、定位过程、具体改动、验证结果和取舍。避免夸大单个技巧的作用，强调持续监控和工程化保障，例如包体积预算、性能门禁与监控告警。""",
    },
]
