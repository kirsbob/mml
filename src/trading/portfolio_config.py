"""
FundPilot AI -- 投资组合声明式配置文件 (CONFIG-DRIVEN SINGLE SOURCE OF TRUTH)
============================================================================
禁止在业务代码中硬编码持仓。所有新增/删除/修改资产只需编辑本文件。
"""

# ── 资产类别常量 ──────────────────────────────────────────────
(
    A_SHARE_THEME,   # A 股主题/行业基金 (主板/创业板/科创板)
    A_SHARE_ETF,     # A 股场内 ETF (券商/半导体/军工/芯片)
    HK_SHARE,        # 港股通 / 港股创新药 / 恒生科技
    QDII_US,         # 美股 QDII (纳斯达克 100 / 标普 500)
    QDII_GLOBAL,     # 全球 / 欧洲 / 日本 QDII
    COMMODITY,       # 商品 (黄金 / 白银 / 原油)
    QUANT,           # 场外量化 / 指增基金
    BOND_FIXED,      # 纯债 / 一级债基
) = range(8)

ASSET_TYPE_LABELS: dict[int, str] = {
    A_SHARE_THEME:  "A股主题",
    A_SHARE_ETF:    "A股ETF",
    HK_SHARE:       "港股通",
    QDII_US:        "美股QDII",
    QDII_GLOBAL:    "全球QDII",
    COMMODITY:      "商品",
    QUANT:          "量化增强",
    BOND_FIXED:     "纯债/固收",
}

# ── 我的投资组合 ────────────────────────────────────────────────
#  字段说明:
#    code           : 基金 6 位代码
#    name           : 基金简称
#    asset_type     : 上述常量之一
#    hold_amount    : 当前持仓金额 (元)
#    cost_amount    : 成本金额 (元)
#    etf_code       : (可选) 关联的场内 ETF 或指数代码, 用于实时行情映射
#                      格式: sh510050 / sz159919 / 000688 (指数)
#    future_symbol  : (可选) 相关的期货合约代码, 用于 QDII 盘前预估
#                      格式: sys_nq (纳斯达克期指) / sys_es (标普期指) / sys_cl (WTI)
#    index_code     : (可选) 相关的指数代码, 用于量化基金 Beta 估算
#    note           : (可选) 备注
#    threshold_up   : 止盈阈值 (默认 +20%)
#    threshold_down : 止损/补仓阈值 (默认 -15%)

MY_PORTFOLIO: list[dict] = [
    {
        "code": "000043",
        "name": "嘉实美国成长股票",
        "asset_type": QDII_US,
        "hold_amount": 1368.26,
        "cost_amount": 1328.20,
        "future_symbol": "sys_nq",  # 纳斯达克期指映射
        "note": "定投",
        "threshold_up": 25,
        "threshold_down": -12,
    },
    {
        "code": "011036",
        "name": "嘉实中证稀土产业",
        "asset_type": A_SHARE_THEME,
        "hold_amount": 767.09,
        "cost_amount": 900.02,
        "etf_code": "sh516150",  # 稀土ETF
    },
    {
        "code": "025660",
        "name": "招商中国机遇股票C",
        "asset_type": A_SHARE_THEME,
        "hold_amount": 308.93,
        "cost_amount": 400.00,
        "etf_code": "sz399001",  # 深证成指映射
    },
    {
        "code": "026563",
        "name": "国泰海通制造升级",
        "asset_type": A_SHARE_THEME,
        "hold_amount": 489.79,
        "cost_amount": 599.69,
        "etf_code": "sh000688",  # 科创50映射
    },
    {
        "code": "007827",
        "name": "华润元大量化优选",
        "asset_type": QUANT,
        "hold_amount": 412.29,
        "cost_amount": 500.00,
        "index_code": "sz399101",  # 中证 1000 对标
    },
    {
        "code": "008987",
        "name": "广发上海金ETF联接C",
        "asset_type": COMMODITY,
        "hold_amount": 1397.45,
        "cost_amount": 1529.26,
        "etf_code": "sh518880",  # 易方达黄金ETF
    },
    {
        "code": "019671",
        "name": "广发港股创新药ETF",
        "asset_type": HK_SHARE,
        "hold_amount": 2890.53,
        "cost_amount": 3105.10,
        "etf_code": "sh513120",
    },
    {
        "code": "012789",
        "name": "华夏中证动漫游戏",
        "asset_type": A_SHARE_THEME,
        "hold_amount": 2161.56,
        "cost_amount": 2446.87,
        "etf_code": "sz159869",
    },
]

# ── 交易策略阈值配置 ──────────────────────────────────────────
STRATEGY_CONFIG: dict = {
    "alert_threshold_up": 3.0,    # 单日涨幅超此 % 触发高抛预警
    "alert_threshold_down": -3.0, # 单日跌幅超此 % 触发补仓预警
    "stop_loss": -20.0,           # 持有收益低于此 % 触发严格止损
    "take_profit": 25.0,          # 持有收益高于此 % 触发分批止盈
    "rebalance_trigger": 5.0,     # 行业集中度偏离触发再平衡
}
