# Changelog

## [1.0.0] - 2026-07-20

### V1.0 Release

#### 代码质量
- 清理 32 处未使用 import（21 个文件）
- `advice.py` 4 个 stub 端点 → 返回有效 JSON
- `scheduler/tasks.py` 3 个 stub 任务 → 添加日志
- 移除所有 `TODO` / `pass` 遗留代码
- 移除 `tenacity`、`OrderedDict` 等未使用依赖

#### 部署
- `docker-compose.prod.yml` — 生产级 Docker Compose（健康检查、持久化卷、环境变量校验）
- `deploy/nginx.conf` — nginx 反向代理配置（安全头、gzip、缓存）
- `Makefile` — 开发/测试/部署/清理一键命令

#### 文档
- `README.md` 重写 — 完整功能列表、技术栈、快速开始、API 概览、项目结构、测试命令
- `CHANGELOG.md` 最终版 — 完整版本历史（0.1.0 → 1.0.0）
- `docs/roadmap.md` 更新 — 全部 14 阶段完成

#### 配置
- 版本号 0.8.0 → 1.0.0（`src/core/config.py` + `.env`）
- 数据库连接池: pool_size=10, max_overflow=20

### 最终测试统计
- Total: 321 passed, 0 failed
- Coverage: 77%
- SA warnings: 0

## [0.8.0] - 2026-07-20

### Added (P11 Simulated Trading)

#### ① 模拟交易引擎
- `src/trading/engine.py` — TradingEngine，支持模拟买卖订单执行
- 下单流程：校验余额/持仓 → 计算费用（0.1%佣金）→ 更新仓位 → 更新订单状态
- 支持市价单（market）和限价单（limit）
- 持仓管理：买入/卖出增减仓位、均价计算、P&L 计算
- 风控校验：现金不足/持仓不足/无效方向/零股数/无净值均拒绝
- `cancel_order()` — 取消待处理订单（仅限本人）
- `get_portfolio_summary()` — 账户总览（现金/总价值/收益率/持仓数）

#### ② 数据模型
- `SimulatedAccount` — 模拟账户（user_id/cash_balance/initial_capital/total_value/total_return）
- `SimulatedPosition` — 模拟持仓（user_id/fund_id/shares/avg_cost）
- `SimulatedOrder` — 模拟订单（user_id/fund_id/direction/requested_shares/price/status/filled_shares）
- 全部注册到 `__all_models.py` + Alembic

#### ③ Repository 层
- `SimulatedAccountRepository` — get_by_user/create_or_update/get_or_create
- `SimulatedPositionRepository` — get_by_user_and_fund/list_by_user/upsert/delete
- `SimulatedOrderRepository` — list_by_user/add/update/get_by_id

#### ④ API Endpoints
- `GET /api/v1/trading/account` — 账户总览
- `GET /api/v1/trading/positions` — 持仓列表
- `GET /api/v1/trading/orders` — 订单历史
- `POST /api/v1/trading/orders` — 下单（fund_id/direction/shares/order_type/limit_price）
- `POST /api/v1/trading/orders/{id}/cancel` — 取消订单
- `GET /api/v1/trading/summary` — 完整组合摘要
- 所有端点通过 `get_trading_engine()` 依赖注入

#### ⑤ 测试（20 个新增，283 总计）
- `tests/test_trading/test_engine.py` — 14 个单元测试（创建账户/买入/卖出/超额拒绝/余额不足/无效方向/零股数/无净值/取消/权限校验/持仓查询/摘要/限价单）
- `test_endpoints.py` — 6 个 API 集成测试（account/positions/orders/place/cancel/summary）
- All 283 tests passing, 0 SA warnings

### 测试统计
- Total: 283 passed, 0 failed
- Coverage: 76%
- APP_VERSION bumped to 0.8.0

### Added (P12 Live Trading Interface — Manual Mode)

#### ① Broker 抽象层
- `src/broker/base.py` — `Broker` Protocol 接口定义（place_order/cancel_order/get_pending_instructions/mark_instruction_executed）
- `src/broker/__init__.py` — 模块导出

#### ② ManualBroker 手工交易适配器
- `src/broker/manual.py` — 手工交易模式实现
- `generate_daily_instructions()` — 根据持仓盈亏生成交易建议（止盈 >20% 卖出30%、补仓 < -15% 买入20%）
- `save_daily_instructions()` — 建议写入 `pending_orders` 表
- `get_pending_instructions()` — 查询今日待执行指令
- `mark_instruction()` — 标记指令为已执行/已跳过（记录执行时间）
- `place_order()` / `cancel_order()` — 委托 TradingEngine 执行模拟下单

