# API 规划文档

## API 版本

所有 API 以 `/api/v1/` 为前缀。

## 端点规划

### 认证 (Auth)
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /auth/login | 用户登录 |
| POST | /auth/register | 用户注册 |
| POST | /auth/refresh | 刷新Token |

### 基金 (Funds)
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /funds | 基金列表 |
| GET | /funds/search | 搜索基金 |
| GET | /funds/{code} | 基金详情 |
| GET | /funds/{code}/nav | 净值历史 |
| GET | /funds/{code}/analysis | 基金分析 |

### 组合 (Portfolios)
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /portfolios | 组合列表 |
| POST | /portfolios | 创建组合 |
| GET | /portfolios/{id} | 组合详情 |
| PUT | /portfolios/{id} | 更新组合 |
| DELETE | /portfolios/{id} | 删除组合 |
| GET | /portfolios/{id}/holdings | 持仓列表 |
| GET | /portfolios/{id}/performance | 组合表现 |

### 分析 (Analysis)
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /analysis/market | 市场分析 |
| GET | /analysis/macro | 宏观经济 |
| GET | /analysis/sector | 行业轮动 |
| GET | /analysis/sentiment | 市场情绪 |

### AI建议 (Advice)
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /advice | 建议列表 |
| GET | /advice/latest | 最新建议 |
| GET | /advice/rebalance | 调仓建议 |
| POST | /advice/ask | AI问答 |

### 报告 (Reports)
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /reports | 报告列表 |
| GET | /reports/{id} | 报告详情 |
| POST | /reports/generate | 生成报告 |
| GET | /reports/latest/{type} | 最新报告 |

### 系统 (System)
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /system/health | 健康检查 |
| GET | /system/config | 系统配置 |
| GET | /system/logs | 系统日志 |
| GET | /system/metrics | 系统指标 |
