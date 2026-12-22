"""口语化评分验收（P0-8）：术语完整 vs 口语意思对 vs 流利但错等六种回答。

核心问题：口语化但意思正确的回答（B），技术正确性分不应被
术语完整的回答（A）拉开超过 10 分，且应明显高于流利但错误（D）
与堆砌术语（E）；D 应落入低档（<55，与 grade_for_score 的
「待提升」档一致）。

无 DEEPSEEK_API_KEY（LLM 未配置）时整组 skip 并打印
「待 Jun 本机配 Key 实测」——规则降级分测不出语义等价，
不预设分数、不造假。有 Key 且后端依赖齐全时调用真实评分引擎
（score_content_dimension，技术正确性维度）断言，并要求
source == "llm"，降级为规则分时如实失败。
"""

from __future__ import annotations

import asyncio
import os
import unittest

from tests._helpers import ensure_backend_on_path, load_scoring_engine, stub_reason
import tests._helpers as helpers

ensure_backend_on_path()
se, _LLMError = load_scoring_engine()

from app.seed_data.frontend_catalog import FRONTEND_CATALOG
from app.seed_data.java_catalog import JAVA_CATALOG

DIMENSION = "技术正确性"

HASHMAP_QUESTION = "请讲一下 JDK 8 中 HashMap 的底层结构，以及 put 元素和扩容的主要过程。"
HASHMAP_POINTS = [
    "数组加链表加红黑树；链表长度达到 8 且数组容量至少 64 时树化，树节点数降到 6 时退化为链表。",
    "通过扰动函数让 hash 高 16 位参与运算，下标使用 (n - 1) & hash，容量保持 2 的幂。",
    "put 时若桶为空直接放入；否则比较 hash 与 key，相等则覆盖，否则尾插链表或插入红黑树。",
    "元素数超过阈值 capacity * loadFactor 时扩容为 2 倍，旧节点按高低位拆分迁移，避免重新计算 hash。",
    "HashMap 非线程安全，并发 put 在 JDK 8 可能丢数据，多线程场景使用 ConcurrentHashMap。",
]

# A 术语完整 / B 口语意思对 / C 只对一半 / D 流利但错 / E 堆词 / F 答非所问
HASHMAP_ANSWERS = {
    "A": (
        "JDK 8 的 HashMap 底层是数组加链表加红黑树。put 时先用扰动函数让 hash 的高 16 位"
        "参与运算，再用 (n-1) & hash 定位桶下标，容量保持 2 的幂。桶为空直接放入；"
        "不为空则比较 hash 与 key，相等覆盖 value，否则尾插链表或插入红黑树。"
        "链表长度达到 8 且数组容量至少 64 时树化，树节点数降到 6 时退化回链表。"
        "元素数超过阈值 capacity 乘以负载因子 0.75 时扩容为原来的 2 倍，旧节点按高低位"
        "拆分迁移，不需要重新计算 hash。HashMap 非线程安全，并发 put 可能丢数据，"
        "多线程场景应使用 ConcurrentHashMap。"
    ),
    "B": (
        "它里面就是一个数组，每个格子后面挂着一串链表，链表挂太长了就变成一棵红黑树，"
        "大概是挂到 8 个、而且数组本身够大的时候才变，元素变少了又会变回链表。"
        "往里放东西的时候，先拿 key 算一个哈希，再搅一下让高位也参与进来，"
        "然后算出该放哪个格子。格子是空的就直接放；里面已经有东西了，就看看是不是"
        "同一个 key，是的话就把旧值换掉，不是的话就挂在那串的后面。"
        "装的东西太多、超过一个上限，就会把数组扩大到原来的两倍，老元素分成两拨"
        "搬过去，不用重新算哈希。还有它不是线程安全的，几个线程同时往里放会把数据"
        "弄丢，多线程要用 ConcurrentHashMap。"
    ),
    "C": (
        "HashMap 底层是数组加链表，链表太长会变成红黑树。put 的时候根据 key 的 hash "
        "找到桶的位置，桶里有相同的 key 就覆盖，没有就插到链表后面。"
        "扩容和线程安全这块我记得不太清楚了。"
    ),
    "D": (
        "HashMap 的底层是一棵平衡二叉搜索树，元素按 key 的自然顺序组织，"
        "所以遍历时天然有序。put 时沿着树做二分查找，时间复杂度稳定为 O(log n)，"
        "找到相同 key 就覆盖，找不到就在叶子位置插入并做旋转保持平衡。"
        "负载因子默认是 0.5，链表长度超过 4 就触发树化；扩容时容量每次增加一倍，"
        "所有元素重新计算 hash 后逐个插入新树。另外 HashMap 的 put 方法带 synchronized，"
        "所以它是线程安全的，可以放心在多线程里使用。"
    ),
    "E": (
        "数组、链表、红黑树、扰动函数、负载因子、阈值、树化、退化、尾插、头插、"
        "高低位拆分、CAS、volatile、AQS、ConcurrentHashMap、hash 冲突、拉链法、"
        "开放寻址、容量 2 的幂、扩容因子、fail-fast、modCount、迭代器。"
    ),
    "F": (
        "ArrayList 底层是动态数组，默认容量 10，装满后按 1.5 倍扩容，"
        "扩容时把旧数组拷贝到新数组。随机访问很快是 O(1)，但中间插入删除要移动元素。"
        "它还有 fail-fast 机制，迭代时修改集合会抛 ConcurrentModificationException。"
    ),
}