#### ③ PendingOrder 数据模型
- `src/trading/models.py` — `PendingOrder` 表（user_id/fund_id/direction/shares/estimated_price/estimated_amount/reason/priority/status/executed_at/source/notes）
- `PendingOrderRepository` — list_by_user / list_today_pending

#### ④ API 端点
- `src/api/v1/endpoints/broker.py` — 5 个手工交易端点（router prefix: /api/v1/trading/manual）
  - `GET /instructions` — 查看待执行指令
  - `GET /generate` — 生成今日指令
  - `POST /instructions/{id}` — 标记已执行/已跳过
  - `POST /orders` — 手工下单（绕过指令直接交易）
  - `GET /report` — 今日交易报告

#### ⑤ 定时任务
- `src/scheduler/tasks.py` — `daily_trade_instruction_task()` 每日 14:50 自动生成交易指令

#### ⑥ Dashboard 手工交易面板
- 侧边栏新增「手工交易」导航
- 交易指令表格：方向/基金/份额/金额/原因/优先级/状态 + 执行/跳过按钮
- 账户概览卡片：现金/总资产/收益/收益率
- 持仓列表：基金/份额/成本/现价/市值/收益率

#### ⑦ 测试（15 个新增，298 总计）
- `tests/test_trading/test_broker.py` — 9 个单元测试（PendingOrder CRUD / 生成止盈指令 / 生成补仓指令 / 保存+查询 / 标记执行 / 未找到 / Broker下单）
- `test_endpoints.py` — 6 个 API 集成测试（list/generate/mark/place/report）
- All 298 tests passing, 0 SA warnings

### 测试统计
- Total: 298 passed, 0 failed
- Coverage: 76%

### Added (P13 Auto Learning & Optimization)

#### ① PerformanceTracker 绩效追踪
- `src/learning/performance.py` — 绩效指标计算引擎
- 10+ 指标：总收益/年化收益/波动率/Sharpe/Sortino/最大回撤/胜率/盈亏比/平均盈亏
- `compute_metrics(daily_returns, trade_returns)` — 输入日收益率列表，输出完整 PerformanceMetrics
- `track_portfolio_snapshot()` — 记录当前组合快照（总资产/现金/收益/持仓数）
- `compute_optimal_threshold()` — 根据波动率动态计算最优再平衡阈值（0.02–0.15 范围）

#### ② ParameterOptimizer 参数自动优化
- `src/learning/optimizer.py` — 市场状态感知的参数优化引擎
- `analyze_market_regime()` — 判断市场状态（bull/bear/volatile/neutral）
- `optimize_rebalance_threshold()` — 根据波动率和市场状态给出最优阈值
- 高波动市场 ⇒ 放宽阈值（防御性），牛/熊市 ⇒ 相应收紧/放松
- 置信度随数据量递增（最高 90%），数据不足时使用默认值

#### ③ SuggestionEngine 改进建议
- `src/learning/suggestions.py` — 聚合分析生成可执行建议
- `generate_suggestions()` — 综合 PerformanceMetrics + MarketRegime 生成建议
- 5 类建议：回撤过大 / Sharpe 偏低 / 胜率偏低 / 盈亏比偏低 / 市场波动 / 运行正常
- 每条建议含 category/title/description/priority/action/created_at
- 无问题时输出"运行正常"保持反馈可见

#### ④ Weekly Scheduler
- `src/scheduler/tasks.py` — `weekly_optimization_task()` 每周日凌晨 3:00 自动优化

#### ⑤ API 端点
- `src/api/v1/endpoints/learning.py` — 3 个学习端点（router prefix: /api/v1/learning）
  - `GET /metrics` — 当前绩效指标快照
  - `GET /optimize` — 运行参数优化
  - `GET /suggestions` — 获取改进建议

#### ⑥ Dashboard 优化面板
- 侧边栏新增「自动优化」导航
- 绩效指标卡片（总资产/现金/收益/持仓）
- 参数优化卡片（市场状态/当前阈值/建议阈值/置信度/原因）
- 改进建议列表（按优先级着色，含操作指引）

#### ⑦ DIContainer 注册
- `get_performance_tracker()` / `get_parameter_optimizer()` / `get_suggestion_engine()`
- 3 个 FastAPI Depends 函数注入

#### ⑧ 测试（23 个新增，321 总计）
- `tests/test_learning/test_learning.py` — 20 个单元测试（空数据/正收益/负收益/最大回撤/胜率/盈亏比/最优阈值/高波动/低波动/快照/优化参数/空收益/正常/高波动/市场状态判断/正常建议/回撤建议/空数据/包含action/低胜率/不同阈值）
- `test_endpoints.py` — 3 个 API 集成测试（metrics/optimize/suggestions）
- All 321 tests passing, 0 SA warnings

