from __future__ import annotations

import json
import logging
from typing import Any

from src.llm.base import LLMProvider

logger = logging.getLogger(__name__)

# Generic phrases that suggest the summary lacks specific data
_GENERIC_PATTERNS = [
    "温和复苏", "通胀影响", "市场波动", "经济承压", "情绪回暖",
    "震荡上行", "震荡下行", "结构性行情", "稳中向好", "风险可控",
    "总体平稳", "存在不确定性", "需关注风险", "长期看好", "谨慎乐观",
    "建议继续持有", "保持当前策略", "各项指标正常",
]


def _validate_summary_quality(
    summary: str,
    portfolio_summary: dict[str, Any],
    positions: list[dict[str, Any]],
    news_items: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Validate that the AI summary contains specific data references.
    
    Returns {"passed": bool, "reason": str, "text": str}
    """
    text = summary.strip()
    if not text:
        return {"passed": False, "reason": "empty", "text": text}

    # Check 1: contains specific numbers (涨跌幅、数值)
    import re
    has_percentage = bool(re.search(r'-?\d+\.?\d*%', text))
    has_fund_code = bool(re.search(r'\d{6}', text))

    # Check 2: does not consist entirely of generic phrases
    generic_count = sum(1 for p in _GENERIC_PATTERNS if p in text)
    total_sentences = len([s for s in text.split("。") if s.strip()])
    generic_ratio = generic_count / max(total_sentences, 1)

    # Check 3: connected to news (if news items provided)
    connected_to_news = False
    if news_items:
        for n in news_items:
            title = n.get("title", "")[:20]
            if title and title in text:
                connected_to_news = True
                break

    # Decision
    if has_percentage and has_fund_code:
        return {"passed": True, "reason": "contains specific numbers and fund codes", "text": text}

    if has_percentage and generic_ratio < 0.5:
        return {"passed": True, "reason": "contains specific percentages", "text": text}

    if connected_to_news and has_percentage:
        return {"passed": True, "reason": "connected to news with numbers", "text": text}

    if generic_ratio > 0.6:
        return {"passed": False, "reason": f"too many generic phrases ({generic_count}/{total_sentences})", "text": text}

    if not has_percentage and not has_fund_code:
        return {"passed": False, "reason": "no specific numbers or fund codes found", "text": text}

    return {"passed": True, "reason": "acceptable quality", "text": text}


SYSTEM_PROMPT = (
    "你是 FundPilot AI 的投资分析助手。根据用户持仓、市场状态、风控告警、再平衡建议，以及今日新闻公告，"
    "用简洁中文给出综合判断。输出包含：1) 市场研判（2-3句，参考新闻公告信息）；2) 持仓点评（指出风险和亮点）；"
    "3) 操作建议（是否调仓、关注什么）。"
    "可以参考新闻公告内容，但禁止原文摘抄，需自主总结对持仓的影响。"
    "不要给出具体买卖代码，只给出方向性建议。总计不超过 400 字。\n\n"
    "【输出质量强制规则】\n"
    "1. 每句话必须引用当次分析实际拿到的具体数字（如涨跌幅、新闻标题关键词、宏观指标数值、基金代码等）\n"
    "2. 禁止使用'温和复苏''通胀影响''市场波动''经济承压'等任何时候都成立的通用套话而不附带具体数字\n"
    "3. 示例合格句子：'今日组合收益+0.35%，其中基金001186受医药板块利好上涨1.2%'（挂钩了涨跌幅和基金代码）\n"
    "4. 示例不合格句子：'市场情绪回暖，建议继续持有'（没有具体数字，无法复核）\n"
    "5. 如果无法引用具体数字，至少引用新闻标题的关键信息\n"
    "6. 每条判断必须能让读者追溯到这个结论来自哪条数据"
)


class SummaryAgent:
    """LLM-based portfolio/market summary agent with graceful fallback."""

    def __init__(self, llm: LLMProvider | None = None) -> None:
        self._llm = llm

    async def summarize(
        self,
        portfolio_name: str,
        summary: dict[str, Any],
        positions: list[dict[str, Any]],
        suggestions: list[dict[str, Any]],
        optimization: dict[str, Any],
        alerts: list[dict[str, Any]],
        period_label: str = "每日复盘",
        news_items: list[dict[str, str]] | None = None,
        announcement_items: list[dict[str, str]] | None = None,
    ) -> str:
        prompt = _build_prompt(
            portfolio_name, summary, positions, suggestions, optimization, alerts,
            period_label, news_items, announcement_items,
        )

        if self._llm is None:
            logger.info("LLM disabled; returning rule-based fallback summary")
            return _fallback_summary(summary, suggestions, optimization, alerts, period_label)

        max_retries = 2
        for attempt in range(max_retries):
            try:
                content = await self._llm.chat([
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ], temperature=0.4 + attempt * 0.1)
                if content and content.strip():
                    quality = _validate_summary_quality(content, summary, positions, news_items)
                    if quality["passed"]:
                        return content.strip()
                    elif attempt < max_retries - 1:
                        logger.warning("Summary quality check failed (attempt %d/%d): %s",
                                       attempt + 1, max_retries, quality.get("reason", "unknown"))
                        # Modify prompt to emphasize data requirements for retry
                        prompt += "\n\n【重要】上轮输出被判定为缺乏具体数据支撑的通用套话，请务必引用当次分析的具体数值（涨跌幅、新闻标题、指标数字、基金代码），否则无法通过审核。"
                    else:
                        logger.warning("Summary quality check failed after max retries, using fallback")
                        return quality.get("text", content.strip())
            except Exception as e:
                logger.error("LLM summary failed: %s", e)
                break

        return _fallback_summary(summary, suggestions, optimization, alerts, period_label)


def _build_prompt(
    portfolio_name: str,
    summary: dict[str, Any],
    positions: list[dict[str, Any]],
    suggestions: list[dict[str, Any]],
    optimization: dict[str, Any],
    alerts: list[dict[str, Any]],
    period_label: str,
    news_items: list[dict[str, str]] | None = None,
    announcement_items: list[dict[str, str]] | None = None,
) -> str:
    pos_brief = "; ".join(
        f"{p.get('fund_code','?')}({p.get('return_pct',0):.1f}%)" if isinstance(p.get("return_pct"), (int, float))
        else f"{p.get('fund_code','?')}"
        for p in positions
    )
    sug_brief = "; ".join(f"{s.get('title')}（{s.get('priority')}）" for s in (suggestions or []))
    alert_brief = "; ".join(f"[{a.get('severity')}] {a.get('title')}" for a in (alerts or []))
    opt_brief = (
        f"市场状态:{optimization.get('market_regime','neutral')} "
        f"建议阈值:{optimization.get('suggested_threshold','?')}"
    ) if optimization else "未生成优化"

    # News summary (limit to 800 chars)
    news_text = ""
    if news_items:
        lines = []
        for n in news_items[:6]:
            title = n.get("title", "")[:60]
            summary_text = n.get("summary", "")[:120]
            lines.append(f"- {title}: {summary_text}")
        news_text = "\n".join(lines)
        if len(news_text) > 800:
            news_text = news_text[:800] + "……"

    # Announcements summary (limit to 700 chars)
    ann_text = ""
    if announcement_items:
        lines = []
        for a in announcement_items[:4]:
            title = a.get("title", "")[:60]
            ann_text_line = a.get("announcement_type", "") or ""
            lines.append(f"- {title} ({ann_text_line})")
        ann_text = "\n".join(lines)
        if len(ann_text) > 700:
            ann_text = ann_text[:700] + "……"

    payload = {
        "组合": portfolio_name,
        "时段": period_label,
        "账户": summary,
        "持仓": positions[:12],
        "建议": suggestions,
        "优化": optimization,
        "告警": alerts[:10],
        "持仓简表": pos_brief,
        "建议简表": sug_brief,
        "告警简表": alert_brief,
        "优化简表": opt_brief,
    }
    if news_text:
        payload["今日新闻"] = news_text
    if ann_text:
        payload["今日公告"] = ann_text
    return json.dumps(payload, ensure_ascii=False, default=str)


def _fallback_summary(
    summary: dict[str, Any],
    suggestions: list[dict[str, Any]],
    optimization: dict[str, Any],
    alerts: list[dict[str, Any]],
    period_label: str,
) -> str:
    return_pct = summary.get("return_pct", 0)
    regime = optimization.get("market_regime", "neutral")
    high = [s for s in (suggestions or []) if s.get("priority") == "high"]
    medium = [s for s in (suggestions or []) if s.get("priority") == "medium"]
    parts = [f"【{period_label}】当前收益率 {return_pct:.2f}%，市场状态 {regime}。"]
    if alerts:
        parts.append(f"风控告警 {len(alerts)} 条，请关注高优先事项。")
    if high:
        parts.append("高优先建议：" + "；".join(s.get("title", "") for s in high))
    elif medium:
        parts.append("建议关注：" + "；".join(s.get("title", "") for s in medium))
    else:
        parts.append("各项指标正常，可继续保持当前策略。")
    return "\n".join(parts)