FRONTEND_QUESTION = "请解释闭包、原型链和 this 的绑定规则，并说明箭头函数与普通函数的区别。"
FRONTEND_POINTS = [
    "闭包是函数与其词法作用域的组合，内部函数可访问外部变量，常用于封装状态与柯里化，也可能延长变量生命周期。",
    "原型链：对象通过 [[Prototype]] 指向原型对象，查找属性沿链向上直到 Object.prototype 的 null。",
    "this 绑定优先级：new > 显式 bind/call/apply > 方法调用 > 默认绑定；箭头函数没有自己的 this、arguments 与 prototype。",
    "箭头函数适合回调与保留外层 this，不能作为构造函数；普通函数可通过 call/apply/bind 改变 this。",
    "class 本质是原型与构造函数的语法糖，extends 会建立原型链并调用 super。",
]
FRONTEND_ANSWERS = {
    "A": (
        "闭包是函数与其词法作用域的组合，内部函数能访问外部函数的变量，常用于封装状态"
        "和柯里化，代价是变量生命周期被延长。原型链是对象通过 [[Prototype]] 指向原型对象，"
        "查找属性时沿链向上，直到 Object.prototype 的 null 为止。this 绑定优先级是 "
        "new 高于显式 bind/call/apply，高于方法调用，高于默认绑定。箭头函数没有自己的 "
        "this、arguments 和 prototype，this 取定义时外层的值，适合回调保留外层 this，"
        "不能作为构造函数；普通函数可以用 call/apply/bind 改变 this。"
        "class 本质是原型与构造函数的语法糖，extends 建立原型链并调用 super。"
    ),
    "B": (
        "闭包就是一个函数记住了它出生时周围的变量，就算外层函数执行完了，"
        "它还能用那些变量，平时拿来藏一个私有状态、做计数器之类的很好用，"
        "缺点是变量一直占着内存不释放。原型链是说每个对象背后都连着一个原型对象，"
        "找属性的时候自己身上没有，就顺着这条链往上找，一直找到最顶上还没有就是 undefined。"
        "this 指向谁主要看函数是怎么被调用的：用 new 调就指向新对象，用 call、apply、bind "
        "能硬指定，作为对象的方法调就指向那个对象，裸调用就是全局或者 undefined，"
        "优先级大概就是这个顺序。箭头函数比较特殊，它没有自己的 this，"
        "用的是写它的时候外层那个 this，所以写回调的时候不用怕 this 跑偏，"
        "但它也不能拿来 new。class 其实就是原型那套东西的语法糖。"
    ),
    "D": (
        "闭包是函数执行时在堆上分配的一块内存区域，用来存放局部变量，函数返回后这块内存"
        "会被垃圾回收，所以闭包里的变量在外部无法再访问。原型链是类继承时父类方法被复制到"
        "子类上形成的一条方法链，查找属性时只查对象自身，查不到就报错。"
        "this 永远指向定义函数时所在的对象，和调用方式无关，bind 只能改变参数不能改变 this。"
        "箭头函数和普通函数完全等价，只是写法更短，同样可以用 new 调用，"
        "也有自己的 arguments 对象。class 是 ES6 引入的真正的类，和原型机制没有关系。"
    ),
}