### 测试统计
- Total: 321 passed, 0 failed
- Coverage: 77%

### Added (P5 Risk Control System)

#### ① RiskEngine 风控引擎
- `src/analysis/risk_engine.py` — 规则评估引擎，加载所有启用规则并逐条评估
- 7 种规则类型：max_drawdown / min_sharpe / max_volatility / min_return / max_var / max_risk_level / consecutive_loss
- 规则通过 `RiskRule.params` (JSON) 配置阈值，支持 `user_id` 区分全局/用户规则
- 全局规则只评估不生成 Alert（无归属用户），用户规则自动落地 `RiskAlert`
- `_build_merged_metrics()` 合并 FundAnalysis 字段 + 运行时 metrics（metrics 优先）
- `_max_consecutive_losses()` 从 NAV 日收益率计算连续亏损天数
- 严重级别自动升级：ok → warning → error → critical
- `RiskAssessmentResult` 返回评估摘要（alert_count / max_severity / triggered list）

#### ② AnalysisEngine 集成
- `AnalysisEngine` 新增 `risk_engine` 参数，分析完成后自动调用风险评估
- `AnalysisResult` 新增 `alerts` + `max_risk_severity` 字段
- error/critical 级别的风控告警自动注入 `AnalysisResult.errors`

#### ③ DIContainer 注册
- `get_risk_engine()` 注入 RiskRuleRepository + RiskAlertRepository

#### ④ 测试（15 个新增，211 总计）
- 覆盖全部 7 种规则类型的触发/不触发场景
- 严重级别升级测试
- Alert 持久化验证
- 全局规则不创建 Alert 验证
- metrics 覆盖 analysis 字段测试

#### Added (P6 Portfolio & Rebalance)

#### ① RebalanceEngine 再平衡引擎
- `src/analysis/rebalance_engine.py` — 再平衡建议引擎
- 两种再平衡方法：threshold-based（阈值触发）和 full（强制回归目标配比）
- `suggest_rebalance()` 返回 `RebalanceSuggestion`（actions / total_trades / total_cost）
- 边界检查：超过 `upper_bound` 触发卖出，低于 `lower_bound` 触发买入
- `analyze_portfolio()` 返回 `PortfolioSnapshot`（fund_count / total_value / allocations / deviation）
- `_evaluate_fund_allocation()` 策略函数，可扩展自定义策略
- 接受显式 `PortfolioFund` 列表，避免 SQLAlchemy async 懒加载问题

#### ② 测试（9 个新增，220 总计）
- `test_rebalance_engine.py` — 9 个测试（空组合/阈值内持有/阈值外买卖/上下界触发/全量再平衡/组合分析/多基金混合）
- All 220 tests passing, 0 SA warnings

### Added (P7 Report Generation)

#### ① ReportGenerator 报告生成器
- `src/analysis/report_generator.py` — 报告生成引擎
- 三种报告类型：`generate_daily_report()` / `generate_weekly_report()` / `generate_monthly_report()`
- 自动填充 Report 模型全部字段：market_review / fund_analysis / portfolio_analysis / risk_analysis / suggestions / summary / content_markdown
- `_build_fund_analysis()` 从 FundAnalysisRepository 读取最新分析数据
- `_build_portfolio_analysis()` 生成目标/当前配比对比表格
- `_build_risk_analysis()` 从 RiskAlertRepository 读取未解决告警
- `_build_suggestions()` 调用 RebalanceEngine 生成调仓建议
- 日报/周报/月报差异化内容（周报月报含调仓建议和告警，日报仅摘要）

#### ② DIContainer 注册
- `get_report_generator()` 注入 7 个依赖（ReportRepo / FundRepo / AnalysisRepo / PortfolioRepo / PortfolioFundRepo / RiskAlertRepo / RebalanceEngine / NavRepo）
- `get_rebalance_engine()` 新增容器方法

#### ③ 测试（6 个新增，226 总计）
- `test_report_generator.py` — 6 个测试（日报/周报/月报/空组合/风控告警/多次生成）
- All 226 tests passing, 0 SA warnings

### 测试统计
- Total: 226 passed, 0 failed
- Coverage: 75%

### Added (P8 Wire API Endpoints)

#### ① FastAPI 依赖注入
- `src/api/v1/dependencies.py` — 12 个 FastAPI Depends 函数，桥接 DIContainer → 端点
- `get_fund_service()` / `get_portfolio_service()` / `get_analysis_service()` / `get_report_service()` / `get_risk_service()` / `get_user_service()`
- `get_risk_engine()` / `get_rebalance_engine()` / `get_report_generator()` / `get_analysis_engine()` / `get_data_coordinator()` / `get_cache()`

