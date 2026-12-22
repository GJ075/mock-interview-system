import json
import re
import time
from dataclasses import dataclass, field

from app.core.config import settings
from app.services.followup import evaluate_coverage
from app.services.llm import LLMError, llm_client

CONTENT_DIMENSIONS = ("技术正确性", "知识深度", "逻辑严谨性", "岗位匹配度")
EXPRESSION_DIMENSIONS = ("语速", "清晰度", "自信度")
DEFAULT_WEIGHTS = {
    "技术正确性": 0.25,
    "知识深度": 0.20,
    "逻辑严谨性": 0.15,
    "岗位匹配度": 0.10,
    "语速": 0.10,
    "清晰度": 0.10,
    "自信度": 0.10,
}
DIMENSION_GUIDES = {
    "技术正确性": {
        "definition": "回答中的技术概念、原理、事实与结论是否准确，是否正确理解岗位相关知识。",
        "indicators": [
            "核心概念语义准确（不要求使用专业术语原词）",
            "关键事实、参数或流程无明显错误",
            "能指出边界条件或常见误解",
            "结论与题目要求一致",
        ],
    },
    "知识深度": {
        "definition": "回答是否讲清底层原理、边界条件与工程取舍，而非仅复述名词或用法。",
        "indicators": [
            "解释为什么而不仅是什么",
            "说明实现机制、适用边界与代价",
            "能联系真实项目或线上场景",
            "对追问有进一步展开空间",
        ],
    },
    "逻辑严谨性": {
        "definition": "回答的结构、论证与结论之间是否连贯、因果闭合、层次清楚。",
        "indicators": [
            "结论先行或主题明确",
            "论据与结论之间有清晰因果链",
            "分点展开、避免散点罗列",
            "能说明前提、反例或权衡",
        ],
    },
    "岗位匹配度": {
        "definition": "回答是否紧扣目标岗位技能树与工程实践，并能用个人经历或项目证据支撑。",
        "indicators": [
            "围绕目标岗位核心能力作答",
            "结合个人职责与项目细节",
            "给出可量化结果或复盘",
            "体现岗位所需的工程意识",
        ],
    },
}
CONTENT_PROMPT_VERSION = "content-score-v4"
RULE_CONTENT_PROMPT_VERSION = "rule-content-v1"
RULE_CONTENT_MODEL = "rule-fallback-v1"
EXPRESSION_MODEL = "rule-expression-v1"
EXPRESSION_PROMPT_VERSION = "expr-map-v1"

DEPTH_KEYWORDS = (
    "原理",
    "底层",
    "源码",
    "机制",
    "边界",
    "取舍",
    "权衡",
    "为什么",
    "因为",
    "实现",
    "性能",
    "压测",
    "监控",
    "排查",
    "优化",
    "场景",
    "项目",
    "案例",
)
STRUCTURE_KEYWORDS = (
    "首先",
    "其次",
    "最后",
    "第一",
    "第二",
    "第三",
    "因为",
    "所以",
    "因此",
    "但是",
    "然而",
    "总结",
    "结论",
    "比如",
    "例如",
    "一方面",
    "另一方面",
)
ROLE_KEYWORDS = (
    "项目",
    "负责",
    "线上",
    "生产",
    "业务",
    "团队",
    "协作",
    "复盘",
    "指标",
    "结果",
    "优化",
    "性能",
    "用户",
    "排查",
    "案例",
    "落地",
)


@dataclass
class DimensionScoreResult:
    # None 表示无数据（如缺失语速特征），调用方不得落库为分数、聚合时须跳过
    score: float | None
    evidence: str
    hit_points: list[str] = field(default_factory=list)
    miss_points: list[str] = field(default_factory=list)
    model_name: str = RULE_CONTENT_MODEL
    prompt_version: str = RULE_CONTENT_PROMPT_VERSION
    temperature: float = 0.0
    source: str = "rule_fallback"
    degraded_reason: str | None = None
    llm_attempts: int = 0
    llm_latency_ms: int | None = None
    llm_error: str | None = None


def clamp_score(value: float) -> float:
    return round(max(0.0, min(100.0, float(value))), 1)


def grade_for_score(score: float) -> str:
    if score >= 85:
        return "优秀"
    if score >= 70:
        return "良好"
    if score >= 55:
        return "合格"
    return "待提升"


