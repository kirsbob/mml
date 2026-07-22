from __future__ import annotations

from typing import Any

from src.analysis.base import AnalysisPeriod, Analyzer, AnalyzerResult, FundNavSlice, _decimal

# 按基金代码精确映射（优先级最高）
FUND_CODE_MAP: dict[str, str] = {
    "000043": "海外成长",
    "011036": "有色",
    "025660": "消费",
    "026562": "制造",
    "007827": "量化",
    "008987": "黄金",
    "019670": "医药",
    "012768": "传媒",
}

# 回退关键词映射
SECTOR_KEYWORDS: dict[str, str] = {
    "稀土": "有色",
    "创新药": "医药",
    "医药": "医药",
    "医疗": "医药",
    "生物": "医药",
    "黄金": "黄金",
    "游戏": "传媒",
    "动漫": "传媒",
    "消费": "消费",
    "白酒": "消费",
    "量化": "量化",
    "科技": "科技",
    "人工智能": "科技",
    "半导体": "电子",
    "芯片": "电子",
    "港股": "港股",
    "恒生": "港股",
    "纳斯达克": "海外科技",
    "标普": "海外",
    "美国成长": "海外成长",
    "制造": "制造",
    "升级": "制造",
    "新能源": "新能源",
    "光伏": "新能源",
    "红利": "红利策略",
    "红利低波": "红利策略",
    "沪深300": "宽基",
    "中证": "宽基",
    "上证": "宽基",
    "创业板": "宽基",
    "科创": "宽基",
    "QDII": "海外",
}

SECTOR_DEFAULT = "其他"


ASSET_CLASS_MAP: dict[str, str] = {
    "有色": "股票",
    "消费": "股票",
    "制造": "股票",
    "量化": "股票",
    "医药": "股票",
    "传媒": "股票",
    "科技": "股票",
    "电子": "股票",
    "港股": "股票",
    "海外科技": "股票",
    "海外成长": "股票",
    "海外": "股票",
    "新能源": "股票",
    "红利策略": "股票",
    "宽基": "股票",
    "黄金": "商品",
    "能源": "商品",
    "债券": "债券",
    "货币": "现金",
    "现金": "现金",
}


class SectorAnalyzer(Analyzer):
    """Analyzes fund sector exposure based on fund code + name keywords."""

    name = "sector"

    async def analyze(self, nav_slice: FundNavSlice, period: AnalysisPeriod) -> AnalyzerResult:
        metrics: dict[str, Any] = {}
        name = nav_slice.fund_name or ""
        code = nav_slice.fund_code or ""

        sector = self._detect_sector(code, name)
        asset_class = ASSET_CLASS_MAP.get(sector, "其他")
        region = self._detect_region(code, name)
        style = self._detect_style(code, name)

        metrics["primary_sector"] = sector
        metrics["asset_class"] = asset_class
        metrics["region"] = region
        metrics["style"] = style
        metrics["all_sectors"] = [sector]
        metrics["sector_count"] = 1
        return AnalyzerResult(
            fund_id=nav_slice.fund_id,
            fund_code=nav_slice.fund_code,
            period=period,
            metrics=metrics,
        )

    @staticmethod
    def _detect_sector(code: str, name: str) -> str:
        if code in FUND_CODE_MAP:
            return FUND_CODE_MAP[code]
        for kw, sector in SECTOR_KEYWORDS.items():
            if kw in name:
                return sector
        return SECTOR_DEFAULT

    @staticmethod
    def _detect_region(code: str, name: str) -> str:
        region_keywords = [
            ("美国", "美股"), ("纳斯达克", "美股"), ("标普", "美股"),
            ("港股", "港股"), ("香港", "港股"), ("恒生", "港股"),
            ("中概", "中概"), ("海外", "海外"), ("全球", "全球"),
            ("欧洲", "欧洲"), ("德国", "欧洲"), ("日本", "日本"),
            ("越南", "新兴市场"), ("印度", "新兴市场"),
        ]
        for kw, region in region_keywords:
            if kw in name:
                return region
        # QDII funds
        if code.startswith(("1", "5")) and len(code) == 6:
            pass  # most funds, check by name
        return "A股"

    @staticmethod
    def _detect_style(code: str, name: str) -> str:
        style_keywords = [
            ("成长", "成长"), ("价值", "价值"), ("红利", "红利"),
            ("大盘", "大盘"), ("蓝筹", "大盘"), ("中小盘", "中小盘"),
            ("创业板", "成长"), ("科创板", "成长"),
            ("指数", "指数"), ("ETF", "指数"), ("联接", "指数"),
            ("量化", "量化"), ("增强", "增强"),
            ("混合", "混合"), ("灵活", "混合"),
            ("债券", "债券"), ("纯债", "债券"), ("信用债", "债券"),
            ("货币", "货币"), ("黄金", "商品"), ("原油", "商品"),
            ("医药", "行业"), ("医疗", "行业"), ("科技", "行业"),
            ("消费", "行业"), ("制造", "行业"), ("军工", "行业"),
            ("稀土", "行业"), ("新能源", "行业"), ("动漫", "行业"),
            ("游戏", "行业"), ("半导体", "行业"), ("芯片", "行业"),
        ]
        for kw, style in style_keywords:
            if kw in name:
                return style
        return "混合"
