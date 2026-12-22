import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.evaluation import ReportOut

CONTENT_ORDER = ("技术正确性", "知识深度", "逻辑严谨性", "岗位匹配度")
EXPRESSION_ORDER = ("语速", "清晰度", "自信度")
FONT_NAME = "STSong-Light"
_font_registered = False


def _ensure_font() -> None:
    global _font_registered
    if not _font_registered:
        pdfmetrics.registerFont(UnicodeCIDFont(FONT_NAME))
        _font_registered = True


def _feedback_generation_text(report: ReportOut) -> str:
    if report.feedback_generation_method == "llm":
        return (
            f"反馈生成方式：模型生成（{report.feedback_model or '—'}"
            f" / {report.feedback_prompt_version or '—'}），基于逐题证据与要点命中生成。"
        )
    reason = report.feedback_degraded_reason
    if reason == "llm_not_configured":
        detail = "未配置 DeepSeek API Key，使用模板生成"
    elif reason == "llm_request_failed":
        detail = "模型生成失败并重试 1 次后降级为模板生成"
    elif reason == "legacy_template":
        detail = "历史报告，未记录生成方式，按模板生成"
    else:
        detail = "模板生成"
    return f"反馈生成方式：模板生成（{detail}）。"


def _peer_text(report: ReportOut) -> str:
    peer = report.peer_avg_snapshot or {}
    sample_size = int(peer.get("sample_size") or 0)
    if sample_size <= 0:
        return "暂无同岗位已完成评估样本（样本数 0），本次不做均值对比。"
    parts = [f"样本数 {sample_size}"]
    if peer.get("total_score") is not None:
        parts.append(f"总分均值 {peer['total_score']:.1f}")
    if peer.get("content_score") is not None:
        parts.append(f"内容均值 {peer['content_score']:.1f}")
    if peer.get("expression_score") is not None:
        parts.append(f"表达均值 {peer['expression_score']:.1f}")
    return "同岗位已评估样本：" + "，".join(parts) + "（快照于本次评估时生成）。"


def _dimension_percentages(report: ReportOut) -> dict[str, float]:
    scores = report.dimension_scores or {}
    weights = scores.get("weights") or {}
    total_weight = 0.0
    for dimension in (*CONTENT_ORDER, *EXPRESSION_ORDER):
        if dimension in EXPRESSION_ORDER:
            if not scores.get("expression_available"):
                continue
        total_weight += float(weights.get(dimension, 0.0))
    percentages: dict[str, float] = {}
    for dimension in (*CONTENT_ORDER, *EXPRESSION_ORDER):
        value = float(weights.get(dimension, 0.0))
        percentages[dimension] = round(value / total_weight * 100, 1) if total_weight > 0 else 0.0
    return percentages


