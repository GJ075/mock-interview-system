import re
from dataclasses import dataclass

_TOKEN_PATTERN = re.compile(r"[a-z0-9][a-z0-9_+#.-]*|[一-鿿]+")
# 只保留强信号词：出现即大概率有可深挖的真实细节。
# 已去掉 项目/为什么/具体/比如/例如/案例/场景/优化/原理/性能/并发/事务/缓存/索引
# 等几乎每份回答都会出现的高频词，避免规则追问被无差别触发。
DEEP_KEYWORDS = (
    "线上故障",
    "生产事故",
    "源码",
    "底层原理",
    "故障排查",
    "排查过程",
    "压测",
    "监控告警",
    "复盘",
    "权衡",
    "取舍",
    "瓶颈",
    "死锁",
    "幂等",
    "限流",
    "熔断",
    "分库分表",
    "一致性",
    "回滚",
    "灰度",
)


@dataclass
class CoverageResult:
    coverage: int
    hit_points: list[str]
    miss_points: list[str]
    deep_keyword: bool


def tokenize(text: str) -> set[str]:
    tokens: set[str] = set()
    for match in _TOKEN_PATTERN.finditer(text.lower()):
        token = match.group(0)
        if token[0].isascii():
            tokens.add(token)
        elif len(token) == 1:
            tokens.add(token)
        else:
            for index in range(len(token) - 1):
                tokens.add(token[index:index + 2])
    return tokens


def evaluate_coverage(answer: str, reference_points: list[str]) -> CoverageResult:
    answer_tokens = tokenize(answer)
    hit_points: list[str] = []
    miss_points: list[str] = []

    for point in reference_points:
        point_tokens = tokenize(point)
        if not point_tokens:
            continue
        overlap = len(point_tokens & answer_tokens) / len(point_tokens)
        if overlap >= 0.28:
            hit_points.append(point)
        else:
            miss_points.append(point)

    total = max(1, len(reference_points))
    coverage = round(100 * len(hit_points) / total)
    deep_keyword = any(keyword in answer for keyword in DEEP_KEYWORDS)
    return CoverageResult(
        coverage=coverage,
        hit_points=hit_points,
        miss_points=miss_points,
        deep_keyword=deep_keyword,
    )


def fallback_followup_question(
    plan_item: dict, coverage: CoverageResult, followup_count: int
) -> str:
    hints = [hint for hint in (plan_item.get("followup_hints") or []) if isinstance(hint, str)]
    if followup_count < len(hints):
        return hints[followup_count]
    if coverage.miss_points:
        return f"请再具体展开「{coverage.miss_points[0]}」这一点，并结合实际项目或场景说明。"
    return "请再结合一个具体项目或场景，把刚才的回答展开说明一下。"
