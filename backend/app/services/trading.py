from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import CurrencyMismatch, InsufficientFunds, InsufficientShares, MarketDataUnavailable, OrderConflict, OrderNotFound
from app.models import Holding, Order, Stock, Transaction, User, utc_now
from app.schemas.trading import OrderRequest
from app.services import market
from app.services.portfolio import account, holding_cost, money, record_snapshot, reservations, serialized_write, valued_holdings


def order_response(order: Order, ticker: str) -> dict:
    return {
        "id": order.id, "ticker": ticker, "transaction_type": order.transaction_type,
        "order_type": order.order_type, "quantity": order.quantity,
        "limit_price": order.limit_price, "status": order.status,
        "filled_price": order.filled_price, "transaction_id": order.transaction_id,
        "created_at": order.created_at, "filled_at": order.filled_at,
    }


def eligible(order: Order, price: Decimal) -> bool:
    return order.order_type == "MARKET" or (
        price <= order.limit_price if order.transaction_type == "BUY" else price >= order.limit_price
    )


def check_available(db, portfolio, order, price):
    reserved_cash, reserved_shares = reservations(db, portfolio.id, order.id)
    holding = db.scalar(select(Holding).where(
        Holding.portfolio_id == portfolio.id, Holding.stock_id == order.stock_id,
    ))
    if order.transaction_type == "BUY":
        if money(order.quantity * price) > portfolio.cash_balance - reserved_cash:
            raise InsufficientFunds("There is insufficient available cash after open-order reservations.")
    elif holding is None or order.quantity > holding.quantity - reserved_shares.get(order.stock_id, 0):
        raise InsufficientShares("There are insufficient available shares after open-order reservations.")
    return holding


def fill(db, portfolio, order, price):
    holding = check_available(db, portfolio, order, price)
    amount = money(order.quantity * price)
    realized = None
    if order.transaction_type == "BUY":
        portfolio.cash_balance = money(portfolio.cash_balance - amount)
        if holding is None:
            db.add(Holding(portfolio_id=portfolio.id, stock_id=order.stock_id,
                           quantity=order.quantity, average_price=price, cost_basis=amount))
        else:
            new_cost = holding_cost(holding) + amount
            holding.average_price = money(new_cost / (holding.quantity + order.quantity))
            holding.cost_basis = new_cost
            holding.quantity += order.quantity
    else:
        cost = holding_cost(holding)
        sold_cost = cost if holding.quantity == order.quantity else money(cost * order.quantity / holding.quantity)
        realized = amount - sold_cost
        portfolio.cash_balance = money(portfolio.cash_balance + amount)
        if holding.quantity == order.quantity:
            db.delete(holding)
        else:
            holding.quantity -= order.quantity
            holding.cost_basis = cost - sold_cost
    trade = Transaction(
        portfolio_id=portfolio.id, stock_id=order.stock_id,
        transaction_type=order.transaction_type, quantity=order.quantity,
        price=price, total_amount=amount, realized_profit_loss=realized,
    )
    db.add(trade)
    db.flush()
    order.status = "FILLED"
    order.filled_price = price
    order.transaction_id = trade.id
    order.filled_at = utc_now()
    db.add(order)
    db.flush()
    record_snapshot(db, portfolio)


def create_order(db: Session, user: User, request: OrderRequest) -> dict:
    user_id = user.id
    with serialized_write(db):
        portfolio = account(db, user_id)
        quote = market.get_quote(db, request.ticker)
        if quote["currency"] != portfolio.currency:
            raise CurrencyMismatch()
        if not quote["can_trade"]:
            raise MarketDataUnavailable(quote.get("notice") or "This quote is not available for execution.")
        price = money(Decimal(str(quote["current_price"])))
        order = Order(
            portfolio_id=portfolio.id, stock_id=quote["id"],
            transaction_type=request.transaction_type, order_type=request.order_type,
            quantity=request.quantity, limit_price=request.limit_price, status="OPEN",
            created_at=utc_now(),
        )
        if eligible(order, price):
            fill(db, portfolio, order, price)
        else:
            check_available(db, portfolio, order, order.limit_price)
            db.add(order)
            db.flush()
        result = order_response(order, request.ticker)
    return result


def get_orders(db: Session, user: User) -> list[dict]:
    rows = db.execute(select(Order, Stock.ticker).join(Stock).where(
        Order.portfolio_id == account(db, user.id).id,
    ).order_by(Order.created_at.desc(), Order.id.desc())).all()
    return [order_response(order, ticker) for order, ticker in rows]


def cancel_order(db: Session, user: User, order_id: int) -> dict:
    user_id = user.id
    with serialized_write(db):
        portfolio = account(db, user_id)
        order = db.scalar(select(Order).where(Order.id == order_id, Order.portfolio_id == portfolio.id))
        if order is None:
            raise OrderNotFound()
        if order.status != "OPEN":
            raise OrderConflict()
        order.status = "CANCELLED"
        db.flush()
        result = order_response(order, db.get(Stock, order.stock_id).ticker)
    return result


def process_orders(db: Session, user: User) -> dict:
    user_id = user.id
    filled_ids = []
    notices = []
    with serialized_write(db):
        portfolio = account(db, user_id)
        orders = db.scalars(select(Order).where(
            Order.portfolio_id == portfolio.id, Order.status == "OPEN",
        ).order_by(Order.created_at, Order.id)).all()
        held_ids = set(db.scalars(select(Holding.stock_id).where(Holding.portfolio_id == portfolio.id)))
        relevant_ids = held_ids | {order.stock_id for order in orders}
        quotes = {}
        for stock in db.scalars(select(Stock).where(Stock.id.in_(relevant_ids)).order_by(Stock.ticker)):
            try:
                quote = market.get_quote(db, stock.ticker)
                quotes[stock.id] = quote
                if quote.get("notice"):
                    notices.append(f"{stock.ticker}: {quote['notice']}")
                if not quote["can_trade"] and not quote.get("notice"):
                    notices.append(f"{stock.ticker}: Quote unavailable for execution; open orders skipped.")
            except MarketDataUnavailable as exc:
                notices.append(f"{stock.ticker}: {exc.message}")
        db.flush()
        # Every fill must include a complete, genuine account observation. If an
        # existing holding cannot be valued, preserve all orders and explain why.
        try:
            valued_holdings(db, portfolio.id)
        except MarketDataUnavailable as exc:
            notices.append(f"Account observation unavailable; no orders processed. {exc.message}")
            return {"filled_order_ids": [], "notices": list(dict.fromkeys(notices))}
        for order in orders:
            quote = quotes.get(order.stock_id)
            if quote is None or not quote["can_trade"]:
                continue
            if quote["currency"] != portfolio.currency:
                notices.append(f"{quote['ticker']}: {CurrencyMismatch.default_message}")
                continue
            price = money(Decimal(str(quote["current_price"])))
            if eligible(order, price):
                fill(db, portfolio, order, price)
                filled_ids.append(order.id)
        if not filled_ids:
            record_snapshot(db, portfolio)
    return {"filled_order_ids": filled_ids, "notices": list(dict.fromkeys(notices))}