def render_markdown(report: ReportOut) -> str:
    scores = report.dimension_scores or {}
    content = scores.get("content") or {}
    expression = scores.get("expression") or {}
    weights = scores.get("weights") or {}
    expression_available = bool(scores.get("expression_available"))
    percentages = _dimension_percentages(report)

    lines: list[str] = []
    lines.append(f"# 模拟面试评估报告（第 {report.session_id} 场）")
    lines.append("")
    lines.append("## 一、基本信息")
    lines.append("")
    lines.append(f"- 目标岗位：{report.position_name}（{report.position_code}）")
    lines.append(f"- 面试模式：{'语音' if report.mode == 'voice' else '文字'}")
    lines.append(f"- 难度 / 面试官风格：{report.difficulty} / {report.interviewer_style}")
    lines.append(f"- 评估时间：{report.evaluated_at.isoformat() if report.evaluated_at else '—'}")
    lines.append(f"- 有效作答轮数：{scores.get('scored_turns', len(report.turns))}（其中语音轮次 {scores.get('voice_turns', 0)}，追问轮次 {scores.get('followup_turns', 0)}）")
    lines.append("")
    lines.append("## 二、综合成绩")
    lines.append("")
    lines.append(f"- 总分：**{report.total_score:.1f}**（等级：**{report.grade}**）")
    lines.append(f"- 内容得分：{float(scores.get('content_score') or 0):.1f}（4 维）")
    if expression_available:
        lines.append(f"- 表达得分：{float(scores.get('expression_score') or 0):.1f}（3 维，基于语音原始特征映射）")
        lines.append(f"- 表达说明：{scores.get('expression_note', '')}")
    else:
        lines.append("- 表达得分：无语音数据（文字作答不计算表达 3 维），总分按内容 100% 归一。")
    lines.append("")
    lines.append("## 三、维度得分与权重")
    lines.append("")
    lines.append("| 维度 | 得分 | 权重（百分比） | 归一后权重 |")
    lines.append("| --- | --- | --- | --- |")
    for dimension in CONTENT_ORDER:
        lines.append(
            f"| {dimension} | {float(content.get(dimension) or 0):.1f} | "
            f"{float(weights.get(dimension, 0)) * 100:.0f}% | {percentages[dimension]:.1f}% |"
        )
    if expression_available:
        for dimension in EXPRESSION_ORDER:
            value = expression.get(dimension)
            if value is None:
                lines.append(f"| {dimension} | 无语音数据 | {float(weights.get(dimension, 0)) * 100:.0f}% | — |")
            else:
                lines.append(
                    f"| {dimension} | {float(value):.1f} | "
                    f"{float(weights.get(dimension, 0)) * 100:.0f}% | {percentages[dimension]:.1f}% |"
                )
    else:
        for dimension in EXPRESSION_ORDER:
            lines.append(f"| {dimension} | 无语音数据 | {float(weights.get(dimension, 0)) * 100:.0f}% | — |")
    scoring = scores.get("scoring") or {}
    if scoring:
        rag_label = (
            "降级：哈希检索（非语义），未引用检索片段"
            if scoring.get("rag_semantic") is False
            else ("语义检索可用" if scoring.get("rag_available") else "语义检索不可用（仅参考要点）")
        )
        lines.append("")
        lines.append(
            f"- Embedding 模式：{scoring.get('embedding_mode', '—')}（{scoring.get('embedding_model', '—')}）；"
            f"RAG 模式：{scoring.get('rag_mode_label', '—')}；状态：{rag_label}；"
            f"相似度阈值：{scoring.get('min_similarity', '—')}；"
            f"内容评分模型：{'、'.join(scoring.get('content_models') or []) or '—'} / "
            f"{scoring.get('content_prompt_version', '—')}"
        )
    lines.append("")
    lines.append("## 四、同岗位均值对比")
    lines.append("")
    lines.append(_peer_text(report))
    peer_dims = (report.peer_avg_snapshot or {}).get("dimensions") or {}
    if peer_dims:
        lines.append("")
        lines.append("| 维度 | 本人得分 | 同岗位均值 |")
        lines.append("| --- | --- | --- |")
        for dimension in (*CONTENT_ORDER, *EXPRESSION_ORDER):
            own = content.get(dimension, expression.get(dimension))
            if own is None or dimension not in peer_dims:
                continue
            lines.append(f"| {dimension} | {float(own):.1f} | {float(peer_dims[dimension]):.1f} |")
    lines.append("")
    lines.append("## 五、亮点与不足")
    lines.append("")
    lines.append(f"- {_feedback_generation_text(report)}")
    lines.append("")
    lines.append("### 亮点")
    for item in report.highlights:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("### 不足")
    for item in report.weaknesses:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("## 六、改进建议")
    lines.append("")
    for index, item in enumerate(report.suggestions, start=1):
        lines.append(f"{index}. {item}")
    if report.degraded_events:
        lines.append("")
        lines.append("## 七、降级与数据说明")
        lines.append("")
        for event in report.degraded_events:
            lines.append(f"- [{event.stage}/{event.reason}] {event.message}")
    lines.append("")
    lines.append("## 逐题评分与依据")
    lines.append("")
    for turn in report.turns:
        tag = "追问" if turn.is_followup else "主问题"
        lines.append(
            f"### 第 {turn.turn_index + 1} 轮 · 第 {turn.question_index + 1} 题（{tag}）"
        )
        lines.append("")
        lines.append(f"- 问题：{turn.question_text}")
        lines.append(f"- 回答：{turn.answer_text or '（未作答）'}")
        meta = [f"内容小计 {turn.content_score:.1f}"]
        if turn.expression_score is not None:
            meta.append(f"表达小计 {turn.expression_score:.1f}")
        if turn.duration_sec is not None:
            meta.append(f"作答时长 {turn.duration_sec} 秒")
        if turn.is_timeout:
            meta.append("超时")
        if not turn.has_audio:
            meta.append("无语音数据")
        lines.append(f"- 概况：{'；'.join(meta)}")
        if turn.speech_features:
            features = turn.speech_features
            feature_parts = []
            for key, label in (
                ("speech_rate_cpm", "语速(字/分)"),
                ("pause_count", "停顿次数"),
                ("silence_ratio", "静默率"),
                ("filler_count", "填充词次数"),
                ("filler_ratio", "填充词比例"),
                ("asr_confidence", "ASR 置信度"),
                ("duration_sec", "语音时长(秒)"),
            ):
                if key in features and features[key] is not None:
                    feature_parts.append(f"{label} {features[key]}")
            if feature_parts:
                lines.append(f"- 语音原始特征：{'；'.join(feature_parts)}")
        lines.append("")
        lines.append("| 维度 | 得分 | 评分依据 | 模型 / 提示词版本 / 温度 |")
        lines.append("| --- | --- | --- | --- |")
        for evaluation in turn.evaluations:
            evidence = evaluation.evidence.replace("|", "\\|").replace("\n", " ")
            lines.append(
                f"| {evaluation.dimension} | {evaluation.score:.1f} | {evidence} | "
                f"{evaluation.model_name} / {evaluation.prompt_version} / {evaluation.temperature} |"
            )
        lines.append("")

    lines.append("---")
    lines.append("说明：内容维度由评分引擎逐题单维独立评分，证据引用回答原句并附参考要点与检索片段编号；表达维度由语音原始特征按固定规则映射，其中“自信度”为行为指标推断，非心理测量。")
    lines.append("")
    return "\n".join(lines)


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), style)


