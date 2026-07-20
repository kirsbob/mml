# 数据库设计文档

## ER图概览

```
users ── 1:N ── portfolios ── 1:N ── portfolio_funds
  │                │                    │
  │                │                    └── N:1 ── funds
  │                │
  │                └── 1:N ── reports
  │
  ├── 1:N ── holdings ── N:1 ── funds
  │
  └── 1:N ── risk_alerts

funds ── 1:N ── nav_history
  │
  ├── 1:N ── fund_analysis
  │
  └── 1:N ── ai_advice

market_indices ── 1:N ── market_index_history

news ── 1:N ── news_analysis

announcements (独立表)
system_logs (独立表)
risk_rules (独立表)
```

## 核心表说明

### users
用户表，支持多用户组合管理。

### funds
基金主表，覆盖场外基金、ETF、LOF、REITs。

### nav_history
净值历史，存储每日单位净值、累计净值、日收益率。

### market_indices / market_index_history
市场指数行情，支持主流指数PE/PB估值数据。

### holdings / holding_history
用户持仓及交易记录，支持模拟交易。

### news / news_analysis
新闻及AI分析结果，支持情感评分。

### announcements
基金公告，AI自动摘要和分析。

### fund_analysis / market_analysis / macro_analysis
多维度分析结果存储。

### ai_advice / rebalance_advice
AI建议和调仓方案。

### portfolios / portfolio_funds
投资组合及配置比例。

### reports
自动生成的日报/周报/月报。

### risk_rules / risk_alerts
风控规则和预警记录。
