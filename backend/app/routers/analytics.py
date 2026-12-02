from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deps import get_current_user, get_db
from app.errors import MarketDataUnavailable, SymbolNotFound
from app.models import Holding, Portfolio, PriceSnapshot, User
from app.services import market


router = APIRouter(prefix="/analytics", tags=["analytics"])

# Reference sector metadata aligned with Person 1's starter MOCK_PRICES tickers.
# Clearly tagged as "Sample" provenance until Person 1 publishes the shared Stock model/JSON.
TICKER_METADATA: dict[str, dict[str, str]] = {
    "AAPL": {"name": "Apple Inc.", "sector": "Information Technology", "industry": "Consumer Electronics"},
    "MSFT": {"name": "Microsoft Corporation", "sector": "Information Technology", "industry": "Enterprise Software"},
    "GOOGL": {"name": "Alphabet Inc.", "sector": "Communication Services", "industry": "Internet & Search"},
    "AMZN": {"name": "Amazon.com, Inc.", "sector": "Consumer Discretionary", "industry": "E-Commerce & Cloud"},
    "TSLA": {"name": "Tesla, Inc.", "sector": "Consumer Discretionary", "industry": "Electric Vehicles"},
    "NVDA": {"name": "NVIDIA Corporation", "sector": "Information Technology", "industry": "Semiconductors"},
    "META": {"name": "Meta Platforms, Inc.", "sector": "Communication Services", "industry": "Social Media"},
    "NFLX": {"name": "Netflix, Inc.", "sector": "Communication Services", "industry": "Streaming Entertainment"},
}

MIN_HISTORY_POINTS = 5


def _to_float(val: Decimal) -> float:
    return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _resolve_live_or_sample_price(db: Session, symbol: str, fallback: Decimal) -> tuple[Decimal, str]:
    try:
        price = market.get_latest_price(db, symbol)
        return price, "Sample"
    except (SymbolNotFound, MarketDataUnavailable):
        return fallback, "Historical"


def _build_portfolio_snapshot(db: Session, user: User) -> dict:
    portfolio = db.execute(
        select(Portfolio).where(Portfolio.user_id == user.id)
    ).scalar_one_or_none()

    if portfolio is None:
        return {
            "cash_balance": Decimal("0.00"),
            "invested_value": Decimal("0.00"),
            "current_equities_value": Decimal("0.00"),
            "total_value": Decimal("0.00"),
            "total_profit_loss": Decimal("0.00"),
            "profit_loss_percentage": Decimal("0.00"),
            "holdings": [],
            "data_source": "Sample",
        }

    holdings_rows = db.scalars(
        select(Holding)
        .where(Holding.portfolio_id == portfolio.id, Holding.quantity > 0)
        .order_by(Holding.symbol)
    ).all()

    cash_balance = Decimal(portfolio.cash_balance)
    invested_total = Decimal("0.00")
    equities_current_total = Decimal("0.00")
    enriched_holdings: list[dict] = []
    sources_used: set[str] = set()

    for h in holdings_rows:
        symbol = h.symbol.strip().upper()
        qty = Decimal(h.quantity)
        avg_price = Decimal(h.avg_cost)
        cur_price, src = _resolve_live_or_sample_price(db, symbol, avg_price)
        sources_used.add(src)

        invested_val = qty * avg_price
        current_val = qty * cur_price
        pnl = current_val - invested_val
        pnl_pct = (pnl / invested_val * Decimal("100")) if invested_val > 0 else Decimal("0.00")

        invested_total += invested_val
        equities_current_total += current_val

        meta = TICKER_METADATA.get(
            symbol,
            {"name": symbol, "sector": "Unclassified", "industry": "Unclassified"},
        )
        enriched_holdings.append(
            {
                "stock_id": h.id,
                "ticker": symbol,
                "name": meta["name"],
                "sector": meta["sector"],
                "quantity": h.quantity,
                "average_price": avg_price,
                "current_price": cur_price,
                "invested_value": invested_val,
                "current_value": current_val,
                "profit_loss": pnl,
                "profit_loss_percentage": pnl_pct,
                "data_source": src,
            }
        )

    total_value = cash_balance + equities_current_total
    total_pnl = equities_current_total - invested_total
    total_pnl_pct = (
        (total_pnl / invested_total * Decimal("100"))
        if invested_total > 0
        else Decimal("0.00")
    )

    # Calculate weights relative to total portfolio value and invested equities
    for item in enriched_holdings:
        item["portfolio_weight_pct"] = (
            (item["current_value"] / total_value * Decimal("100"))
            if total_value > 0
            else Decimal("0.00")
        )
        item["equity_weight_pct"] = (
            (item["current_value"] / equities_current_total * Decimal("100"))
            if equities_current_total > 0
            else Decimal("0.00")
        )

    return {
        "cash_balance": cash_balance,
        "invested_value": invested_total,
        "current_equities_value": equities_current_total,
        "total_value": total_value,
        "total_profit_loss": total_pnl,
        "profit_loss_percentage": total_pnl_pct,
        "holdings": enriched_holdings,
        "data_source": "Sample" if not sources_used or "Sample" in sources_used else "Historical",
    }


