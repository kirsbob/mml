from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any


class EventType(str, Enum):
    MARKET_UPDATED = "market_updated"
    NEWS_UPDATED = "news_updated"
    FUND_ANALYZED = "fund_analyzed"
    PORTFOLIO_UPDATED = "portfolio_updated"
    RISK_WARNING = "risk_warning"
    DAILY_REPORT_READY = "daily_report_ready"
    WEEKLY_REPORT_READY = "weekly_report_ready"
    MONTHLY_REPORT_READY = "monthly_report_ready"
    REBALANCE_PROPOSED = "rebalance_proposed"
    MACRO_UPDATED = "macro_updated"
    SENTIMENT_UPDATED = "sentiment_updated"
    POLICY_UPDATED = "policy_updated"
    ERROR_OCCURRED = "error_occurred"


class Event:
    def __init__(
        self,
        event_type: EventType,
        data: Any = None,
        source: str = "",
    ) -> None:
        self.event_type = event_type
        self.data = data
        self.source = source
        self.timestamp = datetime.now().isoformat()
        self.event_id = f"{event_type.value}_{datetime.now().timestamp()}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "data": self.data,
            "source": self.source,
            "timestamp": self.timestamp,
        }