def _select_excerpt(answer: str, reference_points: list[str], max_len: int = 110) -> str:
    cleaned = answer.strip()
    if not cleaned:
        return "（未作答）"
    sentences = [part.strip() for part in re.split(r"(?<=[。！？；;！?])|\n+", cleaned) if part.strip()]
    if not sentences:
        sentences = [cleaned]
    best_sentence = sentences[0]
    best_overlap = -1
    point_tokens = {token for point in reference_points for token in re.findall(r"[一-鿿]{2}|[A-Za-z0-9]+", point)}
    for sentence in sentences:
        tokens = set(re.findall(r"[一-鿿]{2}|[A-Za-z0-9]+", sentence))
        overlap = len(tokens & point_tokens)
        if overlap > best_overlap:
            best_overlap = overlap
            best_sentence = sentence
    return best_sentence[:max_len] + ("…" if len(best_sentence) > max_len else "")


def _format_list(items: list[str], limit: int = 3, max_len: int = 70) -> str:
    if not items:
        return "无"
    parts = []
    for item in items[:limit]:
        text = str(item).strip()
        if len(text) > max_len:
            text = text[:max_len] + "…"
        parts.append(text)
    return "；".join(parts)


def _compose_evidence(
    *,
    raw_evidence: str,
    answer: str,
    reference_points: list[str],
    hit_points: list[str],
    miss_points: list[str],
    chunk_ids: list[int],
    rule_note: str | None = None,
) -> str:
    quote = _select_excerpt(answer, reference_points)
    chunk_text = "、".join(str(chunk_id) for chunk_id in chunk_ids) if chunk_ids else "无"
    suffix = (
        f"命中参考要点：{_format_list(hit_points)}；未覆盖要点：{_format_list(miss_points, limit=2)}；"
        f"检索片段编号：{chunk_text}。"
    )
    prefix = f"回答原句：“{quote}”。"
    core = (raw_evidence or "").strip()
    if len(core) > 900:
        core = core[:900] + "…"
    if core:
        body = f"{core} {prefix}{suffix}"
    else:
        body = f"{prefix}{suffix}"
    if rule_note:
        body = f"{body} 规则评分说明：{rule_note}"
    return body[:2000]


def _coerce_points(value: object, fallback: list[str]) -> list[str]:
    if isinstance(value, list):
        cleaned = [str(item).strip() for item in value if str(item).strip()]
        if cleaned:
            return cleaned[:8]
    return fallback


def _rule_content_score(
    dimension: str,
    answer: str,
    reference_points: list[str],
) -> tuple[float, list[str], list[str], str, int]:
    coverage = evaluate_coverage(answer, reference_points)
    cov = coverage.coverage / 100.0
    answer_clean = answer.strip()
    spoken_chars = len(re.findall(r"[一-鿿]|[A-Za-z0-9]+", answer_clean))
    length_factor = min(1.0, spoken_chars / 120.0)
    hit_points = coverage.hit_points
    miss_points = coverage.miss_points

    if dimension == "技术正确性":
        score = clamp_score(20.0 + 65.0 * cov + 10.0 * length_factor)
        note = (
            f"参考要点覆盖率 {coverage.coverage}%（命中 {len(hit_points)}/{len(reference_points)}），"
            f"有效字数 {spoken_chars}，据此估算技术正确性；未命中要点越多扣分越大。"
        )
    elif dimension == "知识深度":
        depth_hits = sum(1 for keyword in DEPTH_KEYWORDS if keyword in answer_clean)
        depth_bonus = min(12.0, depth_hits * 1.5)
        score = clamp_score(15.0 + 55.0 * cov + 15.0 * length_factor + depth_bonus)
        note = (
            f"要点覆盖率 {coverage.coverage}%，有效字数 {spoken_chars}，命中深度信号词 {depth_hits} 个"
            f"（原理/边界/权衡/场景等），据此估算知识深度。"
        )
    elif dimension == "逻辑严谨性":
        structure_hits = sum(1 for keyword in STRUCTURE_KEYWORDS if keyword in answer_clean)
        sentence_count = len([part for part in re.split(r"[。！？；;.!?\n]+", answer_clean) if part.strip()])
        structure_bonus = min(20.0, structure_hits * 2.5)
        sentence_bonus = min(10.0, sentence_count * 1.5)
        score = clamp_score(30.0 + 25.0 * cov + structure_bonus + 15.0 * length_factor + sentence_bonus)
        note = (
            f"要点覆盖率 {coverage.coverage}%，结构信号词 {structure_hits} 个，句子数 {sentence_count}，"
            "据此估算逻辑严谨性。"
        )
    else:
        role_hits = sum(1 for keyword in ROLE_KEYWORDS if keyword in answer_clean)
        role_bonus = min(20.0, role_hits * 2.5)
        score = clamp_score(25.0 + 40.0 * cov + role_bonus + 10.0 * length_factor)
        note = (
            f"要点覆盖率 {coverage.coverage}%，岗位/项目信号词 {role_hits} 个，有效字数 {spoken_chars}，"
            "据此估算岗位匹配度。"
        )

    return score, hit_points, miss_points, note, coverage.coverage


