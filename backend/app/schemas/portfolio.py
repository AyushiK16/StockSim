from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer


Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class HoldingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    symbol: str
    quantity: int
    avg_cost: Money


class PortfolioResponse(BaseModel):
    cash_balance: Money
    holdings: list[HoldingResponse]
