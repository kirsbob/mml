from __future__ import annotations

from src.agent.fund import FundAgent
from src.agent.learning import LearningAgent
from src.agent.macro import MacroAgent
from src.agent.manager import ManagerAgent
from src.agent.market import MarketAgent
from src.agent.news import NewsAgent
from src.agent.policy import PolicyAgent
from src.agent.portfolio import PortfolioAgent
from src.agent.report import ReportAgent
from src.agent.research import ResearchAgent
from src.agent.risk import RiskAgent
from src.agent.scheduler import SchedulerAgent
from src.agent.sentiment import SentimentAgent
from src.agent.strategy import StrategyAgent


def build_manager_agent() -> ManagerAgent:
    manager = ManagerAgent()
    for agent in [
        MarketAgent(),
        NewsAgent(),
        MacroAgent(),
        FundAgent(),
        PolicyAgent(),
        SentimentAgent(),
        ResearchAgent(),
        RiskAgent(),
        StrategyAgent(),
        PortfolioAgent(),
        ReportAgent(),
        LearningAgent(),
        SchedulerAgent(),
    ]:
        manager.register_agent(agent)
    return manager
