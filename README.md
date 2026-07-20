# FundPilot AI v1.0

AI 基金投资平台 — 中国公募基金智能投顾系统

## 核心功能

- **多源数据采集** — AKShare + 东方财富 + 天天基金，全市场基金/净值/指数/新闻/公告
- **数据标准化** — 5 种 Normalizer + Validator + Processor 链式清洗，质量报告追踪
- **技术分析** — SMA/EMA/MACD/布林带/RSI，日/年化波动率
- **风险分析** — VaR(95%/99%)、CVaR、Sharpe/Sortino/Calmar 比率、最大回撤
- **绩效分析** — 收益率/年化/胜率/盈亏比/最大回撤
- **市场分析** — 趋势判断（bullish/bearish/range_bound）、动量、波动率 regime
- **基本面评分** — 综合评分（0-100）、风险等级（1-5）、评级（A-E）
- **风控引擎** — 7 种规则类型（max_drawdown/min_sharpe/max_volatility 等），自动告警+严重级别升级
- **再平衡引擎** — 阈值触发/全量再平衡，边界检查，组合偏离度分析
- **报告生成** — 日报/周报/月报自动生成，含市场/基金/组合/风控分析+调仓建议
- **模拟交易** — 买卖/撤单/持仓/资金管理，0.1% 佣金，市价/限价单
- **手工交易模式** — 14:50 自动生成交易指令，Dashboard 一键标记执行
- **自动学习优化** — Sharpe/回撤/胜率追踪，市场状态感知参数优化，改进建议
- **Bootstrap 5 Dashboard** — 响应式 SPA，6 个功能面板
- **API 优先设计** — 完整 RESTful API，Swagger 文档

## 技术栈

| 类别 | 技术 |
|------|------|
| 后端 | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Alembic |
| 数据库 | PostgreSQL 16, Redis 7 |
| AI | OpenAI / DeepSeek / Qwen / Local（统一 LLMProvider）|
| 数据源 | AKShare, 东方财富 HTTP API, 天天基金 |
| 前端 | Bootstrap 5.3 Dark, Chart.js 4, 纯 SPA（无框架依赖）|
| 部署 | Docker, Docker Compose, nginx |
| 测试 | pytest + pytest-asyncio + httpx, 321 测试, 77% 覆盖率 |
| 代码质量 | ruff, mypy, pre-commit |

## 快速开始

```bash
# 克隆并进入
git clone <repo-url> && cd fundpilot-ai

# 环境变量
cp .env.example .env
# 编辑 .env，至少配置 JWT_SECRET

# 启动基础设施（PostgreSQL + Redis）
docker compose up -d postgres redis

# 安装依赖
pip install -e ".[dev]"

# 初始化数据库
python scripts/init_db.py

# 启动开发服务
uvicorn src.main:app --reload --port 8000
```

访问 http://localhost:8000/docs 查看 API 文档，http://localhost:8000/api/v1/dashboard 访问 Dashboard。

## 项目结构

```
src/
├── api/v1/          # RESTful API 端点 (11 个模块)
│   ├── endpoints/   # auth, funds, portfolio, analysis, reports,
│   │                # risk, system, trading, broker, learning, advice
│   └── templates/   # Dashboard SPA (Bootstrap 5)
├── analysis/        # 分析引擎 (Technical/Risk/Performance/Market/Fundamental)
│   ├── engine.py    # 分析编排器
│   ├── risk_engine.py      # 风控引擎
│   ├── rebalance_engine.py  # 再平衡引擎
│   └── report_generator.py  # 报告生成器
├── broker/          # 交易适配器 (抽象接口 + ManualBroker)
├── learning/        # 自动学习优化 (PerformanceTracker/Optimizer/Suggestions)
├── trading/         # 模拟交易 (Engine + Models + Repositories)
├── data/            # 数据层 (Coordinator/Normalizer/Validator/Processor/Quality)
├── services/        # 业务逻辑层 (8 个 Service)
├── repository/      # 数据访问层 (15+ Repository)
├── models/          # SQLAlchemy 模型 (21 表)
├── scheduler/       # 定时任务 (14:50 交易指令 / 周日 3:00 优化)
├── core/            # DI 容器, 配置, 数据库, 日志
├── agent/           # Multi-Agent 架构 (预留)
└── llm/             # AI Provider 统一接口
```

## API 概览

| 端点 | 说明 |
|------|------|
| `POST /api/v1/auth/*` | 注册 / 登录 / 刷新 Token |
| `GET /api/v1/funds` | 基金列表 / 搜索 / 详情 / 净值 |
| `POST /api/v1/portfolios` | 组合 CRUD / 持仓 / 再平衡 / 分析 |
| `GET /api/v1/analysis/*` | 市场 / 宏观 / 基金分析 |
| `GET /api/v1/reports` | 报告列表 / 详情 / 生成 / 最新 |
| `GET /api/v1/risk/*` | 风控规则 / 告警管理 |
| `GET /api/v1/trading/*` | 模拟交易 (账户/持仓/订单/下单/撤单/摘要) |
| `GET /api/v1/trading/manual/*` | 手工交易 (指令/生成/标记/下单/报告) |
| `GET /api/v1/learning/*` | 自动优化 (指标/参数/建议) |
| `GET /api/v1/system/*` | 健康检查 / 数据采集 |

## 测试

```bash
# 全量测试
make test

# 带覆盖率的测试
make test-cov

# 运行单个测试文件
make test-file file=tests/test_trading/test_engine.py
```

当前 321 测试，77% 覆盖率，0 SA 警告。

## Docker 部署

```bash
# 开发环境
docker compose up -d

# 生产环境
cp .env.example .env
# 编辑 .env 设置 JWT_SECRET 和数据库密码
docker compose -f docker-compose.prod.yml up -d
```

## 风险控制

- 7 种规则类型：max_drawdown / min_sharpe / max_volatility / min_return / max_var / max_risk_level / consecutive_loss
- 全局规则（仅评估）+ 用户规则（自动告警）
- 严重级别自动升级：ok → warning → error → critical
- 告警自动注入分析结果

## License

MIT