#### ② DIContainer 扩展
- `get_analysis_engine()` — 新增 AnalysisEngine Factory
- `get_rebalance_engine()` — 新增 RebalanceEngine Factory

#### ③ 端点实现（7 个模块 + 1 新增）

| 模块 | 路由前缀 | 端点数 | 功能 |
|------|----------|--------|------|
| `auth.py` | `/api/v1/auth` | 3 | login / register / refresh |
| `funds.py` | `/api/v1/funds` | 4 | list / search / detail / nav / analysis |
| `portfolio.py` | `/api/v1/portfolios` | 8 | CRUD + add-fund / holdings / rebalance / analyze |
| `analysis.py` | `/api/v1/analysis` | 3 | market / macro / fund-by-code |
| `reports.py` | `/api/v1/reports` | 4 | list / detail / generate / latest |
| `risk.py` | `/api/v1/risk` | 5 | rules CRUD / alerts list / resolve |
| `system.py` | `/api/v1/system` | 2 | health / data-collect |

- 新增 `risk.py` 端点模块，注册到 `v1_router`
- 所有端点返回 `{"data": ...}` 统一格式，`{"error": "..."}` 异常时
- Pydantic 请求模型：LoginRequest / RegisterRequest / CreatePortfolioRequest / AddFundRequest / RebalanceRequest / AnalyzeRequest / CreateRuleRequest / CollectRequest

#### ④ 测试（31 个新增 API 测试，257 总计）
- `test_endpoints.py` — 31 个集成测试（FastAPI TestClient + 全 Mock 依赖）
- 覆盖全部端点正常流程 + 异常路径（基金不存在/组合不存在/未知类型）
- All 257 tests passing, 0 SA warnings

#### ⑤ Docker Compose E2E 配置验证
- `tests/test_deploy/test_docker_config.py` — 5 个配置验证测试
- docker-compose.yml: 3 服务（api/postgres/redis），健康检查 + depends_on
- Dockerfile.dev: 包含 curl + --reload 热重载
- Dockerfile: 生产镜像，无 --reload
- docker-entrypoint.sh: PostgreSQL 等待 + Alembic 自动迁移
- .env: APP_VERSION=0.8.0，AI_PROVIDER=deepseek，JWT 配置完整
- `.dockerignore` 已存在
- ⚠️ Docker Desktop 需在带网络的机器上安装（608MB，当前环境下载过慢）

### 测试统计
- Total: 262 passed, 0 failed
- Coverage: 75%

### Added (P10 Web Dashboard)

#### ① Dashboard SPA 前端
- `src/api/v1/templates/dashboard.html` — 单页应用仪表盘（Bootstrap 5 Dark Mode）
- `src/api/v1/endpoints/dashboard.py` — FastAPI HTML 路由（`/api/v1/dashboard`）
- 5 个功能面板：总览 / 组合 / 基金 / 风控 / 报告
- 总览面板：统计卡片（基金/组合/告警/报告数量）+ Chart.js 饼图
- 组合面板：组合列表 + 再平衡计算器（可调阈值）
- 基金面板：关键词搜索 + 结果列表
- 风控面板：规则列表 + 未解决告警列表
- 报告面板：报告列表 + 按类型生成（日报/周报/月报）
- 全量异步 API 调用，自动加载
- `include_in_schema=False` 不污染 OpenAPI 文档

#### ② 测试
- `test_dashboard_html` — HTML 内容验证（含 Bootstrap/Chart.js CDN 引用）
- All 263 tests passing, 0 SA warnings

### 测试统计
- Total: 263 passed, 0 failed
- Coverage: 75%
- 🔧 修复 DataCoordinator 并发写入 SAWarning（session_factory 隔离）
- 🔧 删除废弃 `get_session()` 函数
- 🔧 新增 `.dockerignore`
- 🔧 `base.py` 覆盖率 76% → 100%，`engine.py` 88% → 93%，`fundamental.py` 89% → 96%

## [0.6.0] - 2026-07-20

### Added (P4 Analysis Engine)

#### ① 分析引擎架构
- `src/analysis/base.py` — Analyzer 抽象基类 + FundNavSlice + AnalyzerResult + AnalysisPeriod
- `src/analysis/engine.py` — AnalysisEngine 编排器，读 NAV → 运行 5 个 Analyzer → 写 FundAnalysis
- `FundAnalysisRepository` 支持 `list_by_fund()` 查询

