from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.database import async_session_factory, get_engine
from src.llm.base import LLMProvider
from src.llm.factory import get_llm_provider
from src.message_bus.message_bus import MessageBus, get_message_bus
from src.plugins.registry import PluginRegistry, get_plugin_registry
from src.repository.advice_repository import AIAdviceRepository, RebalanceAdviceRepository
from src.repository.analysis_repository import (
    FundAnalysisRepository,
    MacroAnalysisRepository,
    MarketAnalysisRepository,
)
from src.repository.announcement_repository import AnnouncementRepository
from src.repository.fund_repository import FundRepository
from src.repository.holding_repository import HoldingHistoryRepository, HoldingRepository
from src.repository.log_repository import SystemLogRepository
from src.repository.market_repository import MarketIndexHistoryRepository, MarketIndexRepository
from src.repository.nav_repository import NavHistoryRepository
from src.repository.news_repository import NewsAnalysisRepository, NewsRepository
from src.repository.portfolio_repository import PortfolioFundRepository, PortfolioRepository
from src.repository.report_repository import ReportRepository
from src.repository.risk_repository import RiskAlertRepository, RiskRuleRepository
from src.repository.user_repository import UserRepository
from src.services.analysis_service import AnalysisService
from src.services.cache_service import CacheService
from src.services.fund_service import FundService
from src.services.market_service import MarketService
from src.services.news_service import NewsService
from src.services.portfolio_service import PortfolioService
from src.services.report_service import ReportService
from src.services.risk_service import RiskService
from src.services.user_service import UserService
from src.services.pipeline_service import PipelineService
from src.notification.service import NotificationService
from src.notification.sender import get_email_sender
from src.agent.builder import build_manager_agent
from src.agent.manager import ManagerAgent
from src.agent.summary_agent import SummaryAgent
from src.analysis import AnalysisEngine, RebalanceEngine, ReportGenerator, RiskEngine
from src.broker.manual import ManualBroker, PendingOrderRepository
from src.data.coordinator import DataCoordinator
from src.learning.optimizer import ParameterOptimizer
from src.learning.performance import PerformanceTracker
from src.learning.suggestions import SuggestionEngine
from src.trading.engine import TradingEngine
from src.trading.repositories import (
    SimulatedAccountRepository,
    SimulatedOrderRepository,
    SimulatedPositionRepository,
)


