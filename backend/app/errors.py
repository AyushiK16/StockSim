class AppError(Exception):
    status_code = 500
    code = "APP_ERROR"
    default_message = "An application error occurred."

    def __init__(self, message: str | None = None):
        self.message = self.default_message if message is None else message
        super().__init__(self.message)


class TickerNotFound(AppError):
    status_code = 404
    code = "TICKER_NOT_FOUND"
    default_message = "The requested stock ticker was not found."


class MarketDataUnavailable(AppError):
    status_code = 503
    code = "MARKET_DATA_UNAVAILABLE"
    default_message = "Market data is currently unavailable."


class InsufficientFunds(AppError):
    status_code = 400
    code = "INSUFFICIENT_FUNDS"
    default_message = "There are insufficient funds for this trade."


class InsufficientShares(AppError):
    status_code = 400
    code = "INSUFFICIENT_SHARES"
    default_message = "There are insufficient shares for this trade."


class OrderNotFound(AppError):
    status_code = 404
    code = "ORDER_NOT_FOUND"
    default_message = "The requested order was not found."


class OrderConflict(AppError):
    status_code = 409
    code = "ORDER_NOT_OPEN"
    default_message = "Only an open order can be cancelled."


class CurrencyMismatch(AppError):
    status_code = 400
    code = "CURRENCY_MISMATCH"
    default_message = "Stock and wallet currencies must match; currency conversion is not supported."
