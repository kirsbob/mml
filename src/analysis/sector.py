from __future__ import annotations

from typing import Any

from src.analysis.base import AnalysisPeriod, Analyzer, AnalyzerResult, FundNavSlice, _decimal

# Rough sector keywords → sector name mapping
SECTOR_KEYWORDS: dict[str, str] = {
    "稀土": "有色金属",
    "稀土产业": "有色金属",
    "新能源": "新能源",
    "光伏": "新能源",
    "创新药": "医药生物",
    "医药": "医药生物",
    "医疗": "医药生物",
    "生物": "医药生物",
    "消费": "消费",
    "白酒": "消费",
    "食品": "消费",
    "科技": "科技",
    "人工智能": "科技",
    "AI": "科技",
    "半导体": "电子",
    "芯片": "电子",
    "电子": "电子",
    "通信": "通信",
    "5G": "通信",
    "互联": "互联网",
    "互联网": "互联网",
    "游戏": "传媒",
    "动漫": "传媒",
    "传媒": "传媒",
    "房地产": "房地产",
    "地产": "房地产",
    "证券": "金融",
    "银行": "金融",
    "保险": "金融",
    "金融": "金融",
    "军工": "国防军工",
    "黄金": "黄金",
    "原油": "能源",
    "煤炭": "能源",
    "能源": "能源",
    "农业": "农业",
    "环保": "环保",
    "机器": "机械设备",
    "机械": "机械设备",
    "基建": "建筑",
    "交通": "交通运输",
    "物流": "交通运输",
    "港股": "港股",
    "恒生": "港股",
    "QDII": "海外",
    "纳斯达克": "海外科技",
    "标普": "海外",
    "美": "美国",
    "红利": "红利策略",
    "红利低波": "红利策略",
    "沪深300": "宽基",
    "中证500": "宽基",
    "中证": "宽基",
    "上证": "宽基",
    "创业板": "宽基",
    "科创": "宽基",
    "指数": "宽基",
}

SECTOR_DEFAULT = "其他"


class SectorAnalyzer(Analyzer):
    """Analyzes fund sector exposure based on fund name keywords."""

    name = "sector"

    async def analyze(self, nav_slice: FundNavSlice, period: AnalysisPeriod) -> AnalyzerResult:
        metrics: dict[str, Any] = {}
        name = nav_slice.fund_name or ""
        detected = self._detect_sectors(name)
        metrics["primary_sector"] = detected[0] if detected else SECTOR_DEFAULT
        metrics["all_sectors"] = detected
        metrics["sector_count"] = len(detected)
        return AnalyzerResult(
            fund_id=nav_slice.fund_id,
            fund_code=nav_slice.fund_code,
            period=period,
            metrics=metrics,
        )

    @staticmethod
    def _detect_sectors(name: str) -> list[str]:
        hits: list[tuple[int, str]] = []
        for kw, sector in SECTOR_KEYWORDS.items():
            if kw in name:
                hits.append((name.index(kw), sector))
        hits.sort(key=lambda x: x[0])
        seen: list[str] = []
        for _, s in hits:
            if s not in seen:
                seen.append(s)
        return seen if seen else [SECTOR_DEFAULT]
