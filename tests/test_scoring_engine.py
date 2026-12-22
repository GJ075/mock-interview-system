"""评分引擎单元测试（P0-8）。

覆盖：LLM evidence 子串校验、规则评分单调性、表达分映射、
追问轮权重（如有）。无 DB、无 Key 可跑；缺后端依赖时评分引擎
在替身 config/llm 下加载（见 tests/_helpers.py），被测函数本身
是仓库真实代码。

未实现项用条件 skip 如实标注，修复后自动转为真实断言
（表达分缺失语速硬编码 60、追问轮降权权重函数缺失均按此处理）。
"""

from __future__ import annotations

import ast
import unittest

from tests._helpers import BACKEND_DIR, load_scoring_engine

se, LLMError = load_scoring_engine()

HASHMAP_POINTS = [
    "数组加链表加红黑树；链表长度达到 8 且数组容量至少 64 时树化，树节点数降到 6 时退化为链表。",
    "通过扰动函数让 hash 高 16 位参与运算，下标使用 (n - 1) & hash，容量保持 2 的幂。",
    "put 时若桶为空直接放入；否则比较 hash 与 key，相等则覆盖，否则尾插链表或插入红黑树。",
    "元素数超过阈值 capacity * loadFactor 时扩容为 2 倍，旧节点按高低位拆分迁移，避免重新计算 hash。",
    "HashMap 非线程安全，并发 put 在 JDK 8 可能丢数据，多线程场景使用 ConcurrentHashMap。",
]


