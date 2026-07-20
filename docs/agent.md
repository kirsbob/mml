# Agent 架构文档

## 消息驱动架构

所有 Agent 通过消息通信，由 ManagerAgent 统一协调。

```
                    ┌──────────────┐
                    │  Scheduler   │
                    │    Agent     │
                    └──────┬───────┘
                           │ 触发每日/每周/每月任务
                    ┌──────▼───────┐
                    │   Manager    │
                    │    Agent     │
                    └──┬───┬───┬──┘
           ┌───────────┘   │   └───────────┐
           │               │               │
    ┌──────▼──────┐ ┌──────▼──────┐ ┌──────▼──────┐
    │   Market    │ │    News     │ │    Macro    │
    │   Agent     │ │   Agent     │ │   Agent     │
    └──────┬──────┘ └──────┬──────┘ └──────┬──────┘
           │               │               │
    ┌──────▼──────┐ ┌──────▼──────┐ ┌──────▼──────┐
    │   Policy   │ │  Sentiment  │ │    Fund     │
    │   Agent    │ │   Agent     │ │   Agent     │
    └────────────┘ └─────────────┘ └─────────────┘
           │
    ┌──────▼─────────────────────────────────────┐
    │           Strategy Agent                    │
    │    (综合各Agent结果，生成策略建议)            │
    └──────┬─────────────────────────────────────┘
           │
    ┌──────▼──────┐  ┌───────────┐  ┌───────────┐
    │   Risk     │  │ Portfolio │  │  Report   │
    │   Agent    │  │  Agent    │  │  Agent    │
    └────────────┘  └───────────┘  └───────────┘
```

## Agent 职责

| Agent | 职责 |
|-------|------|
| ManagerAgent | 任务调度、结果汇总、协调各Agent |
| MarketAgent | 大盘指数、行业表现、市场趋势 |
| NewsAgent | 金融新闻抓取、分析、情感评分 |
| MacroAgent | GDP/CPI/PMI/货币政策宏观分析 |
| FundAgent | 基金业绩、风险、持仓、经理分析 |
| ResearchAgent | AI问答、深度研究、原因解释 |
| PolicyAgent | 证监会公告、国家政策分析 |
| SentimentAgent | 市场情绪、投资者情绪指标 |
| StrategyAgent | 投资策略制定、行业轮动、资产配置 |
| RiskAgent | 风险监控、预警触发、仓位限制 |
| PortfolioAgent | 组合管理、调仓方案、优化配置 |
| ReportAgent | 日报/周报/月报自动生成 |
| LearningAgent | 历史数据学习、策略持续改进 |
| SchedulerAgent | 定时任务管理、触发分析流程 |