def _normalize_for_match(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z一-鿿]+", "", text or "").lower()


def _extract_quoted_fragments(evidence: str) -> list[str]:
    fragments: list[str] = []
    patterns = (
        r"[“\"]([^”\"]{4,})[”\"]",
        r"[「『]([^」』]{4,})[」』]",
        r"[‘']([^’']{4,})[’']",
    )
    for pattern in patterns:
        fragments.extend(re.findall(pattern, evidence or ""))
    return [item.strip() for item in fragments if item.strip()]


def _validate_llm_payload(
    data: dict, answer: str, reference_points: list[str], heuristic_hits: list[str], heuristic_misses: list[str]
) -> tuple[float, str, list[str], list[str]]:
    raw_score = data.get("score")
    if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
        raise LLMError("评分结果缺少有效 score")
    raw_evidence = str(data.get("evidence") or "").strip()
    if not raw_evidence:
        raise LLMError("评分结果缺少 evidence")
    hit_points = _coerce_points(data.get("hit_points"), heuristic_hits)
    miss_points = _coerce_points(data.get("miss_points"), heuristic_misses)
    normalized_answer = _normalize_for_match(answer)
    fragments = _extract_quoted_fragments(raw_evidence)
    if any(
        len(_normalize_for_match(fragment)) >= 4
        and _normalize_for_match(fragment) in normalized_answer
        for fragment in fragments
    ):
        return clamp_score(float(raw_score)), raw_evidence, hit_points, miss_points
    # 容错：evidence 未加引号但逐字包含回答片段（归一化后任意 8 字窗口命中）
    normalized_evidence = _normalize_for_match(raw_evidence)
    window = 8
    if len(normalized_answer) >= window and any(
        normalized_answer[i : i + window] in normalized_evidence
        for i in range(len(normalized_answer) - window + 1)
    ):
        return clamp_score(float(raw_score)), raw_evidence, hit_points, miss_points
    if not fragments:
        raise LLMError("evidence 未引用回答原句（需用引号标出回答原文片段）")
    raise LLMError("evidence 引号片段不是回答原文子串")


