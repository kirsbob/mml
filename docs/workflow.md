# Workflow

## Daily Analysis Pipeline

```
Scheduler
    ↓ (triggers daily_analysis event)
ManagerAgent
    ↓ (dispatches to agents via MessageBus)
MarketAgent → NewsAgent → MacroAgent → FundAgent
    ↓
ResearchAgent
    ↓
RiskAgent
    ↓
StrategyAgent
    ↓
PortfolioAgent
    ↓
ReportAgent
    ↓ (publishes DailyReportReady event)
```

## Event Flow

All agents communicate through MessageBus events:

1. `market_updated` → NewsAgent, MacroAgent
2. `news_updated` → SentimentAgent, FundAgent
3. `macro_updated` → StrategyAgent, RiskAgent
4. `fund_analyzed` → ResearchAgent, StrategyAgent
5. `sentiment_updated` → StrategyAgent
6. `risk_warning` → ManagerAgent, ReportAgent
7. `portfolio_updated` → ReportAgent
8. `rebalance_proposed` → ManagerAgent
9. `daily_report_ready` → User notification

## Rules

- Agents never call each other directly
- All communication goes through MessageBus
- All agent output must be JSON
- ManagerAgent only dispatches, never analyzes
