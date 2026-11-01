class AppError(Exception):
    status_code = 500
    code = "APP_ERROR"
    default_message = "An application error occurred."

    def __init__(self, message: str | None = None):
        self.message = self.default_message if message is None else message
        super().__init__(self.message)


class SymbolNotFound(AppError):
    status_code = 404
    code = "SYMBOL_NOT_FOUND"
    default_message = "The requested stock symbol was not found."


class MarketDataUnavailable(AppError):
    status_code = 503
    code = "MARKET_DATA_UNAVAILABLE"
    default_message = "Market data is currently unavailable."


class InvalidQuantity(AppError):
    status_code = 422
    code = "INVALID_QUANTITY"
    default_message = "Quantity must be a positive integer."


class InsufficientFunds(AppError):
    status_code = 400
    code = "INSUFFICIENT_FUNDS"
    default_message = "There are insufficient funds for this trade."


class InsufficientShares(AppError):
    status_code = 400
    code = "INSUFFICIENT_SHARES"
    default_message = "There are insufficient shares for this trade."