async def score_content_dimension(
    *,
    dimension: str,
    anchors: dict,
    question_stem: str,
    question_text: str,
    answer_text: str,
    reference_points: list[str],
    retrieved_chunks: list[dict],
    is_followup: bool,
) -> DimensionScoreResult:
    rule_score, heuristic_hits, heuristic_misses, rule_note, _ = _rule_content_score(
        dimension, answer_text, reference_points
    )
    chunk_ids = [int(chunk["chunk_id"]) for chunk in retrieved_chunks]
    guide = DIMENSION_GUIDES.get(
        dimension,
        {"definition": "根据维度名称评估回答质量。", "indicators": []},
    )

    degraded_reason: str | None = None
    correctness_calibration = (
        "- 技术正确性分档校准：参考要点语义齐全且无事实错误，给 90-100 分；"
        "口语化、缺专业术语、说法不精确但语义正确，最多扣 5 分，不得低于 90 分；"
        "术语缺失与表达不精确只在知识深度维度扣分，禁止在本维度重复扣分。\n"
        "- 本维度扣分只能来自事实错误、要点语义缺失或结论错误：缺一个次要点扣 5-10 分，"
        "核心结论错误或大面积缺失才低于 70 分。给分前先核对 miss_points 是否为语义真缺失，"
        "若只是没用术语原词，必须移入 hit_points 并按 90-100 档给分。\n"
        if dimension == "技术正确性"
        else ""
    )
    if llm_client.is_configured:
        system_prompt = (
            "你是一名严谨的面试评分专家。每次只评估一道题的一个维度，不要跨题或跨维度综合。\n"
            f"评分维度：{dimension}\n"
            f"维度定义：{guide['definition']}\n"
            f"关键行为指标：{'；'.join(guide['indicators'])}\n"
            f"BARS 锚点（1/3/5 档）：1档={anchors.get('1', '')}；3档={anchors.get('3', '')}；5档={anchors.get('5', '')}\n"
            "评分要求：\n"
            "1. 分数范围 0-100，参照 BARS 锚点独立评分；回答没有依据的内容不得给高分。\n"
            "语义判断原则（口语化回答同样适用）：\n"
            "- 按语义覆盖判定：同义表达、口语化说法、举例说明只要讲清同一要点即算覆盖，"
            "不得因未使用参考要点原词或专业术语而判未覆盖。\n"
            "- 术语准确性只影响知识深度档位，不作为技术正确性的门槛；用大白话讲对原理，正确性照样给分。\n"
            f"{correctness_calibration}"
            "- 流利但内容错误、答非所问或结论与事实相反，必须低分，表达流畅不能抵消内容错误。\n"
            "- 语音转写可能有同音错字：疑似 ASR 同音/近音错字按上下文语义理解，不扣正确性，"
            "但须在 evidence 中标注“疑似ASR同音错字”。\n"
            "- 堆砌关键词/术语但无因果链与展开，逻辑严谨性与知识深度低分，不得按命中词数给分。\n"
            "2. evidence 必须用引号引用考生回答中的原文连续片段（不得改写或编造），并说明命中/未命中的参考要点或检索片段编号。\n"
            "3. 只输出 JSON，不要输出解释性前后缀，字段为："
            '{"score":0-100,"evidence":"...","hit_points":["..."],"miss_points":["..."]}'
        )
        user_payload = {
            "dimension": dimension,
            "question_stem": question_stem,
            "question_text": question_text,
            "is_followup": is_followup,
            "reference_points": reference_points,
            "candidate_answer": answer_text,
            "retrieved_snippets": [
                {
                    "chunk_id": chunk.get("chunk_id"),
                    "title": chunk.get("doc_title"),
                    "content": str(chunk.get("content") or "")[:350],
                }
                for chunk in retrieved_chunks
            ],
        }
        last_error = "llm_request_failed"
        attempts = 0
        started = time.perf_counter()
        feedback = ""
        for _attempt in range(2):
            attempts += 1
            try:
                data = await llm_client.chat_json(
                    system_prompt + feedback,
                    json.dumps(user_payload, ensure_ascii=False),
                )
                score, raw_evidence, hit_points, miss_points = _validate_llm_payload(
                    data, answer_text, reference_points, heuristic_hits, heuristic_misses
                )
                return DimensionScoreResult(
                    score=score,
                    evidence=_compose_evidence(
                        raw_evidence=raw_evidence,
                        answer=answer_text,
                        reference_points=reference_points,
                        hit_points=hit_points,
                        miss_points=miss_points,
                        chunk_ids=chunk_ids,
                    ),
                    hit_points=hit_points,
                    miss_points=miss_points,
                    model_name=llm_client.model_name,
                    prompt_version=CONTENT_PROMPT_VERSION,
                    temperature=settings.deepseek_temperature,
                    source="llm",
                    degraded_reason=None,
                    llm_attempts=attempts,
                    llm_latency_ms=round((time.perf_counter() - started) * 1000),
                    llm_error=None,
                )
            except LLMError as exc:
                last_error = str(exc)
                feedback = (
                    "\n【重试纠正】上次输出未通过校验："
                    + last_error
                    + "。请保持原评分判断不变，只修正 evidence：必须用中文引号“”逐字复制考生回答中的"
                    "一段连续原文（至少 8 个字，不得改写、缩写或拼接），再简述命中/未命中要点。"
                )
                continue
        degraded_reason = "llm_request_failed"
        llm_latency_ms = round((time.perf_counter() - started) * 1000)
        llm_error = last_error
        if last_error:
            rule_note = f"{rule_note}（模型评分失败并重试 1 次，已降级为规则评分）"
    else:
        degraded_reason = "llm_not_configured"
        attempts = 0
        llm_latency_ms = None
        llm_error = None

    return DimensionScoreResult(
        score=rule_score,
        evidence=_compose_evidence(
            raw_evidence="",
            answer=answer_text,
            reference_points=reference_points,
            hit_points=heuristic_hits,
            miss_points=heuristic_misses,
            chunk_ids=chunk_ids,
            rule_note=rule_note,
        ),
        hit_points=heuristic_hits,
        miss_points=heuristic_misses,
        model_name=RULE_CONTENT_MODEL,
        prompt_version=RULE_CONTENT_PROMPT_VERSION,
        temperature=0.0,
        source="rule_fallback",
        degraded_reason=degraded_reason,
        llm_attempts=attempts,
        llm_latency_ms=llm_latency_ms,
        llm_error=llm_error,
    )


