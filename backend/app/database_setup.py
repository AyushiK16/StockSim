import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import MetaData, Table, inspect, select
from sqlalchemy.engine import Engine

from app.config import settings
from app.db import Base
from app.models import Holding, Portfolio, PortfolioSnapshot, PriceSnapshot, Stock, Transaction, User, utc_now


SAMPLE_STOCKS = Path(__file__).resolve().parents[2] / "data" / "stocks.json"


def initialize_database(engine: Engine) -> None:
    with engine.begin() as connection:
        # Explicit BEGIN keeps SQLite table rebuilds and their data in one transaction.
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        Base.metadata.create_all(connection)

        portfolio_columns = {column["name"] for column in inspect(connection).get_columns("portfolios")}
        if "currency" not in portfolio_columns:
            connection.exec_driver_sql("ALTER TABLE portfolios ADD COLUMN currency VARCHAR(3) NOT NULL DEFAULT 'USD'")

        stock_columns = {column["name"] for column in inspect(connection).get_columns("stocks")}
        for name, declaration in (
            ("quote_as_of", "DATETIME"),
            ("quote_fetched_at", "DATETIME"),
            ("simulation_step", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if name not in stock_columns:
                connection.exec_driver_sql(f"ALTER TABLE stocks ADD COLUMN {name} {declaration}")

        catalogue = json.loads(SAMPLE_STOCKS.read_text(), parse_float=Decimal)
        stock_ids = dict(connection.execute(select(Stock.ticker, Stock.id)).all())
        for sample in catalogue["stocks"]:
            if sample["ticker"] not in stock_ids:
                result = connection.execute(Stock.__table__.insert().values(
                    **sample,
                    currency=catalogue["currency"],
                    exchange=catalogue["exchange"],
                    data_source=catalogue["data_source"],
                ))
                stock_ids[sample["ticker"]] = result.inserted_primary_key[0]

        renamed_columns = (
            (Holding, {"avg_cost": "average_price"}),
            (Transaction, {
                "type": "transaction_type",
                "total": "total_amount",
                "realized_pl": "realized_profit_loss",
                "created_at": "timestamp",
            }),
            (PriceSnapshot, {"prev_close": "previous_close", "fetched_at": "timestamp"}),
        )
        for model, renames in renamed_columns:
            table = model.__table__
            columns = {column["name"] for column in inspect(connection).get_columns(table.name)}
            if "symbol" not in columns:
                continue

            legacy = Table(table.name, MetaData(), autoload_with=connection)
            migrated_rows = []
            for row in connection.execute(select(legacy)).mappings():
                values = dict(row)
                ticker = values.pop("symbol").strip().upper()
                if ticker not in stock_ids:
                    # Preserve unrecognized legacy holdings without inventing a current quote.
                    result = connection.execute(Stock.__table__.insert().values(
                        ticker=ticker, name=ticker, sector="Unknown",
                        currency="USD", exchange="Unknown", data_source="sample",
                    ))
                    stock_ids[ticker] = result.inserted_primary_key[0]
                values["stock_id"] = stock_ids[ticker]
                for old, new in renames.items():
                    values[new] = values.pop(old)
                for field, value in values.items():
                    if isinstance(value, datetime) and value.tzinfo is None:
                        values[field] = value.replace(tzinfo=timezone.utc)
                if model is PriceSnapshot:
                    values["data_source"] = "sample"
                migrated_rows.append(values)

            legacy.drop(connection)
            table.create(connection)
            if migrated_rows:
                connection.execute(table.insert(), migrated_rows)

        holding_columns = {column["name"] for column in inspect(connection).get_columns("holdings")}
        if "cost_basis" not in holding_columns:
            connection.exec_driver_sql("ALTER TABLE holdings ADD COLUMN cost_basis NUMERIC(14,4)")
        for row in connection.execute(select(
            Holding.id, Holding.quantity, Holding.average_price,
        ).where(Holding.cost_basis.is_(None))):
            connection.execute(Holding.__table__.update().where(Holding.id == row.id).values(
                cost_basis=(row.quantity * row.average_price).quantize(Decimal("0.0001")),
            ))

        if connection.scalar(select(User.id).where(User.id == 1)) is None:
            connection.execute(User.__table__.insert().values(id=1, email="demo@stocksim.local"))
        if connection.scalar(select(Portfolio.id).where(Portfolio.user_id == 1)) is None:
            connection.execute(Portfolio.__table__.insert().values(
                user_id=1, cash_balance=settings.STARTING_BALANCE, currency="USD",
            ))

        # Historical stock examples are separate from actual account observations.
        from app.services.market import seed_sample_history
        seed_sample_history(connection, stock_ids)

        for portfolio in connection.execute(select(Portfolio.__table__)).mappings():
            if connection.scalar(select(PortfolioSnapshot.id).where(
                PortfolioSnapshot.portfolio_id == portfolio["id"],
            ).limit(1)) is not None:
                continue
            rows = connection.execute(
                select(Holding.quantity, Stock.current_price, Stock.data_source, Stock.currency)
                .join(Stock, Holding.stock_id == Stock.id)
                .where(Holding.portfolio_id == portfolio["id"])
            ).all()
            if any(price is None or price <= 0 or currency != portfolio["currency"] for _, price, _, currency in rows):
                continue
            holdings_value = sum((quantity * price for quantity, price, _, _ in rows), Decimal("0"))
            connection.execute(PortfolioSnapshot.__table__.insert().values(
                portfolio_id=portfolio["id"], timestamp=utc_now(),
                cash_balance=portfolio["cash_balance"], holdings_value=holdings_value,
                total_value=portfolio["cash_balance"] + holdings_value,
                data_sources=sorted({source for _, _, source, _ in rows}) or ["simulated"],
            ))
