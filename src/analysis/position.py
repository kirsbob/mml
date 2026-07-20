from __future__ import annotations

from decimal import Decimal
from typing import Any


def analyze_portfolio_positions(
    total_value: float,
    positions: list[dict[str, Any]],
    target_allocations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """仓位分析：计算持仓集中度、偏离度、分散性等指标。"""
    n = len(positions)
    if n == 0:
        return {
            "position_count": 0,
            "concentration_pct": 0.0,
            "herfindahl_index": 0.0,
            "max_single_weight": 0.0,
            "min_single_weight": 0.0,
            "deviations": [],
            "analysis": "无持仓数据",
        }

    weights: list[float] = []
    deviations: list[dict[str, Any]] = []

    for p in positions:
        val = p.get("current_value", 0) or 0
        w = (val / total_value * 100) if total_value > 0 else 0
        weights.append(w)

        fid = p.get("fund_id")
        target_pct = None
        if target_allocations:
            for t in target_allocations:
                if t.get("fund_id") == fid:
                    target_pct = t.get("target_pct")
                    break
        dev = w - (float(target_pct) * 100 if target_pct is not None else 0) if target_pct is not None else None
        deviations.append({
            "fund_id": fid,
            "fund_code": p.get("fund_code", ""),
            "fund_name": p.get("fund_name", ""),
            "weight_pct": round(w, 2),
            "target_pct": round(float(target_pct) * 100, 2) if target_pct is not None else None,
            "deviation_pct": round(dev, 2) if dev is not None else None,
            "value": p.get("current_value", 0),
        })

    max_w = max(weights) if weights else 0
    min_w = min(weights) if weights else 0
    # Herfindahl-Hirschman Index (sum of squared weights)
    hhi = sum(w ** 2 for w in weights) / (10000 / n) if n > 0 else 0  # normalized

    if max_w >= 40:
        concentration = "高集中度"
    elif max_w >= 20:
        concentration = "中等集中度"
    else:
        concentration = "分散"

    analysis_parts: list[str] = []
    analysis_parts.append(f"持仓 {n} 只基金，最大仓位 {max_w:.1f}%，最小仓位 {min_w:.1f}%。")
    analysis_parts.append(f"持仓{concentration}。")

    has_dev = [d for d in deviations if d.get("deviation_pct") is not None and abs(d.get("deviation_pct", 0)) > 5]
    if has_dev:
        dev_list = ", ".join(f"{d['fund_name'] or d['fund_code']} {d['deviation_pct']:+.1f}%" for d in has_dev[:3])
        analysis_parts.append(f"偏离较大的基金：{dev_list}")

    if not target_allocations:
        analysis_parts.append("未设定目标配置，无法计算配置偏离度。")

    return {
        "position_count": n,
        "concentration": concentration,
        "concentration_pct": round(max_w, 2),
        "herfindahl_index": round(hhi, 4),
        "max_single_weight": round(max_w, 2),
        "min_single_weight": round(min_w, 2),
        "deviations": deviations[:10],
        "analysis": " ".join(analysis_parts),
    }