def render_pdf(report: ReportOut) -> bytes:
    _ensure_font()
    scores = report.dimension_scores or {}
    content = scores.get("content") or {}
    expression = scores.get("expression") or {}
    weights = scores.get("weights") or {}
    expression_available = bool(scores.get("expression_available"))
    percentages = _dimension_percentages(report)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle", parent=styles["Title"], fontName=FONT_NAME, fontSize=18, leading=24
    )
    heading_style = ParagraphStyle(
        "ReportHeading", parent=styles["Heading2"], fontName=FONT_NAME, fontSize=12, leading=18,
        spaceBefore=8, spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "ReportBody", parent=styles["BodyText"], fontName=FONT_NAME, fontSize=9.5, leading=14
    )
    small_style = ParagraphStyle(
        "ReportSmall", parent=styles["BodyText"], fontName=FONT_NAME, fontSize=8, leading=11
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"模拟面试评估报告-{report.session_id}",
    )
    story: list = []
    story.append(_p(f"模拟面试评估报告（第 {report.session_id} 场）", title_style))
    story.append(Spacer(1, 4 * mm))

    story.append(_p("一、基本信息", heading_style))
    story.append(
        _p(
            f"目标岗位：{report.position_name}（{report.position_code}）\n"
            f"面试模式：{'语音' if report.mode == 'voice' else '文字'}　难度：{report.difficulty}　"
            f"面试官风格：{report.interviewer_style}\n"
            f"评估时间：{report.evaluated_at.isoformat() if report.evaluated_at else '—'}　"
            f"有效作答轮数：{scores.get('scored_turns', len(report.turns))}"
            f"（语音轮次 {scores.get('voice_turns', 0)}，追问轮次 {scores.get('followup_turns', 0)}）",
            body_style,
        )
    )

    story.append(_p("二、综合成绩", heading_style))
    summary_lines = [
        f"总分：{report.total_score:.1f}　等级：{report.grade}",
        f"内容得分：{float(scores.get('content_score') or 0):.1f}（4 维：技术正确性、知识深度、逻辑严谨性、岗位匹配度）",
    ]
    if expression_available:
        summary_lines.append(
            f"表达得分：{float(scores.get('expression_score') or 0):.1f}（3 维：语速、清晰度、自信度，基于语音原始特征映射）"
        )
        summary_lines.append(f"表达说明：{scores.get('expression_note', '')}")
    else:
        summary_lines.append("表达得分：无语音数据（文字作答不计算表达 3 维），总分按内容 100% 归一。")
    story.append(_p("\n".join(summary_lines), body_style))

    story.append(_p("三、维度得分与权重", heading_style))
    table_rows = [[
        _p("维度", small_style), _p("得分", small_style), _p("权重", small_style), _p("归一后权重", small_style)
    ]]
    for dimension in CONTENT_ORDER:
        table_rows.append([
            _p(dimension, small_style),
            _p(f"{float(content.get(dimension, 0)):.1f}", small_style),
            _p(f"{float(weights.get(dimension, 0)) * 100:.0f}%", small_style),
            _p(f"{percentages[dimension]:.1f}%", small_style),
        ])
    for dimension in EXPRESSION_ORDER:
        if expression_available:
            table_rows.append([
                _p(dimension, small_style),
                _p(f"{float(expression.get(dimension, 0)):.1f}", small_style),
                _p(f"{float(weights.get(dimension, 0)) * 100:.0f}%", small_style),
                _p(f"{percentages[dimension]:.1f}%", small_style),
            ])
        else:
            table_rows.append([
                _p(dimension, small_style),
                _p("无语音数据", small_style),
                _p(f"{float(weights.get(dimension, 0)) * 100:.0f}%", small_style),
                _p("—", small_style),
            ])
    dimension_table = Table(table_rows, colWidths=[38 * mm, 32 * mm, 28 * mm, 32 * mm], repeatRows=1)
    dimension_table.setStyle(
        TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), FONT_NAME),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2F7")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])
    )
    story.append(dimension_table)
    scoring = scores.get("scoring") or {}
    if scoring:
        rag_label = (
            "降级：哈希检索（非语义），未引用检索片段"
            if scoring.get("rag_semantic") is False
            else ("语义检索可用" if scoring.get("rag_available") else "语义检索不可用（仅参考要点）")
        )
        story.append(
            _p(
                f"Embedding 模式：{scoring.get('embedding_mode', '—')}（{scoring.get('embedding_model', '—')}）；"
                f"RAG 模式：{scoring.get('rag_mode_label', '—')}；状态：{rag_label}；"
                f"相似度阈值：{scoring.get('min_similarity', '—')}；"
                f"内容评分模型：{'、'.join(scoring.get('content_models') or []) or '—'} / "
                f"{scoring.get('content_prompt_version', '—')}",
                small_style,
            )
        )

    story.append(_p("四、同岗位均值对比", heading_style))
    story.append(_p(_peer_text(report), body_style))
    peer_dims = (report.peer_avg_snapshot or {}).get("dimensions") or {}
    if peer_dims:
        peer_rows = [[_p("维度", small_style), _p("本人得分", small_style), _p("同岗位均值", small_style)]]
        for dimension in (*CONTENT_ORDER, *EXPRESSION_ORDER):
            own = content.get(dimension, expression.get(dimension))
            if own is None or dimension not in peer_dims:
                continue
            peer_rows.append([
                _p(dimension, small_style),
                _p(f"{float(own):.1f}", small_style),
                _p(f"{float(peer_dims[dimension]):.1f}", small_style),
            ])
        peer_table = Table(peer_rows, colWidths=[45 * mm, 40 * mm, 40 * mm], repeatRows=1)
        peer_table.setStyle(
            TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), FONT_NAME),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2F7")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ])
        )
        story.append(peer_table)

    story.append(_p("五、亮点与不足", heading_style))
    story.append(_p(_feedback_generation_text(report), small_style))
    highlight_text = "亮点：\n" + "\n".join(f"· {item}" for item in report.highlights)
    weakness_text = "不足：\n" + "\n".join(f"· {item}" for item in report.weaknesses)
    story.append(_p(highlight_text, body_style))
    story.append(Spacer(1, 2 * mm))
    story.append(_p(weakness_text, body_style))

    story.append(_p("六、改进建议", heading_style))
    story.append(_p("\n".join(f"{index}. {item}" for index, item in enumerate(report.suggestions, start=1)), body_style))

    if report.degraded_events:
        story.append(_p("七、降级与数据说明", heading_style))
        story.append(
            _p(
                "\n".join(f"· [{event.stage}/{event.reason}] {event.message}" for event in report.degraded_events),
                body_style,
            )
        )

    story.append(_p("逐题评分与依据", heading_style))
    for turn in report.turns:
        tag = "追问" if turn.is_followup else "主问题"
        story.append(
            _p(
                f"第 {turn.turn_index + 1} 轮 · 第 {turn.question_index + 1} 题（{tag}）",
                ParagraphStyle("TurnHeading", parent=body_style, fontSize=10, leading=14, spaceBefore=6, spaceAfter=2, textColor=colors.HexColor("#1E3A5F")),
            )
        )
        meta = [f"内容小计 {turn.content_score:.1f}"]
        if turn.expression_score is not None:
            meta.append(f"表达小计 {turn.expression_score:.1f}")
        if turn.duration_sec is not None:
            meta.append(f"作答时长 {turn.duration_sec} 秒")
        if turn.is_timeout:
            meta.append("超时")
        if not turn.has_audio:
            meta.append("无语音数据")
        story.append(_p(f"问题：{turn.question_text}", body_style))
        story.append(_p(f"回答：{turn.answer_text or '（未作答）'}", body_style))
        story.append(_p(f"概况：{'；'.join(meta)}", small_style))
        turn_rows = [[
            _p("维度", small_style), _p("得分", small_style), _p("评分依据（含回答原句）", small_style), _p("模型/版本/温度", small_style)
        ]]
        for evaluation in turn.evaluations:
            turn_rows.append([
                _p(evaluation.dimension, small_style),
                _p(f"{evaluation.score:.1f}", small_style),
                _p(evaluation.evidence, small_style),
                _p(
                    f"{evaluation.model_name}\n{evaluation.prompt_version}\nT={evaluation.temperature}",
                    small_style,
                ),
            ])
        turn_table = Table(
            turn_rows, colWidths=[20 * mm, 13 * mm, 112 * mm, 33 * mm], repeatRows=1
        )
        turn_table.setStyle(
            TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), FONT_NAME),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F3F5F8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ])
        )
        story.append(turn_table)

    story.append(Spacer(1, 4 * mm))
    story.append(
        _p(
            "说明：内容维度由评分引擎逐题单维独立评分，证据引用回答原句并附参考要点与检索片段编号；"
            "表达维度由语音原始特征按固定规则映射，其中“自信度”为行为指标推断，非心理测量。",
            small_style,
        )
    )

    def _footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont(FONT_NAME, 8)
        canvas.drawString(16 * mm, 10 * mm, "大学生模拟面试智能评估与闭环反馈系统 · 评估报告")
        canvas.drawRightString(A4[0] - 16 * mm, 10 * mm, f"第 {doc_obj.page} 页")
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()
