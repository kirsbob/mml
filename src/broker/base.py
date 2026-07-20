from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol


@dataclass
class OrderInstruction:
    fund_id: int
    fund_code: str
    fund_name: str
    direction: str  # buy / sell
    shares: Decimal
    estimated_price: Decimal
    estimated_amount: Decimal
    reason: str = ""
    priority: str = "medium"  # high / medium / low
    status: str = "pending"  # pending / executed / skipped
    executed_at: str | None = None
    notes: str = ""


class Broker(Protocol):
    async def place_order(
        self,
        user_id: int,
        fund_id: int,
        direction: str,
        shares: Decimal,
        order_type: str = "market",
        limit_price: Decimal | None = None,
    ) -> dict[str, Any]:
        ...

    async def cancel_order(self, order_id: int, user_id: int) -> bool:
        ...

    async def get_pending_instructions(self, user_id: int) -> list[OrderInstruction]:
        ...

    async def mark_instruction_executed(self, instruction_id: int) -> bool:
        ...
