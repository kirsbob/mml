from __future__ import annotations

from src.analysis.engine import AnalysisEngine
from src.analysis.rebalance_engine import RebalanceEngine
from src.analysis.report_generator import ReportGenerator
from src.analysis.risk_engine import RiskEngine
from src.broker.manual import ManualBroker
from src.core.container import container
from src.learning.optimizer import ParameterOptimizer
from src.learning.performance import PerformanceTracker
from src.learning.suggestions import SuggestionEngine
from src.data.coordinator import DataCoordinator
from src.services.analysis_service import AnalysisService
from src.services.cache_service import CacheService
from src.services.fund_service import FundService
from src.services.portfolio_service import PortfolioService
from src.services.report_service import ReportService
from src.services.risk_service import RiskService
from src.services.user_service import UserService
from src.services.pipeline_service import PipelineService
from src.notification.service import NotificationService
from src.repository.nav_repository import NavHistoryRepository
from src.trading.engine import TradingEngine


async def get_fund_service() -> FundService:
    return await container.get_fund_service()


async def get_portfolio_service() -> PortfolioService:
    return await container.get_portfolio_service()


async def get_analysis_service() -> AnalysisService:
    return await container.get_analysis_service()


async def get_report_service() -> ReportService:
    return await container.get_report_service()


async def get_risk_service() -> RiskService:
    return await container.get_risk_service()


async def get_user_service() -> UserService:
    return await container.get_user_service()


async def get_risk_engine() -> RiskEngine:
    return await container.get_risk_engine()


async def get_rebalance_engine() -> RebalanceEngine:
    return await container.get_rebalance_engine()


async def get_report_generator() -> ReportGenerator:
    return await container.get_report_generator()


async def get_analysis_engine() -> AnalysisEngine:
    return await container.get_analysis_engine()


async def get_data_coordinator() -> DataCoordinator:
    return await container.get_data_coordinator()


async def get_cache() -> CacheService:
    return container.get_cache()


async def get_trading_engine() -> TradingEngine:
    return await container.get_trading_engine()


async def get_manual_broker() -> ManualBroker:
    return await container.get_manual_broker()


async def get_performance_tracker() -> PerformanceTracker:
    return await container.get_performance_tracker()


async def get_parameter_optimizer() -> ParameterOptimizer:
    return await container.get_parameter_optimizer()


async def get_suggestion_engine() -> SuggestionEngine:
    return await container.get_suggestion_engine()


async def get_pipeline_service() -> "PipelineService":
    return await container.get_pipeline_service()


async def get_notification_service() -> "NotificationService":
    return container.get_notification_service()


async def get_nav_repo() -> NavHistoryRepository:
    return await container.get_nav_repo()
