from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.stocks import DataSource, Money


class HoldingResponse(BaseModel):
    stock_id: int
    ticker: str
    name: str
    sector: str
    quantity: int
    reserved_quantity: int
    available_quantity: int
    average_price: Money
    current_price: Money
    previous_close: Money | None
    invested_value: Money
    current_value: Money
    profit_loss: Money
    currency: str
    data_source: DataSource


class PortfolioResponse(BaseModel):
    cash_balance: Money
    currency: str
    reserved_cash: Money
    available_cash: Money
    invested_value: Money
    current_value: Money
    total_value: Money
    realized_profit_loss: Money
    unrealized_profit_loss: Money
    total_profit_loss: Money
    profit_loss_percentage: Money
    holdings: list[HoldingResponse]


class TransactionResponse(BaseModel):
    id: int
    ticker: str
    transaction_type: str
    quantity: int
    price: Money
    total_amount: Money
    timestamp: datetime
    realized_profit_loss: Money | None


class PortfolioHistoryPoint(BaseModel):
    timestamp: datetime
    cash_balance: Money
    holdings_value: Money
    total_value: Money
    data_sources: list[DataSource]


class PortfolioHistoryResponse(BaseModel):
    currency: str
    points: list[PortfolioHistoryPoint]


class WatchlistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticker: str = Field(min_length=1, max_length=20)

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise ValueError("Ticker must not be empty.")
        return value