class DIContainer:
    def __init__(self) -> None:
        self._instances: dict[str, Any] = {}

    async def get_engine(self):
        return await get_engine()

    def get_llm(self) -> LLMProvider:
        return self._get_or_create("llm", get_llm_provider)

    def get_message_bus(self) -> MessageBus:
        return self._get_or_create("message_bus", get_message_bus)

    def get_plugin_registry(self) -> PluginRegistry:
        return self._get_or_create("plugin_registry", get_plugin_registry)

    def get_cache(self) -> CacheService:
        return self._get_or_create("cache", CacheService)

    async def _get_session(self) -> AsyncSession:
        if "db_session" not in self._instances:
            engine = await get_engine()
            self._instances["db_session"] = async_session_factory(bind=engine)
        return self._instances["db_session"]

    async def get_fund_repo(self) -> FundRepository:
        return FundRepository(await self._get_session())

    async def get_user_repo(self) -> UserRepository:
        return UserRepository(await self._get_session())

    async def get_nav_repo(self) -> NavHistoryRepository:
        return NavHistoryRepository(await self._get_session())

    async def get_index_repo(self) -> MarketIndexRepository:
        return MarketIndexRepository(await self._get_session())

    async def get_market_history_repo(self) -> MarketIndexHistoryRepository:
        return MarketIndexHistoryRepository(await self._get_session())

    async def get_holding_repo(self) -> HoldingRepository:
        return HoldingRepository(await self._get_session())

    async def get_holding_history_repo(self) -> HoldingHistoryRepository:
        return HoldingHistoryRepository(await self._get_session())

    async def get_news_repo(self) -> NewsRepository:
        return NewsRepository(await self._get_session())

    async def get_news_analysis_repo(self) -> NewsAnalysisRepository:
        return NewsAnalysisRepository(await self._get_session())

    async def get_announcement_repo(self) -> AnnouncementRepository:
        return AnnouncementRepository(await self._get_session())

    async def get_risk_engine(self) -> RiskEngine:
        return RiskEngine(
            await self.get_risk_rule_repo(),
            await self.get_risk_alert_repo(),
        )

    async def get_rebalance_engine(self) -> RebalanceEngine:
        return RebalanceEngine(
            await self.get_fund_repo(),
            await self.get_nav_repo(),
        )

    async def get_fund_analysis_repo(self) -> FundAnalysisRepository:
        return FundAnalysisRepository(await self._get_session())

    async def get_market_analysis_repo(self) -> MarketAnalysisRepository:
        return MarketAnalysisRepository(await self._get_session())

    async def get_macro_analysis_repo(self) -> MacroAnalysisRepository:
        return MacroAnalysisRepository(await self._get_session())

    async def get_advice_repo(self) -> AIAdviceRepository:
        return AIAdviceRepository(await self._get_session())

    async def get_rebalance_advice_repo(self) -> RebalanceAdviceRepository:
        return RebalanceAdviceRepository(await self._get_session())

    async def get_portfolio_repo(self) -> PortfolioRepository:
        return PortfolioRepository(await self._get_session())

    async def get_portfolio_fund_repo(self) -> PortfolioFundRepository:
        return PortfolioFundRepository(await self._get_session())

    async def get_report_repo(self) -> ReportRepository:
        return ReportRepository(await self._get_session())

    async def get_risk_rule_repo(self) -> RiskRuleRepository:
        return RiskRuleRepository(await self._get_session())

    async def get_risk_alert_repo(self) -> RiskAlertRepository:
        return RiskAlertRepository(await self._get_session())

    async def get_log_repo(self) -> SystemLogRepository:
        return SystemLogRepository(await self._get_session())

    async def get_fund_service(self) -> FundService:
        return FundService(
            await self.get_fund_repo(),
            await self.get_nav_repo(),
            self.get_cache(),
        )

    async def get_market_service(self) -> MarketService:
        return MarketService(
            await self.get_index_repo(),
            await self.get_market_history_repo(),
            self.get_cache(),
        )

    async def get_news_service(self) -> NewsService:
        return NewsService(
            await self.get_news_repo(),
            await self.get_news_analysis_repo(),
            self.get_cache(),
        )

    async def get_analysis_engine(self) -> AnalysisEngine:
        return AnalysisEngine(
            await self.get_nav_repo(),
            await self.get_fund_analysis_repo(),
            risk_engine=await self.get_risk_engine(),
        )

    async def get_analysis_service(self) -> AnalysisService:
        return AnalysisService(
            await self.get_fund_analysis_repo(),
            await self.get_market_analysis_repo(),
            await self.get_macro_analysis_repo(),
            await self.get_fund_repo(),
            self.get_cache(),
        )

    async def get_portfolio_service(self) -> PortfolioService:
        return PortfolioService(
            await self.get_portfolio_repo(),
            await self.get_portfolio_fund_repo(),
            await self.get_holding_repo(),
            await self.get_holding_history_repo(),
            self.get_cache(),
        )

    async def get_report_generator(self) -> ReportGenerator:
        return ReportGenerator(
            await self.get_report_repo(),
            await self.get_fund_repo(),
            await self.get_fund_analysis_repo(),
            await self.get_portfolio_repo(),
            await self.get_portfolio_fund_repo(),
            await self.get_risk_alert_repo(),
            await self.get_rebalance_engine(),
            await self.get_nav_repo(),
        )

    async def get_report_service(self) -> ReportService:
        return ReportService(
            await self.get_report_repo(),
            self.get_cache(),
        )

    async def get_risk_service(self) -> RiskService:
        return RiskService(
            await self.get_risk_rule_repo(),
            await self.get_risk_alert_repo(),
            self.get_cache(),
        )

    async def get_user_service(self) -> UserService:
        return UserService(await self.get_user_repo())

    async def get_data_coordinator(self) -> DataCoordinator:
        engine = await get_engine()
        return DataCoordinator(
            await self.get_fund_repo(),
            await self.get_nav_repo(),
            await self.get_index_repo(),
            await self.get_market_history_repo(),
            session_factory=lambda: async_session_factory(bind=engine),
            standardize=True,
        )

    async def get_trading_engine(self) -> TradingEngine:
        return TradingEngine(
            SimulatedAccountRepository(await self._get_session()),
            SimulatedPositionRepository(await self._get_session()),
            SimulatedOrderRepository(await self._get_session()),
            await self.get_nav_repo(),
        )

    async def get_pending_order_repo(self) -> PendingOrderRepository:
        return PendingOrderRepository(await self._get_session())

    async def get_manual_broker(self) -> ManualBroker:
        return ManualBroker(
            session_factory=None,
            pending_repo=await self.get_pending_order_repo(),
            nav_repo=await self.get_nav_repo(),
            trading_engine=await self.get_trading_engine(),
        )

    async def get_performance_tracker(self) -> PerformanceTracker:
        return PerformanceTracker()

    async def get_parameter_optimizer(self) -> ParameterOptimizer:
        return ParameterOptimizer(await self.get_performance_tracker())

    async def get_suggestion_engine(self) -> SuggestionEngine:
        return SuggestionEngine(
            await self.get_performance_tracker(),
            await self.get_parameter_optimizer(),
        )

    def get_notification_service(self) -> NotificationService:
        if "notification_service" not in self._instances:
            self._instances["notification_service"] = NotificationService(
                sender=get_email_sender(),
            )
        return self._instances["notification_service"]

    def get_summary_agent(self) -> SummaryAgent:
        if "summary_agent" not in self._instances:
            import logging

            from src.llm.base import LLMProvider

            llm: LLMProvider | None = None
            try:
                provider = self.get_llm()
                if provider and settings.ai_provider in ("deepseek", "openai", "qwen"):
                    api_key = getattr(settings, f"{settings.ai_provider}_api_key", "")
                    if api_key:
                        llm = provider
            except Exception as exc:
                logging.getLogger(__name__).info("LLM provider unavailable (%s); using rule-based summary", exc)
                llm = None
            self._instances["summary_agent"] = SummaryAgent(llm=llm)
        return self._instances["summary_agent"]

    def get_manager_agent(self) -> ManagerAgent:
        if "manager_agent" not in self._instances:
            self._instances["manager_agent"] = build_manager_agent()
        return self._instances["manager_agent"]

    async def get_pipeline_service(self) -> PipelineService:
        return PipelineService(
            coordinator=await self.get_data_coordinator(),
            analysis_engine=await self.get_analysis_engine(),
            trading_engine=await self.get_trading_engine(),
            performance_tracker=await self.get_performance_tracker(),
            parameter_optimizer=await self.get_parameter_optimizer(),
            suggestion_engine=await self.get_suggestion_engine(),
            notification=self.get_notification_service(),
            summary_agent=self.get_summary_agent(),
            fund_repo=await self.get_fund_repo(),
            nav_repo=await self.get_nav_repo(),
            risk_alert_repo=await self.get_risk_alert_repo(),
            risk_engine=await self.get_risk_engine(),
            manager_agent=self.get_manager_agent(),
        )

    def _get_or_create(self, key: str, factory: Any) -> Any:
        if key not in self._instances:
            self._instances[key] = factory()
        return self._instances[key]

    async def close(self) -> None:
        registry = self._instances.get("plugin_registry")
        if registry:
            await registry.close_all()
        cache = self._instances.get("cache")
        if cache:
            await cache.close()
        session = self._instances.get("db_session")
        if session:
            await session.close()


container = DIContainer()