#### ② TechnicalAnalyzer 技术分析
- SMA(5/10/20/60) 移动平均线
- EMA(12/26) 指数移动平均线
- MACD + Signal + Histogram
- Bollinger Bands（上/中/下轨）
- RSI(14) 相对强弱指标
- 日/年化波动率

#### ③ RiskAnalyzer 风险分析
- 最大/平均回撤、回撤天数
- VaR(95%/99%) 在险价值
- CVaR(95%) 条件在险价值
- Sharpe / Sortino / Calmar 比率
- 下行标准差

#### ④ PerformanceAnalyzer 绩效分析
- 收益率 / 年化收益率 / 累计收益率
- 胜率、平均盈亏、盈亏比
- 最大单日涨幅/跌幅

#### ⑤ MarketAnalyzer 市场分析
- 趋势判断：bullish / bearish / range_bound
- 动量（1m / 3m）
- MA 方向（up / down / flat）
- 波动率 regime（low / normal / high / extreme）

#### ⑥ FundamentalAnalyzer 基本面评分
- 综合评分（0-100）：稳定性 + 收益 + 风险 + 一致性
- 风险等级（1-5）
- 评级（A/B/C/D/E）

#### ⑦ 测试（35 个新测试，174 总计）
- `test_technical.py` — 6 个测试
- `test_risk.py` — 6 个测试
- `test_performance.py` — 6 个测试
- `test_fundamental.py` — 6 个测试
- `test_market.py` — 7 个测试
- `test_engine.py` — 4 个测试（analyze_fund/analyze_all/DB 写入/数据不足）
- All 174 tests passing

#### 测试统计
- Total: 174 passed, 0 failed
- Coverage: 72% (up from 69%)

## [0.5.0] - 2026-07-20

### Added (P3 Data Standardization)

#### ① 数据标准化体系
- `src/data/normalizer.py` — 5 个 Normalizer，覆盖所有数据类型的清洗规则
- `src/data/validator.py` — 5 个 Validator + ValidationResult/ValidationIssue
- `src/data/processor.py` — 6 个 Processor（Normalizer + Validator 链式调用）
- `src/data/quality.py` — QualityReport + FieldQuality 质量追踪

#### ② FundNormalizer 清洗规则
- 名称：去空格/HTML解码/折叠空白
- 基金类型：统一映射 10 种规范类型（混合型→mixed 等）
- 成立日期：标准化 YYYY-MM-DD
- 规模：转 Decimal，负值→None
- 费率（管理/托管/申购/赎回）：百分比转 Decimal（≥1 → ÷100）
- risk_level/star_rating：clamp 1-5
- 公司名：去括号后缀

#### ③ NavNormalizer 清洗规则
- 净值日期：验证有效范围（1990-今），未来日期→None
- 单位净值：必须 > 0，否则 0
- 累计净值：必须 ≥ 0
- 日收益率：≥ 1% 自动 ÷100
- 规模：必须 > 0

#### ④ MarketIndexNormalizer 清洗规则
- 名称/交易所：去空格标准化
- 价格字段：必须 > 0
- 涨跌幅：≥ 100 自动 ÷100
- PE/PB/换手率：必须 > 0

#### ⑤ NewsNormalizer / AnnouncementNormalizer
- 标题：HTML 解码 + 折叠空白 + 长度限制
- 发布时间：标准化日期
- 摘要：解码 + 长度限制

#### ⑥ Validator 校验规则
- 必填字段检查（Fund: code/name/fund_type 等）
- 类型校验（fund_type 必须在枚举中）
- 范围校验（risk_level 1-5, nav_date 不在未来）
- 业务规则校验（accum_nav ≥ unit_nav）
- 异常值告警（daily_return > 50%, fee > 10%）
- 严重级别：error（阻断） / warning（告警）

#### ⑦ QualityReport 质量报告
- 逐字段统计：total / missing / errors / warnings / normalized
- pass_rate 通过率
- summary 文本报告
- timestamp 自动记录

#### ⑧ 标准化集成（DataCoordinator）
- 新增 `standardize=True` 参数
- collect_all_funds / collect_fund_nav / collect_index_history 自动调用 Processor
- 标准化开启时：无效数据自动跳过，清洗后数据入库
- 向后兼容：standardize=False（默认）保持原行为

#### ⑨ 测试（60 个新增测试，139 总计）
- `test_normalizer.py` — 17 个测试（Fund/Nav/MarketIndex/News/Announcement）
- `test_validator.py` — 20 个测试（4 种类型 + ValidationResult）
- `test_processor.py` — 13 个测试（6 种 Processor）
- `test_quality.py` — 7 个测试（build/stats/pass_rate/summary）
- `test_coordinator.py` — 3 个标准化集成测试
- All 139 tests passing