def _as_number(features: dict, key: str) -> float | None:
    value = features.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _segment_rate_cv(features: dict) -> float | None:
    """语速稳定性变异系数：优先用 speech_features 预计算值，
    否则由 asr_segments 分段现场真算；数据不足返回 None（无数据）。"""
    cv = _as_number(features, "segment_rate_cv")
    if cv is not None:
        return max(0.0, cv)
    segments = features.get("asr_segments")
    if not isinstance(segments, list):
        return None
    rates: list[float] = []
    for segment in segments:
        if not isinstance(segment, dict):
            continue
        try:
            duration = float(segment.get("end") or 0.0) - float(segment.get("start") or 0.0)
        except (TypeError, ValueError):
            continue
        chars = len(re.findall(r"[\u4e00-\u9fff]|[A-Za-z0-9]+", str(segment.get("text") or "")))
        if duration < 0.3 or chars <= 0:
            continue
        rates.append(chars / duration * 60.0)
    if len(rates) < 2:
        return None
    mean = sum(rates) / len(rates)
    if mean <= 0:
        return None
    variance = sum((rate - mean) ** 2 for rate in rates) / len(rates)
    return variance ** 0.5 / mean


def _no_data_result(dimension: str, evidence: str, reason: str) -> DimensionScoreResult:
    return DimensionScoreResult(
        score=None,
        evidence=evidence,
        hit_points=[],
        miss_points=[],
        model_name=EXPRESSION_MODEL,
        prompt_version=EXPRESSION_PROMPT_VERSION,
        temperature=0.0,
        source="rule_expression",
        degraded_reason=reason,
    )