def _compute_diversification_and_risk_level(snapshot: dict) -> tuple[int, str]:
    holdings = snapshot["holdings"]
    equities_val = snapshot["current_equities_value"]

    if not holdings or equities_val <= 0:
        return 0, "Low (100% Cash)"

    # Herfindahl-Hirschman Index (HHI) across equity weights + sector breadth bonus
    weights = [float(h["current_value"] / equities_val) for h in holdings]
    hhi = sum(w * w for w in weights)  # 1.0 = single stock, 1/N = equal weight
    n = len(holdings)
    sectors = {h["sector"] for h in holdings}

    # Normalized diversification score (0 to 100)
    base_score = (1.0 - hhi) * 100.0
    sector_bonus = min(len(sectors) * 5.0, 20.0)
    if n == 1:
        score = 15
    else:
        score = int(round(min(100.0, max(10.0, base_score + sector_bonus))))

    max_weight = max(weights)
    if max_weight >= 0.60 or n == 1:
        risk_level = "High"
    elif max_weight >= 0.35 or len(sectors) <= 2:
        risk_level = "Moderate"
    else:
        risk_level = "Low"

    return score, risk_level


# --- Endpoints (mounted under /api -> /api/analytics/...) ---
@router.get("/portfolio")
def get_portfolio_analytics(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    snap = _build_portfolio_snapshot(db, current_user)
    div_score, risk_level = _compute_diversification_and_risk_level(snap)
    total_val = snap["total_value"]
    cash_val = snap["cash_balance"]
    eq_val = snap["current_equities_value"]

    cash_pct = _to_float((cash_val / total_val * Decimal("100")) if total_val > 0 else Decimal("0"))
    eq_pct = _to_float((eq_val / total_val * Decimal("100")) if total_val > 0 else Decimal("0"))

    return {
        "total_value": _to_float(total_val),
        "cash_balance": _to_float(cash_val),
        "invested_value": _to_float(snap["invested_value"]),
        "current_equities_value": _to_float(eq_val),
        "total_profit_loss": _to_float(snap["total_profit_loss"]),
        "profit_loss_percentage": _to_float(snap["profit_loss_percentage"]),
        "diversification_score": div_score,
        "risk_level": risk_level,
        "data_source": snap["data_source"],
        "methodology_note": (
            "Total value equals cash balance plus current equity market value. "
            "Unrealised P&L compares current equity value against cost basis (invested_value)."
        ),
        "asset_allocation": [
            {"asset_class": "Cash", "value": _to_float(cash_val), "percentage": cash_pct},
            {"asset_class": "Equities", "value": _to_float(eq_val), "percentage": eq_pct},
        ],
        "holdings": [
            {
                "stock_id": h["stock_id"],
                "ticker": h["ticker"],
                "name": h["name"],
                "sector": h["sector"],
                "quantity": h["quantity"],
                "average_price": _to_float(h["average_price"]),
                "current_price": _to_float(h["current_price"]),
                "invested_value": _to_float(h["invested_value"]),
                "current_value": _to_float(h["current_value"]),
                "profit_loss": _to_float(h["profit_loss"]),
                "profit_loss_percentage": _to_float(h["profit_loss_percentage"]),
                "portfolio_weight_pct": _to_float(h["portfolio_weight_pct"]),
                "equity_weight_pct": _to_float(h["equity_weight_pct"]),
                "data_source": h["data_source"],
            }
            for h in snap["holdings"]
        ],
    }


@router.get("/sectors")
def get_sector_allocation(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    snap = _build_portfolio_snapshot(db, current_user)
    eq_val = snap["current_equities_value"]
    total_val = snap["total_value"]

    sector_totals: dict[str, dict] = {}
    for h in snap["holdings"]:
        sec = h["sector"]
        if sec not in sector_totals:
            sector_totals[sec] = {
                "sector": sec,
                "current_value": Decimal("0.00"),
                "invested_value": Decimal("0.00"),
                "tickers": [],
            }
        sector_totals[sec]["current_value"] += h["current_value"]
        sector_totals[sec]["invested_value"] += h["invested_value"]
        sector_totals[sec]["tickers"].append(h["ticker"])

    sectors_list = []
    for sec, info in sorted(sector_totals.items(), key=lambda kv: kv[1]["current_value"], reverse=True):
        cur = info["current_value"]
        inv = info["invested_value"]
        pnl = cur - inv
        sectors_list.append(
            {
                "sector": sec,
                "current_value": _to_float(cur),
                "invested_value": _to_float(inv),
                "profit_loss": _to_float(pnl),
                "equity_allocation_pct": _to_float((cur / eq_val * Decimal("100")) if eq_val > 0 else Decimal("0")),
                "portfolio_allocation_pct": _to_float((cur / total_val * Decimal("100")) if total_val > 0 else Decimal("0")),
                "tickers": info["tickers"],
            }
        )

    return {
        "total_equities_value": _to_float(eq_val),
        "sector_count": len(sectors_list),
        "data_source": "Sample",
        "sectors": sectors_list,
    }


@router.get("/risk")
def get_risk_analysis(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    snap = _build_portfolio_snapshot(db, current_user)
    div_score, risk_level = _compute_diversification_and_risk_level(snap)
    holdings = snap["holdings"]
    eq_val = snap["current_equities_value"]

    # Generate educational risk alerts based on actual holdings and sector weights
    alerts: list[dict] = []
    if not holdings:
        alerts.append(
            {
                "risk_severity": "info",
                "affected_stock_or_sector": "Portfolio Cash",
                "explanation": "Your portfolio is currently 100% in cash with zero market exposure.",
                "educational_recommendation": (
                    "Explore the Financial Learning Hub to learn about Diversification and ETFs before placing your first simulated trade."
                ),
            }
        )
    else:
        for h in holdings:
            eq_w = float(h["equity_weight_pct"])
            if eq_w >= 50.0:
                alerts.append(
                    {
                        "risk_severity": "high",
                        "affected_stock_or_sector": h["ticker"],
                        "explanation": f"{h['ticker']} accounts for {eq_w:.1f}% of your invested equity value, creating severe single-stock concentration risk.",
                        "educational_recommendation": (
                            "Consider trimming oversized single positions or adding uncorrelated holdings so one company's earnings miss cannot dominate your returns."
                        ),
                    }
                )
            elif eq_w >= 30.0:
                alerts.append(
                    {
                        "risk_severity": "medium",
                        "affected_stock_or_sector": h["ticker"],
                        "explanation": f"{h['ticker']} makes up {eq_w:.1f}% of your invested equities.",
                        "educational_recommendation": (
                            "Monitor position sizing carefully; keeping individual stocks below 20–25% helps limit company-specific volatility."
                        ),
                    }
                )

        # Sector concentration check
        sector_weights: dict[str, float] = {}
        for h in holdings:
            sector_weights[h["sector"]] = sector_weights.get(h["sector"], 0.0) + float(h["equity_weight_pct"])
        for sec, sec_w in sector_weights.items():
            if sec_w >= 60.0:
                alerts.append(
                    {
                        "risk_severity": "high",
                        "affected_stock_or_sector": sec,
                        "explanation": f"{sec} represents {sec_w:.1f}% of your invested portfolio.",
                        "educational_recommendation": (
                            "Sector-wide downturns affect peers together. Diversifying across 3 or more distinct sectors reduces sector shock vulnerability."
                        ),
                    }
                )

        if len(holdings) == 1:
            alerts.append(
                {
                    "risk_severity": "high",
                    "affected_stock_or_sector": holdings[0]["ticker"],
                    "explanation": "Your invested capital is held in a single stock, leaving zero cross-company diversification.",
                    "educational_recommendation": (
                        "Adding stocks from different industries lowers unsystematic risk without necessarily reducing expected returns."
                    ),
                }
            )

    # Check PriceSnapshot history for Pandas/NumPy statistical risk calculations
    tickers = [h["ticker"] for h in holdings]
    history_df = pd.DataFrame()
    if tickers:
        rows = db.execute(
            select(PriceSnapshot.symbol, PriceSnapshot.fetched_at, PriceSnapshot.price)
            .where(PriceSnapshot.symbol.in_(tickers))
            .order_by(PriceSnapshot.fetched_at.asc())
        ).all()
        if rows:
            raw_df = pd.DataFrame(rows, columns=["symbol", "fetched_at", "price"])
            raw_df["price"] = raw_df["price"].astype(float)
            history_df = raw_df.pivot_table(index="fetched_at", columns="symbol", values="price").dropna()

    has_sufficient_history = len(history_df) >= MIN_HISTORY_POINTS and len(tickers) > 0

    if has_sufficient_history:
        returns_df = history_df.pct_change().dropna()
        weight_vec = np.array(
            [float(h["current_value"] / eq_val) for h in holdings if h["ticker"] in returns_df.columns],
            dtype=float,
        )
        weight_vec = weight_vec / weight_vec.sum()
        aligned_returns = returns_df[[h["ticker"] for h in holdings if h["ticker"] in returns_df.columns]]
        port_returns = aligned_returns.to_numpy() @ weight_vec

        annualized_vol = float(np.std(port_returns, ddof=1) * np.sqrt(252) * 100.0)
        cum_curve = np.cumprod(1.0 + port_returns)
        running_peak = np.maximum.accumulate(cum_curve)
        drawdowns = (cum_curve - running_peak) / running_peak
        max_drawdown_pct = float(np.min(drawdowns) * 100.0)
        var_95_pct = float(np.percentile(port_returns, 5) * 100.0)

        corr_matrix = (
            aligned_returns.corr().round(3).to_dict()
            if aligned_returns.shape[1] >= 2
            else None
        )

        metrics = {
            "annualized_volatility_pct": round(annualized_vol, 2),
            "max_drawdown_pct": round(max_drawdown_pct, 2),
            "value_at_risk_95_pct": round(var_95_pct, 2),
            "beta": None,
            "beta_note": "Benchmark series is not yet configured in the shared database, so portfolio Beta is omitted rather than fabricated.",
            "correlation_matrix": corr_matrix,
            "data_source": "Historical",
            "observations_used": int(len(history_df)),
        }
    else:
        metrics = {
            "annualized_volatility_pct": None,
            "max_drawdown_pct": None,
            "value_at_risk_95_pct": None,
            "beta": None,
            "correlation_matrix": None,
            "data_source": "Sample",
            "observations_used": int(len(history_df)),
            "insufficient_data_explanation": (
                f"Historical volatility, maximum drawdown, Beta, correlation, and Value at Risk (VaR) require at least "
                f"{MIN_HISTORY_POINTS} dated price observations across held tickers (currently found {len(history_df)}). "
                "Per StockSim data integrity rules, statistical risk metrics are not fabricated from static sample quotes."
            ),
        }

    return {
        "overall_health_score": div_score,
        "diversification_score": div_score,
        "risk_level": risk_level,
        "metrics": metrics,
        "alerts": alerts,
    }


# --- Hypothetical Scenario Simulator ---
class ScenarioRequest(BaseModel):
    scenario_type: Literal[
        "single_stock_drop",
        "sector_drop",
        "market_drop",
        "correlated_drop",
    ]
    shock_pct: float = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Percentage price change to simulate (e.g., -10 for a 10% drop)",
    )
    target_ticker: str | None = Field(
        default=None,
        description="Required when scenario_type is 'single_stock_drop'",
    )
    target_sector: str | None = Field(
        default=None,
        description="Required when scenario_type is 'sector_drop' or 'correlated_drop'",
    )


@router.post("/scenarios")
def run_scenario_simulation(
    payload: ScenarioRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    snap = _build_portfolio_snapshot(db, current_user)
    holdings = snap["holdings"]
    cash_val = snap["cash_balance"]
    baseline_total = snap["total_value"]
    shock_factor = Decimal(str(1.0 + payload.shock_pct / 100.0))

    if payload.scenario_type == "single_stock_drop" and not payload.target_ticker:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="target_ticker is required for 'single_stock_drop' scenarios.",
        )
    if payload.scenario_type in {"sector_drop", "correlated_drop"} and not payload.target_sector:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="target_sector is required for sector or correlated shock scenarios.",
        )

    target_ticker_norm = payload.target_ticker.strip().upper() if payload.target_ticker else None
    target_sector_norm = payload.target_sector.strip().lower() if payload.target_sector else None

    simulated_equities = Decimal("0.00")
    affected_positions: list[dict] = []

    for h in holdings:
        applies = False
        if payload.scenario_type == "market_drop":
            applies = True
        elif payload.scenario_type == "single_stock_drop" and h["ticker"] == target_ticker_norm:
            applies = True
        elif payload.scenario_type in {"sector_drop", "correlated_drop"} and h["sector"].lower() == target_sector_norm:
            applies = True

        before_val = h["current_value"]
        after_val = (before_val * shock_factor) if applies else before_val
        delta = after_val - before_val
        simulated_equities += after_val

        affected_positions.append(
            {
                "ticker": h["ticker"],
                "sector": h["sector"],
                "shock_applied": applies,
                "applied_shock_pct": payload.shock_pct if applies else 0.0,
                "value_before": _to_float(before_val),
                "value_after": _to_float(after_val),
                "value_change": _to_float(delta),
            }
        )

    simulated_total = cash_val + simulated_equities
    total_change = simulated_total - baseline_total
    total_change_pct = (
        (total_change / baseline_total * Decimal("100"))
        if baseline_total > 0
        else Decimal("0.00")
    )

    return {
        "is_simulation": True,
        "data_source": "Simulated",
        "disclaimer": (
            "Hypothetical stress-test simulation only. No trades were executed and your portfolio balances remain unchanged."
        ),
        "scenario": {
            "scenario_type": payload.scenario_type,
            "shock_pct": payload.shock_pct,
            "target_ticker": target_ticker_norm,
            "target_sector": payload.target_sector,
        },
        "baseline_total_value": _to_float(baseline_total),
        "simulated_total_value": _to_float(simulated_total),
        "cash_balance_unchanged": _to_float(cash_val),
        "portfolio_value_change": _to_float(total_change),
        "portfolio_value_change_pct": _to_float(total_change_pct),
        "positions": affected_positions,
    }