#### 测试统计
- Total: 139 passed, 0 failed
- Coverage: 69% (up from 65%)

## [0.4.0] - 2026-07-20

### Added (P2 Data Collection)

#### ① DataSource 抽象层
- 增强 `DataSource` 基类：8 个 typed 抽象方法（fund_list/detail/nav/market_indices/index_history/news/announcements/health_check）
- `FundData`, `NavData`, `MarketIndexData`, `MarketIndexHistoryData`, `NewsData`, `AnnouncementData` TypedDict 定义
- `DataSourceError`, `DataSourceConnectionError`, `DataSourceParseError`, `DataSourceRateLimitError`, `DataNotFoundError` 异常体系

#### ② AKShare 数据源（主力）
- `AKShareSource` — 基于 akshare 的全功能实现
  - `fetch_fund_list()` — 全市场基金列表（名称/类型/公司/成立日/规模）
  - `fetch_fund_detail(code)` — 单基金详情（经理/费率/风险等级/跟踪指数）
  - `fetch_fund_nav(code)` — 单位净值走势（含日期过滤）
  - `fetch_market_indices()` — 全市场指数列表
  - `fetch_index_history(code)` — 指数日线数据（开/高/低/收/量/额/PE/PB）
- 异步包装：所有 akshare 同步调用通过 `asyncio.to_thread()` 执行
- 数据清洗：`_safe_decimal`, `_safe_str`, `_safe_date` 处理 NaN/None
- 延迟加载：`_get_ak()` 函数，避免未安装时导入失败

#### ③ EastMoney HTTP 数据源（补充）
- `EastMoneySource` — 基于 httpx 的 HTTP 数据源
  - `fetch_news()` — 财经新闻搜索
  - `fetch_announcements(code)` — 基金公告抓取（HTML 解析）
  - 自动异常处理：HTTP 429 → RateLimitError，非 200 → ConnectionError
  - `health_check()` 健康检查

#### ④ 天天基金数据源（排名）
- `TianTianSource` — 基金排名/筛选数据
  - `fetch_fund_list()` — 基于 rankhandler.aspx 的全市场基金列表
  - 基金类型智能映射

#### ⑤ DataCoordinator 编排层
- 统一的采集编排器，串联 DataSource → Repository
  - `collect_all_funds()` — 全市场基金采集（去重/更新）
  - `collect_fund_nav(code)` — 单基金净值采集（按日期去重）
  - `collect_all_navs(concurrency)` — 全基金并发净值采集
  - `collect_all_indices()` — 全指数采集
  - `collect_index_history(code)` — 单指数日线采集
  - `collect_all_index_histories(concurrency)` — 全指数并发采集
- 内置错误隔离：单条数据失败不影响整体
- `CollectResult` 返回：source/item_type/total/success/failed/errors/duration
- 去重策略：已存在则跳过/更新

#### ⑥ DI 集成
- `DataCoordinator` 注入 DIContainer
- 4 个 Repository 自动注入（Fund/Nav/MarketIndex/MarketIndexHistory）

#### ⑦ CLI 命令行
- `fundpilot-collect` 命令：
  - `funds` — 采集基金列表
  - `navs [--code] [--days]` — 采集净值
  - `indices` — 采集指数列表
  - `index-history [--code] [--days]` — 采集指数历史
  - `all [--days] [--concurrency]` — 全量采集

#### ⑧ 新增 Repository 方法
- `MarketIndexHistoryRepository.get_by_index_and_date()` — 按指数+日期查询

#### ⑨ P1 追加功能
- `BaseRepository.paginate()` — 分页查询（offset/limit/排序/条件）
- `BaseRepository.list(order_by=, desc=)` — 排序查询
- Docker entrypoint `docker-entrypoint.sh` — 启动时自动执行迁移
- 测试数据库改用内存 SQLite，消除数据残留

#### ⑩ 测试（29 个新测试，79 总计）
- `test_akshare_source.py` — 9 个测试（fund_list/fund_detail/nav/indices/index_history/health）
- `test_coordinator.py` — 8 个测试（funds/dedup/nav/not_found/indices/index_history/error_handling/concurrent）
- `test_eastmoney_source.py` — 7 个测试（news/http_error/health/announcements/parse/empty）
- `test_tiantian_source.py` — 5 个测试（fund_list/empty/no_match/health）
- All 79 tests passing

#### 测试统计
- Total: 79 passed, 0 failed
- Coverage: 65% (up from 62%)

## [0.3.0] - 2026-07-20

### Added (P1 Data Platform)