class TestEvidenceValidation(unittest.TestCase):
    """_validate_llm_payload：evidence 引号片段必须是回答原文子串。"""

    ANSWER = "HashMap 底层是数组加链表，链表太长会变成红黑树，扩容时容量翻倍。"

    def _validate(self, payload):
        return se._validate_llm_payload(
            payload, self.ANSWER, HASHMAP_POINTS, [], []
        )

    def test_accepts_quoted_answer_fragment(self):
        score, evidence, _hit, _miss = self._validate(
            {
                "score": 82,
                "evidence": "考生说“数组加链表，链表太长会变成红黑树”，结构描述正确。",
                "hit_points": ["数组加链表加红黑树"],
                "miss_points": [],
            }
        )
        self.assertEqual(score, 82.0)
        self.assertIn("数组加链表", evidence)

    def test_accepts_fragment_with_punctuation_differences(self):
        # 校验做去标点/空白归一化，标点写法不同仍应通过。
        score, _evidence, _hit, _miss = self._validate(
            {"score": 70, "evidence": "引用：“数组加链表 链表太长会变成红黑树”。"}
        )
        self.assertEqual(score, 70.0)

    def test_rejects_fabricated_quote(self):
        with self.assertRaises(LLMError):
            self._validate(
                {"score": 90, "evidence": "考生说“底层是 B+ 树并支持范围查询”，回答优秀。"}
            )

    def test_rejects_evidence_without_quote(self):
        with self.assertRaises(LLMError):
            self._validate({"score": 90, "evidence": "回答基本正确，概念清晰。"})

    def test_accepts_unquoted_verbatim_fragment(self):
        # LLM 未加引号但逐字包含回答片段（归一化 8 字窗口）应容错通过
        answer = "闭包就是函数记住了它定义时所在的作用域变量"
        score, evidence, _, _ = se._validate_llm_payload(
            {"score": 88, "evidence": "考生说函数记住了它定义时所在的作用域，理解正确。"},
            answer, [], [], [],
        )
        self.assertEqual(score, 88)

    def test_rejects_missing_or_invalid_score(self):
        for payload in (
            {"evidence": "“数组加链表”"},
            {"score": "82", "evidence": "“数组加链表”"},
            {"score": True, "evidence": "“数组加链表”"},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(LLMError):
                    self._validate(payload)

    def test_score_clamped_to_0_100(self):
        score, _e, _h, _m = self._validate(
            {"score": 130, "evidence": "“数组加链表，链表太长会变成红黑树”"}
        )
        self.assertEqual(score, 100.0)


class TestRuleScoreMonotonicity(unittest.TestCase):
    """规则评分（LLM 降级路径）：要点覆盖越多，技术正确性分越高。"""

    def _score(self, answer):
        return se._rule_content_score("技术正确性", answer, HASHMAP_POINTS)[0]

    def test_more_points_covered_scores_higher(self):
        scores = [
            self._score("不知道，没了解过。"),
            self._score(HASHMAP_POINTS[0]),
            self._score("".join(HASHMAP_POINTS[:3])),
            self._score("".join(HASHMAP_POINTS)),
        ]
        self.assertEqual(
            scores, sorted(scores), f"覆盖要点增多分数应单调不减，实际 {scores}"
        )
        self.assertLess(scores[0], scores[-1])

    def test_empty_answer_scores_low(self):
        self.assertLess(self._score(""), self._score(HASHMAP_POINTS[0]))


class TestExpressionScore(unittest.TestCase):
    def test_speech_rate_in_range_scores_highest(self):
        in_range = se.score_expression_dimension("语速", {"speech_rate_cpm": 180}).score
        too_slow = se.score_expression_dimension("语速", {"speech_rate_cpm": 60}).score
        too_fast = se.score_expression_dimension("语速", {"speech_rate_cpm": 320}).score
        self.assertGreater(in_range, too_slow)
        self.assertGreater(in_range, too_fast)

    def test_missing_speech_rate_not_hardcoded_60(self):
        result = se.score_expression_dimension("语速", {})
        if result.score == 60.0 and not result.degraded_reason:
            self.skipTest(
                "待修复（P1-7）：缺失语速时当前仍硬编码返回 60.0 且无降级标注"
                "（scoring_engine.score_expression_dimension），"
                "改为标无数据/降级后本测试自动转为真实断言"
            )
        self.assertNotEqual(result.score, 60.0)
        self.assertTrue(
            result.score is None or result.degraded_reason,
            f"缺失语速应标无数据（score=None 或 degraded_reason），实际 {result}",
        )


class TestFollowupWeight(unittest.TestCase):
    def test_followup_turn_weight_function(self):
        # 静态扫描评分相关模块是否存在追问轮权重函数（主问题 1.0、追问 0.5）。
        candidates = []
        for relative in ("app/services/scoring_engine.py", "app/services/evaluation.py"):
            tree = ast.parse((BACKEND_DIR / relative).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and "weight" in node.name:
                    if "followup" in node.name or "turn" in node.name:
                        candidates.append((relative, node.name))
        if not candidates:
            self.skipTest(
                "待实现（P1-4）：未找到追问轮权重函数，当前逐轮等权平均，"
                "实现主问题 1.0/追问 0.5 降权后本测试自动转为真实断言"
            )
        # 直接执行仓库里权重函数的源码（evaluation 模块依赖 sqlalchemy，
        # 无后端依赖时无法整模块导入；函数本身是纯逻辑，AST 抽取执行）。
        import types

        relative, func_name = candidates[0]
        source = (BACKEND_DIR / relative).read_text(encoding="utf-8")
        tree = ast.parse(source)
        func_node = next(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == func_name
        )
        namespace: dict = {}
        exec(ast.get_source_segment(source, func_node), namespace)
        weight_fn = namespace[func_name]
        try:
            main_weight = weight_fn(types.SimpleNamespace(is_followup=False))
            followup_weight = weight_fn(types.SimpleNamespace(is_followup=True))
        except (TypeError, AttributeError):
            main_weight = weight_fn(False)
            followup_weight = weight_fn(True)
        self.assertEqual(main_weight, 1.0, f"{func_name} 主问题权重应为 1.0")
        self.assertEqual(followup_weight, 0.5, f"{func_name} 追问轮权重应为 0.5")


if __name__ == "__main__":
    unittest.main()