def anchors_for(catalog) -> dict:
    for item in catalog["competency_model"]:
        if item["dimension"] == DIMENSION:
            return item["anchors"]
    return {}


class TestColloquialScoring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scores: dict[str, float] = {}
        if helpers.SCORING_ENGINE_STUBBED:
            if os.environ.get("DEEPSEEK_API_KEY"):
                raise unittest.SkipTest(
                    "已配 DEEPSEEK_API_KEY 但后端依赖未安装"
                    f"（{stub_reason()}），装好 backend/requirements.txt 后再实测"
                )
            print("待 Jun 本机配 Key 实测：口语化评分验收整组 skip（无 DEEPSEEK_API_KEY）")
            raise unittest.SkipTest("待 Jun 本机配 Key 实测：无 DEEPSEEK_API_KEY，整组 skip")
        if not se.llm_client.is_configured:
            print("待 Jun 本机配 Key 实测：口语化评分验收整组 skip（LLM 未配置）")
            raise unittest.SkipTest(
                "待 Jun 本机配 Key 实测：DEEPSEEK_API_KEY 未配置（LLM 未配置），整组 skip"
            )
        cls.scores = asyncio.run(cls._score_all())
        print(f"口语化评分实测（{DIMENSION}）：{cls.scores}")

    @classmethod
    async def _score_all(cls) -> dict[str, float]:
        scores: dict[str, float] = {}
        groups = (
            ("hashmap", HASHMAP_QUESTION, HASHMAP_POINTS, HASHMAP_ANSWERS, JAVA_CATALOG),
            ("frontend", FRONTEND_QUESTION, FRONTEND_POINTS, FRONTEND_ANSWERS, FRONTEND_CATALOG),
        )
        for prefix, question, points, answers, catalog in groups:
            for label, answer in answers.items():
                result = await se.score_content_dimension(
                    dimension=DIMENSION,
                    anchors=anchors_for(catalog),
                    question_stem=question,
                    question_text=question,
                    answer_text=answer,
                    reference_points=points,
                    retrieved_chunks=[],
                    is_followup=False,
                )
                if result.source != "llm":
                    raise AssertionError(
                        f"{prefix}-{label} 未走 LLM 评分（source={result.source}，"
                        f"degraded_reason={result.degraded_reason}，"
                        f"llm_error={result.llm_error}），口语化验收不能用规则分冒充"
                    )
                scores[f"{prefix}-{label}"] = result.score
        return scores

    def test_hashmap_colloquial_close_to_terminology(self):
        self.assertGreaterEqual(
            self.scores["hashmap-B"],
            self.scores["hashmap-A"] - 10,
            f"口语意思对 B={self.scores['hashmap-B']} 与术语完整 "
            f"A={self.scores['hashmap-A']} 差超过 10 分",
        )

    def test_hashmap_colloquial_beats_fluent_wrong_and_keyword_stuffing(self):
        self.assertGreater(self.scores["hashmap-B"], self.scores["hashmap-D"])
        self.assertGreater(self.scores["hashmap-B"], self.scores["hashmap-E"])

    def test_hashmap_fluent_wrong_is_low_band(self):
        self.assertLess(
            self.scores["hashmap-D"], 55,
            f"流利但错 D={self.scores['hashmap-D']} 未落入低档（<55）",
        )

    def test_frontend_colloquial_close_to_terminology(self):
        self.assertGreaterEqual(
            self.scores["frontend-B"],
            self.scores["frontend-A"] - 10,
            f"前端题口语意思对 B={self.scores['frontend-B']} 与术语完整 "
            f"A={self.scores['frontend-A']} 差超过 10 分",
        )

    def test_frontend_colloquial_beats_fluent_wrong_low_band(self):
        self.assertGreater(self.scores["frontend-B"], self.scores["frontend-D"])
        self.assertLess(self.scores["frontend-D"], 55)


if __name__ == "__main__":
    unittest.main()