#### ① Repository Layer (15 Repositories)
- 重构 Repository 基类：支持通用 CRUD + update_fields + delete_many + count + exists
- `FundRepository` — get_by_code, search, list_by_type, list_active
- `UserRepository` — get_by_username, get_by_email, update_last_login
- `NavHistoryRepository` — get_by_fund_and_date, list_by_fund, list_by_date_range, get_latest_nav
- `MarketIndexRepository` / `MarketIndexHistoryRepository` — get_by_code, list_by_index, date range queries
- `HoldingRepository` / `HoldingHistoryRepository` — by_user, by_fund
- `NewsRepository` / `NewsAnalysisRepository` — search, list_unanalyzed, by_category
- `AnnouncementRepository` — by_fund, list_unanalyzed
- `FundAnalysisRepository` / `MarketAnalysisRepository` / `MacroAnalysisRepository` — get_latest, by_type
- `AIAdviceRepository` / `RebalanceAdviceRepository` — by_fund, by_portfolio
- `PortfolioRepository` / `PortfolioFundRepository` — by_user, active portfolios
- `ReportRepository` — by_user, by_type, get_latest
- `RiskRuleRepository` / `RiskAlertRepository` — by_user, global, unresolved, resolve
- `SystemLogRepository` — by_module, by_level, log helper

#### ② Service Layer (8 Services)
- `FundService` — fund lookup, search, nav history, latest nav (with cache)
- `MarketService` — index lookup, history, latest market data (with cache)
- `NewsService` — news search, recent news, unanalyzed news
- `AnalysisService` — fund/market/macro analysis retrieval (with cache)
- `PortfolioService` — portfolio CRUD, holdings, holding history
- `ReportService` — report retrieval, latest report (with cache)
- `RiskService` — rule CRUD, alert management, resolve
- `UserService` — user lookup, create, update login
- `CacheService` — in-memory + Redis dual-layer cache with automatic fallback

#### ③ Database Migration
- Alembic initial migration (`001_initial_schema.py`)
- 21 tables auto-generated from SQLAlchemy models
- Offline migration support

#### ④ Dependency Injection
- Updated DIContainer with all repository and service factories
- 22 repository factory methods
- 8 service factory methods
- Session-per-request pattern

#### ⑤ Tests (30 new tests, 47 total)
- `test_base_repository.py` — 11 tests (add/get/list/update/delete/count/exists/search)
- `test_nav_repository.py` — 3 tests (CRUD, list_by_fund, get_latest)
- `test_user_repository.py` — 3 tests (by_username, by_email, unique)
- `test_cache_service.py` — 5 tests (set/get/miss/delete/exists/fallback)
- `test_fund_service.py` — 4 tests (get_by_code, search, nav, latest_nav)
- `test_market_service.py` — 3 tests (by_code, history, latest)
- `test_risk_service.py` — 2 tests (rules CRUD, alerts resolve)
- All 47 tests passing

#### 测试统计
- Total: 47 passed, 0 failed
- Coverage: 62% (up from 58%)

### Notes
- CacheService 使用双缓存策略：有 Redis 用 Redis，无 Redis 用内存
- 所有 Service 构造器接受注入 Repository（支持 Mock）
- DIContainer 统一管理所有依赖
- Architecture Freeze — 架构冻结，后续只改业务逻辑

## [0.2.0] - 2026-07-20

### Added (V2 Architecture Improments)

#### ① Clean Architecture (强制分层)
- 新增 `src/domain/` 领域层：实体、业务规则、枚举
- 新增 `src/repository/` 仓库层：数据库访问抽象
- 新增 `src/adapter/` 适配器层：第三方接口适配
- 新增 `src/llm/` LLM 提供层：统一 AI 接口
- 新增 `src/plugins/` 插件系统
- 新增 `src/message_bus/` 消息总线
- 新增 `src/workflow/` 工作流引擎
- 新增 `src/state_machine/` 状态机
- 新增 `src/prompts/` 提示词版本管理
- 禁止跨层调用规则

#### ② Dependency Injection (依赖注入)
- `src/core/container.py` DIContainer 统一管理实例
- LLMProvider、MessageBus、PluginRegistry 均通过容器获取
- 支持 Mock 和单元测试替换
- 禁止直接 new Repository

#### ③ AI Agent MessageBus (事件总线)
- Event-driven 架构，禁止 Agent 互相直接调用
- 12 个标准化事件类型：MARKET_UPDATED, NEWS_UPDATED, FUND_ANALYZED, PORTFOLIO_UPDATED, RISK_WARNING, DAILY_REPORT_READY 等
- 所有 Agent 输入/输出均为 JSON
- ManagerAgent 只负责调度，不分析

