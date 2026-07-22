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
from src.llm.base import LLMProvider


def build_manager_agent(llm: LLMProvider | None = None) -> ManagerAgent:
    manager = ManagerAgent()
    for agent in [
        MarketAgent(llm=llm),
        NewsAgent(llm=llm),
        MacroAgent(llm=llm),
        FundAgent(llm=llm),
        PolicyAgent(llm=llm),
        SentimentAgent(llm=llm),
        ResearchAgent(llm=llm),
        RiskAgent(llm=llm),
        StrategyAgent(llm=llm),
        PortfolioAgent(llm=llm),
        ReportAgent(),
        LearningAgent(),
        SchedulerAgent(),
    ]:
        manager.register_agent(agent)
    return manager