def score_expression_dimension(dimension: str, features: dict) -> DimensionScoreResult:
    cpm = _as_number(features, "speech_rate_cpm")
    confidence = _as_number(features, "asr_confidence")
    filler_ratio_raw = _as_number(features, "filler_ratio")
    filler_ratio = max(0.0, filler_ratio_raw or 0.0)
    filler_count = int(_as_number(features, "filler_count") or 0)
    filler_words = features.get("filler_words") or {}
    pause_count_raw = _as_number(features, "pause_count")
    pause_count = int(pause_count_raw or 0)
    silence_ratio_raw = _as_number(features, "silence_ratio")
    silence_ratio = max(0.0, min(1.0, silence_ratio_raw or 0.0))
    duration = _as_number(features, "duration_sec")

    if dimension == "语速":
        if cpm is None:
            # 缺失语速特征：返回无数据标记，绝不硬编码中性分冒充实测
            return _no_data_result(
                dimension,
                "原始特征：语速缺失（无语音时长/转写字数可算），语速维度无数据，不计分。",
                "missing_speech_rate",
            )
        if cpm < 120:
            score = clamp_score(max(20.0, 100.0 - (120.0 - cpm) * 0.75))
            note = "低于参考区间，语速偏慢"
        elif cpm > 220:
            score = clamp_score(max(20.0, 100.0 - (cpm - 220.0) * 0.5))
            note = "高于参考区间，语速偏快"
        else:
            score = 100.0
            note = "处于参考区间"
        evidence = (
            f"原始特征：语速 {cpm:.1f} 字/分钟（参考区间 120–220），"
            f"回答时长 {f'{duration:.1f}' if duration is not None else '—'} 秒；"
            f"{note}，映射为语速维度 {score:.1f} 分。"
        )
    elif dimension == "清晰度":
        if confidence is None and filler_ratio_raw is None:
            return _no_data_result(
                dimension,
                "原始特征：ASR 置信度与填充词比例均缺失，清晰度维度无数据，不计分。",
                "missing_clarity_features",
            )
        components: list[tuple[float, float]] = []  # (权重, 0-100 分)
        notes: list[str] = []
        if confidence is not None:
            components.append((0.65, 100.0 * max(0.0, min(1.0, confidence))))
            notes.append(f"ASR 置信度 {confidence * 100:.1f}%")
        else:
            notes.append("ASR 置信度缺失，该分量不计入（权重重归一）")
        if filler_ratio_raw is not None:
            fluency = max(0.0, 1.0 - min(1.0, filler_ratio * 6.0))
            components.append((0.35, 100.0 * fluency))
            words_text = "、".join(f"{key}×{value}" for key, value in filler_words.items()) or "无"
            notes.append(f"填充词 {filler_count} 次（比例 {filler_ratio * 100:.1f}%，命中词：{words_text}）")
        total_weight = sum(weight for weight, _ in components)
        score = clamp_score(sum(weight * value for weight, value in components) / total_weight)
        evidence = (
            "原始特征：" + "；".join(notes)
            + f"；按置信度 65% 与低填充流畅度 35%（缺失分量重归一）映射为清晰度维度 {score:.1f} 分。"
        )
    else:
        # 自信度真算（行为指标推断，非心理测量）：四分量加权，缺失分量剔除并重归一，
        # 不设硬编码上限（如旧版 95 起扣），满分须各分量同时达标。
        components = []
        notes = []
        if pause_count_raw is not None and duration and duration > 0:
            pauses_per_min = pause_count / (duration / 60.0)
            # 每分钟停顿 <=2 次不扣分，超出后每多 1 次/分钟扣 8 分
            pause_score = max(0.0, 100.0 - max(0.0, pauses_per_min - 2.0) * 8.0)
            components.append((0.30, pause_score))
            notes.append(f"停顿 {pause_count} 次（{pauses_per_min:.1f} 次/分钟，分量 {pause_score:.1f}）")
        if silence_ratio_raw is not None:
            silence_score = max(0.0, 100.0 - silence_ratio * 160.0)
            components.append((0.25, silence_score))
            notes.append(f"静默率 {silence_ratio * 100:.1f}%（分量 {silence_score:.1f}）")
        if filler_ratio_raw is not None:
            filler_score = 100.0 * max(0.0, 1.0 - min(1.0, filler_ratio * 8.0))
            components.append((0.20, filler_score))
            notes.append(f"填充词比例 {filler_ratio * 100:.1f}%（分量 {filler_score:.1f}）")
        cv = _segment_rate_cv(features)
        if cv is not None:
            # 分段语速变异系数：0 为极稳，>=1 视为极不稳定
            stability_score = 100.0 * max(0.0, 1.0 - min(1.0, cv))
            components.append((0.25, stability_score))
            notes.append(f"分段语速变异系数 {cv:.2f}（稳定性分量 {stability_score:.1f}）")
        else:
            notes.append("无 ASR 分段数据，语速稳定性分量不计入（权重重归一）")
        if not components:
            return _no_data_result(
                dimension,
                "原始特征：停顿/静默/填充词/分段语速均缺失，自信度维度无数据，不计分。",
                "missing_confidence_features",
            )
        total_weight = sum(weight for weight, _ in components)
        score = clamp_score(sum(weight * value for weight, value in components) / total_weight)
        evidence = (
            "原始特征：" + "；".join(notes)
            + "；按停顿率 30%、静默率 25%、填充词 20%、语速稳定性 25% 加权"
            f"（缺失分量重归一）映射为自信度维度 {score:.1f} 分。"
            "声明：自信度为行为指标推断，非心理测量。"
        )

    return DimensionScoreResult(
        score=clamp_score(score),
        evidence=evidence,
        hit_points=[],
        miss_points=[],
        model_name=EXPRESSION_MODEL,
        prompt_version=EXPRESSION_PROMPT_VERSION,
        temperature=0.0,
        source="rule_expression",
        degraded_reason=None,
    )