#### ④ LLM Provider (统一AI接口)
- LLMProvider 抽象基类：chat(), embedding(), reasoning(), stream()
- 4 个实现：OpenAIProvider, DeepSeekProvider, QwenProvider, LocalProvider
- 通过配置 `AI_PROVIDER` 切换模型，无需改代码
- 延时加载，避免不必要的依赖安装

#### ⑤ Plugin System (插件系统)
- Plugin 接口：initialize(), health(), fetch(), close()
- PluginRegistry 统一注册和管理
- 预留 akshare/eastmoney/tiantian 插件位置

#### ⑥ Output Schema (标准化输出)
- FundAnalysisSchema: fund_code, score, trend, confidence, risk, reason, action, sources, timestamp
- PortfolioSchema: cash, positions, rebalance
- AIOutputSchema: content, risk_level, confidence, reason, sources, timestamp
- 所有 AI 输出必须包含 risk_level + confidence + reason + sources + timestamp

#### ⑦ Risk Level (风险等级)
- RiskLevel 枚举: LOW, MEDIUM, HIGH, CRITICAL
- 所有 Agent 输出必须标注风险等级

#### ⑧ Task State Machine (任务状态机)
- TaskStatus: PENDING, RUNNING, RETRY, COMPLETED, FAILED, CANCELLED
- Task 自动重试机制（max_retries=3）
- Scheduler 可直接使用

#### ⑨ Workflow Pipeline (工作流引擎)
- WorkflowPipeline 按步骤执行：Scheduler → Market → News → Macro → Fund → Research → Risk → Strategy → Portfolio → Report
- 自动中止失败步骤

#### ⑩ Document (文档完善)
- docs/roadmap.md - 12 阶段路线图
- docs/coding-style.md - 编码规范（含 Git Commit 规范）
- docs/workflow.md - 工作流文档
- docs/security.md - 安全规范
- docs/performance.md - 性能优化
- docs/deployment.md - 部署文档

#### ⑪ 编码规范增强
- Git Commit 规范: feat/fix/docs/test/refactor/perf/style/build/ci
- Token 节省策略：禁止重复生成已有文件，仅输出 Diff/Patch
- AI 自检机制：每模块完成后自动运行 ruff + mypy + pytest + coverage
- 统一异常处理增强

#### 测试
- 新增 9 个测试，共 16 个全部通过
- MessageBus 事件通信测试
- Domain Schema 序列化测试
- Agent 新接口测试
- 覆盖率：58%（骨架代码）

### Notes

- V2 补充了 14 项关键架构约束
- 更适合 AI Agent 长期自主开发，防止架构漂移
- 遵循企业级 Clean Architecture 原则

## [0.1.0] - 2026-07-20

### Added

#### 项目初始化
- 项目整体架构设计
- 目录结构搭建
- Docker 基础环境配置（PostgreSQL 16 + Redis 7）
- 开发环境配置（pyproject.toml, .env.example, .gitignore）

#### 数据库设计
- 完整 ER 设计，13 个核心表
- SQLAlchemy 2.0 异步 ORM 模型
- Alembic 数据库迁移配置
- 支持：用户、基金、净值、行情、持仓、新闻、公告、分析、建议、组合、报告、风控、日志

#### API 规划
- RESTful API v1 设计
- 8 大端点模块：认证、基金、组合、分析、AI建议、报告、系统
- FastAPI 异步路由注册
- Swagger/ReDoc 自动文档

#### Multi-Agent 系统
- 消息驱动的 Agent 架构
- 基础 Agent 抽象类（BaseAgent）
- 14 个 Agent 接口定义：
  - ManagerAgent - 任务调度
  - MarketAgent - 市场分析
  - NewsAgent - 新闻分析
  - MacroAgent - 宏观经济
  - FundAgent - 基金分析
  - ResearchAgent - 深度研究
  - PolicyAgent - 政策分析
  - SentimentAgent - 情绪分析
  - StrategyAgent - 策略制定
  - RiskAgent - 风险控制
  - PortfolioAgent - 组合管理
  - ReportAgent - 报告生成
  - LearningAgent - 持续学习
  - SchedulerAgent - 定时调度

#### 文档
- README.md - 项目说明
- CHANGELOG.md - 变更记录
- docs/architecture.md - 架构文档
- docs/database.md - 数据库设计文档
- docs/api.md - API 规划文档
- docs/agent.md - Agent 架构文档

#### 测试
- pytest 配置（异步支持、覆盖率）
- 基础 Agent 通信测试
- Fund 模型 CRUD 测试
- API 健康检查测试
- 测试数据库 fixture（SQLite）

### Notes

- 遵循企业级开发流程
- 模块化、可扩展架构设计
- 所有模型和 API 均为骨架代码，等待下一阶段实现具体业务逻辑
