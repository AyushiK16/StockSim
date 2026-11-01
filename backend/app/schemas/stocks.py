from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, PlainSerializer


Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class QuoteResponse(BaseModel):
    symbol: str
    price: Money
    change: Money
    change_pct: Money
    prev_close: Money
    fetched_at: datetime
    is_stale: bool
