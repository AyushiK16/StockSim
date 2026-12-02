from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint, select
from sqlalchemy.orm import Mapped, mapped_column, Session

from app.db import Base, UTCDateTime
from app.deps import get_current_user, get_db
from app import models
from app.models import User


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


# Use shared models once Person 1 adds them to app.models; otherwise bind cleanly to shared Base.
if hasattr(models, "LearningProgress"):
    LearningProgress = models.LearningProgress
else:
    class LearningProgress(Base):  # type: ignore[no-redef]
        __tablename__ = "learning_progress"
        __table_args__ = (UniqueConstraint("user_id", "lesson_id", name="uq_user_lesson"),)

        id: Mapped[int] = mapped_column(primary_key=True)
        user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
        lesson_id: Mapped[str] = mapped_column(String(64), index=True)
        completed: Mapped[bool] = mapped_column(Boolean, default=True)
        completed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_utc_now)


if hasattr(models, "QuizAttempt"):
    QuizAttempt = models.QuizAttempt
else:
    class QuizAttempt(Base):  # type: ignore[no-redef]
        __tablename__ = "quiz_attempts"

        id: Mapped[int] = mapped_column(primary_key=True)
        user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
        lesson_id: Mapped[str] = mapped_column(String(64), index=True)
        score: Mapped[int] = mapped_column(Integer)
        total_questions: Mapped[int] = mapped_column(Integer)
        submitted_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_utc_now)


router = APIRouter(prefix="/learning", tags=["learning"])


# --- 15 Beginner Financial Lessons ---
LESSONS: list[dict] = [
    {
        "id": "nse-and-bse",
        "order": 1,
        "title": "NSE and BSE",
        "category": "Market Foundations",
        "difficulty": "Beginner",
        "estimated_minutes": 3,
        "summary": "Understand India's two primary stock exchanges and how shares are bought and sold electronically.",
        "content": (
            "The National Stock Exchange (NSE) and the Bombay Stock Exchange (BSE) are India's two main stock exchanges. "
            "BSE, established in 1875, is Asia's oldest exchange and tracks the SENSEX (30 major companies). "
            "NSE, started in 1992, pioneered fully electronic screen-based trading in India and tracks the NIFTY 50 (50 large companies). "
            "Both exchanges are regulated by SEBI (Securities and Exchange Board of India) to ensure fair and transparent trading."
        ),
        "key_takeaway": "NSE (NIFTY 50) and BSE (SENSEX) are regulated marketplaces where buyers and sellers trade company shares.",
    },
    {
        "id": "stock-tickers",
        "order": 2,
        "title": "Stock Tickers",
        "category": "Market Foundations",
        "difficulty": "Beginner",
        "estimated_minutes": 2,
        "summary": "Learn how unique ticker symbols identify publicly listed companies on an exchange.",
        "content": (
            "A stock ticker (or symbol) is a short, unique alphabetic code assigned to a publicly traded company on an exchange. "
            "For example, AAPL represents Apple Inc., MSFT represents Microsoft, and RELIANCE represents Reliance Industries on NSE. "
            "Tickers prevent confusion between companies with similar names and allow traders to look up quotes and place orders rapidly."
        ),
        "key_takeaway": "A ticker symbol is a company's unique shorthand ID on a stock exchange.",
    },
    {
        "id": "last-traded-price",
        "order": 3,
        "title": "Last Traded Price (LTP)",
        "category": "Pricing & Quotes",
        "difficulty": "Beginner",
        "estimated_minutes": 2,
        "summary": "What LTP means and how it differs from previous close and intraday highs or lows.",
        "content": (
            "The Last Traded Price (LTP) is the exact price at which the most recent buy and sell order matched on the exchange. "
            "Because trades happen continuously during market hours, LTP updates in real time. "
            "Comparing LTP to the Previous Close price shows whether a stock is currently up or down for the trading day."
        ),
        "key_takeaway": "LTP is the price of the most recent completed trade, not necessarily the price your next order will get.",
    },
    {
        "id": "market-orders",
        "order": 4,
        "title": "Market Orders",
        "category": "Order Types",
        "difficulty": "Beginner",
        "estimated_minutes": 3,
        "summary": "Execute trades immediately at the best currently available market price.",
        "content": (
            "A market order instructs your broker to buy or sell a stock immediately at the best price currently available in the order book. "
            "Market orders prioritize speed and certainty of execution over price control. "
            "In fast-moving markets, the final execution price may differ slightly from the displayed LTP—a difference called slippage."
        ),
        "key_takeaway": "Use a market order when immediate execution matters more than locking in an exact price.",
    },
    {
        "id": "limit-orders",
        "order": 5,
        "title": "Limit Orders",
        "category": "Order Types",
        "difficulty": "Beginner",
        "estimated_minutes": 3,
        "summary": "Control the maximum price you pay or minimum price you accept when trading.",
        "content": (
            "A limit order lets you set the exact price boundary for your trade. "
            "A Buy Limit order executes only at your limit price or lower; a Sell Limit order executes only at your limit price or higher. "
            "While limit orders protect you from unfavorable price swings, execution is not guaranteed if the market never reaches your price."
        ),
        "key_takeaway": "Limit orders guarantee your price boundary, but the order stays pending until the market reaches that price.",
    },
    {
        "id": "bid-and-ask-prices",
        "order": 6,
        "title": "Bid and Ask Prices",
        "category": "Pricing & Quotes",
        "difficulty": "Beginner",
        "estimated_minutes": 3,
        "summary": "Decode the order book spread between buyers' bids and sellers' asks.",
        "content": (
            "The Bid price is the highest price a buyer is currently willing to pay for a share, while the Ask (or Offer) price is the lowest price a seller is willing to accept. "
            "The gap between them is called the Bid-Ask Spread. "
            "Highly liquid stocks traded by millions of participants have narrow spreads, whereas thinly traded stocks have wider spreads."
        ),
        "key_takeaway": "Buyers pay the Ask, sellers receive the Bid, and a tight spread indicates high liquidity.",
    },
    {
        "id": "bull-and-bear-markets",
        "order": 7,
        "title": "Bull and Bear Markets",
        "category": "Market Cycles",
        "difficulty": "Beginner",
        "estimated_minutes": 3,
        "summary": "Recognize broad market regimes driven by investor confidence and economic trends.",
        "content": (
            "A Bull Market describes a sustained period of rising stock prices (typically a 20% or greater rise from recent lows), supported by strong corporate earnings and investor optimism. "
            "A Bear Market describes a prolonged decline of 20% or more from recent highs, often accompanied by economic slowdowns and pessimism. "
            "Both phases are natural parts of long-term market cycles."
        ),
        "key_takeaway": "Bull markets reflect sustained upward trends; bear markets reflect sustained downturns of 20% or more.",
    },
    {
        "id": "market-capitalisation",
        "order": 8,
        "title": "Market Capitalisation",
        "category": "Company Valuation",
        "difficulty": "Beginner",
        "estimated_minutes": 3,
        "summary": "Measure a company's total market size and distinguish Large-Cap, Mid-Cap, and Small-Cap stocks.",
        "content": (
            "Market Capitalisation (Market Cap) equals Current Share Price multiplied by Total Outstanding Shares. "
            "It represents the total value the stock market assigns to a company—not just the price of a single share. "
            "Companies are commonly grouped into Large-Cap (established market leaders), Mid-Cap (growing businesses), and Small-Cap (smaller, higher-volatility companies)."
        ),
        "key_takeaway": "Market Cap = Share Price × Total Shares; a high share price alone does not make a company 'large'.",
    },
    {
        "id": "pe-ratio",
        "order": 9,
        "title": "P/E Ratio",
        "category": "Company Valuation",
        "difficulty": "Beginner",
        "estimated_minutes": 4,
        "summary": "Evaluate how much investors pay for every unit of a company's annual earnings.",
        "content": (
            "The Price-to-Earnings (P/E) ratio is calculated as Market Price per Share divided by Earnings Per Share (EPS). "
            "A P/E of 20 means investors are paying ₹20 (or $20) for every ₹1 (or $1) of annual profit. "
            "A high P/E can indicate high expected future growth or overvaluation, so P/E ratios are best compared against companies within the same sector."
        ),
        "key_takeaway": "P/E compares share price to earnings and is most meaningful when comparing peers in the same industry.",
    },
    {
        "id": "diversification",
        "order": 10,
        "title": "Diversification",
        "category": "Portfolio & Risk",
        "difficulty": "Beginner",
        "estimated_minutes": 4,
        "summary": "Reduce company-specific risk by spreading investments across multiple stocks and sectors.",
        "content": (
            "Diversification means spreading your capital across different companies, sectors, and asset classes so that a sharp drop in one holding does not wipe out your entire portfolio. "
            "If 80% of your money sits in a single stock or one sector, a single earnings miss or regulatory shock can cause severe losses. "
            "Diversification reduces unsystematic (company-specific) risk, though it cannot eliminate broad market risk."
        ),
        "key_takeaway": "Avoid concentrating too much capital in one stock or sector—spread exposure across uncorrelated industries.",
    },
    {
        "id": "volatility",
        "order": 11,
        "title": "Volatility",
        "category": "Portfolio & Risk",
        "difficulty": "Beginner",
        "estimated_minutes": 4,
        "summary": "Understand how wide price swings are measured using standard deviation of returns.",
        "content": (
            "Volatility measures how dramatically a stock's or portfolio's price fluctuates over time. "
            "Mathematically, analysts measure historical volatility using the standard deviation of daily returns (often annualized by multiplying by √252 trading days). "
            "High-volatility assets offer larger short-term price swings in both directions, requiring careful position sizing."
        ),
        "key_takeaway": "Volatility measures the size of price fluctuations, not whether prices will go up or down.",
    },
    {
        "id": "risk-and-return",
        "order": 12,
        "title": "Risk and Return",
        "category": "Portfolio & Risk",
        "difficulty": "Beginner",
        "estimated_minutes": 3,
        "summary": "Explore the trade-off between potential investment gains and the possibility of loss.",
        "content": (
            "In financial markets, higher potential returns generally require accepting higher risk of short-term price swings or capital loss. "
            "Government bonds and cash carry lower risk and modest returns, while equities carry higher volatility with higher long-term growth potential. "
            "Smart portfolio construction aims to earn the best return for a level of risk you can comfortably tolerate—not to take blind risks."
        ),
        "key_takeaway": "Higher expected returns come with higher uncertainty; align portfolio risk with your time horizon.",
    },
    {
        "id": "mutual-funds-and-etfs",
        "order": 13,
        "title": "Mutual Funds and ETFs",
        "category": "Investment Vehicles",
        "difficulty": "Beginner",
        "estimated_minutes": 4,
        "summary": "Compare pooled investment funds and exchange-traded index funds for instant diversification.",
        "content": (
            "Both Mutual Funds and Exchange-Traded Funds (ETFs) pool money from many investors to buy a diversified basket of stocks or bonds. "
            "Mutual funds are priced once daily after market close based on Net Asset Value (NAV). "
            "ETFs trade directly on stock exchanges throughout the day like individual stocks, often tracking an index like the NIFTY 50 or S&P 500 with low expense ratios."
        ),
        "key_takeaway": "Mutual funds price once a day at NAV; ETFs trade live on exchanges like stocks and offer instant diversification.",
    },
    {
        "id": "fundamental-analysis",
        "order": 14,
        "title": "Fundamental Analysis",
        "category": "Analysis Methods",
        "difficulty": "Beginner",
        "estimated_minutes": 4,
        "summary": "Evaluate a business's intrinsic health using revenue, profit, debt, and competitive moat.",
        "content": (
            "Fundamental analysis studies a company's financial statements, business model, industry position, and economic environment to estimate its intrinsic value. "
            "Analysts examine revenue growth, profit margins, return on equity (ROE), debt levels, and valuation ratios like P/E. "
            "Long-term investors rely on fundamental analysis to find durable businesses trading at reasonable prices."
        ),
        "key_takeaway": "Fundamental analysis focuses on business quality and financial statements to judge long-term value.",
    },
    {
        "id": "technical-analysis",
        "order": 15,
        "title": "Technical Analysis",
        "category": "Analysis Methods",
        "difficulty": "Beginner",
        "estimated_minutes": 4,
        "summary": "Study historical price charts, trends, and trading volume to spot market patterns.",
        "content": (
            "Technical analysis examines historical price charts, trading volume, and statistical indicators (such as moving averages and RSI) to identify trends and potential entry or exit zones. "
            "Rather than valuing a company's balance sheet, technical traders study supply-and-demand behavior reflected in price action. "
            "Because past patterns never guarantee future outcomes, traders combine technical signals with strict risk limits."
        ),
        "key_takeaway": "Technical analysis studies price and volume trends on charts, and should always be paired with risk management.",
    },
]

LESSONS_BY_ID = {lesson["id"]: lesson for lesson in LESSONS}


# --- Quizzes (Server-side answers kept strictly internal) ---
QUIZZES: dict[str, list[dict]] = {
    "nse-and-bse": [
        {
            "id": "q-nse-1",
            "question": "Which benchmark index is associated with the National Stock Exchange (NSE)?",
            "options": ["NIFTY 50", "SENSEX", "Dow Jones", "FTSE 100"],
            "correct_index": 0,
            "explanation": "NIFTY 50 tracks 50 major companies listed on the NSE, while SENSEX tracks 30 companies on the BSE.",
        },
        {
            "id": "q-nse-2",
            "question": "Which regulatory body oversees India's stock exchanges?",
            "options": ["RBI", "SEBI", "IRDAI", "TRAI"],
            "correct_index": 1,
            "explanation": "SEBI (Securities and Exchange Board of India) regulates Indian securities markets.",
        },
    ],
    "stock-tickers": [
        {
            "id": "q-ticker-1",
            "question": "What is the primary purpose of a stock ticker symbol?",
            "options": [
                "To guarantee a stock's dividend yield",
                "To uniquely identify a listed company on an exchange",
                "To set the daily maximum price limit",
                "To calculate a company's tax rate",
            ],
            "correct_index": 1,
            "explanation": "A ticker symbol uniquely identifies a publicly traded company on a stock exchange.",
        },
    ],
    "last-traded-price": [
        {
            "id": "q-ltp-1",
            "question": "What does Last Traded Price (LTP) represent?",
            "options": [
                "The average price over the past 30 days",
                "The price at which the most recent trade executed",
                "The guaranteed price for your next market order",
                "Yesterday's closing price",
            ],
            "correct_index": 1,
            "explanation": "LTP is the price of the most recently matched buy and sell order on the exchange.",
        },
    ],
    "market-orders": [
        {
            "id": "q-mkt-1",
            "question": "What is the main advantage of a market order?",
            "options": [
                "It guarantees an exact execution price",
                "It executes immediately at the best available price",
                "It never suffers from slippage",
                "It remains open until next month",
            ],
            "correct_index": 1,
            "explanation": "Market orders prioritize immediate execution using the best available prices in the order book.",
        },
    ],
    "limit-orders": [
        {
            "id": "q-lmt-1",
            "question": "When will a Buy Limit order at $150 execute?",
            "options": [
                "Only at $150 or lower",
                "Only at $150 or higher",
                "Immediately at any market price",
                "Only after market close",
            ],
            "correct_index": 0,
            "explanation": "A Buy Limit order sets the maximum price you are willing to pay ($150 or less).",
        },
    ],
    "bid-and-ask-prices": [
        {
            "id": "q-bidask-1",
            "question": "What is the Bid-Ask Spread?",
            "options": [
                "The difference between today's high and low price",
                "The difference between the highest buyer bid and lowest seller ask",
                "The broker's annual maintenance fee",
                "The gap between NSE and BSE closing times",
            ],
            "correct_index": 1,
            "explanation": "The Bid-Ask spread is Ask Price minus Bid Price, reflecting market liquidity.",
        },
    ],
    "bull-and-bear-markets": [
        {
            "id": "q-bullbear-1",
            "question": "What typically defines a bear market?",
            "options": [
                "A 2% dip during a single afternoon",
                "A sustained decline of 20% or more from recent highs",
                "A period of record-high stock prices",
                "Zero trading volume for a week",
            ],
            "correct_index": 1,
            "explanation": "A bear market is commonly defined as a drop of 20% or more from recent highs.",
        },
    ],
    "market-capitalisation": [
        {
            "id": "q-mcap-1",
            "question": "How is Market Capitalisation calculated?",
            "options": [
                "Annual Revenue × P/E Ratio",
                "Current Share Price × Total Outstanding Shares",
                "Total Debt + Cash Balance",
                "Daily Trading Volume × Share Price",
            ],
            "correct_index": 1,
            "explanation": "Market Cap equals the current share price multiplied by all outstanding shares.",
        },
    ],
    "pe-ratio": [
        {
            "id": "q-pe-1",
            "question": "If a stock trades at $100 and its annual Earnings Per Share (EPS) is $5, what is its P/E ratio?",
            "options": ["5", "20", "95", "500"],
            "correct_index": 1,
            "explanation": "P/E = Share Price / EPS = $100 / $5 = 20.",
        },
    ],
    "diversification": [
        {
            "id": "q-div-1",
            "question": "What type of risk does diversification primarily reduce?",
            "options": [
                "Company-specific (unsystematic) risk",
                "All market-wide crashes completely",
                "Inflation risk on cash",
                "Brokerage account password risk",
            ],
            "correct_index": 0,
            "explanation": "Diversification reduces the impact of a single company or sector performing poorly.",
        },
    ],
    "volatility": [
        {
            "id": "q-vol-1",
            "question": "What does high volatility indicate about a stock?",
            "options": [
                "Its price is guaranteed to rise",
                "Its price experiences larger swings up and down over time",
                "It pays a high fixed dividend",
                "It has zero trading risk",
            ],
            "correct_index": 1,
            "explanation": "Volatility measures the magnitude of price fluctuations, regardless of direction.",
        },
    ],
    "risk-and-return": [
        {
            "id": "q-rr-1",
            "question": "Which statement best describes the risk-return trade-off?",
            "options": [
                "Higher potential returns usually require accepting higher uncertainty and price swings",
                "Safe investments always deliver the highest returns",
                "Taking higher risk guarantees higher profits",
                "Risk and return are completely unrelated",
            ],
            "correct_index": 0,
            "explanation": "Investors demand higher expected return potential to compensate for higher risk.",
        },
    ],
    "mutual-funds-and-etfs": [
        {
            "id": "q-etf-1",
            "question": "How do ETFs differ from traditional mutual funds in how they trade?",
            "options": [
                "ETFs trade throughout the day on stock exchanges like individual stocks",
                "ETFs can only hold a single stock",
                "Mutual funds trade every second on an exchange",
                "ETFs never track market indices",
            ],
            "correct_index": 0,
            "explanation": "ETFs trade intraday on exchanges, whereas mutual funds settle once daily at NAV.",
        },
    ],
    "fundamental-analysis": [
        {
            "id": "q-fa-1",
            "question": "Which metric belongs to fundamental analysis?",
            "options": [
                "Company earnings growth and debt levels",
                "Candlestick chart patterns",
                "5-minute moving average crossovers",
                "Intraday order book flashes",
            ],
            "correct_index": 0,
            "explanation": "Fundamental analysis examines financial statements, earnings, debt, and business health.",
        },
    ],
    "technical-analysis": [
        {
            "id": "q-ta-1",
            "question": "What does technical analysis primarily study?",
            "options": [
                "Historical price charts and trading volume",
                "Audited annual balance sheets",
                "Corporate tax filings",
                "Factory supply chain contracts",
            ],
            "correct_index": 0,
            "explanation": "Technical analysis analyzes price trends, chart patterns, and volume.",
        },
    ],
}


# --- Pydantic Schemas ---
class ProgressUpdateRequest(BaseModel):
    lesson_id: str = Field(..., min_length=1, max_length=64)
    completed: bool = True


class QuizSubmissionRequest(BaseModel):
    lesson_id: str = Field(..., min_length=1, max_length=64)
    answers: dict[str, int] = Field(
        ...,
        description="Mapping of question_id -> selected option index (0-based)",
    )


def _ensure_learning_tables(db: Session) -> None:
    bind = db.get_bind()
    LearningProgress.__table__.create(bind=bind, checkfirst=True)
    QuizAttempt.__table__.create(bind=bind, checkfirst=True)


# --- Endpoints (mounted under /api -> /api/learning/...) ---
@router.get("/lessons")
def list_lessons() -> dict:
    return {
        "total": len(LESSONS),
        "lessons": LESSONS,
    }


@router.get("/progress")
def get_progress(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    _ensure_learning_tables(db)
    rows = db.scalars(
        select(LearningProgress).where(LearningProgress.user_id == current_user.id)
    ).all()
    attempts = db.scalars(
        select(QuizAttempt)
        .where(QuizAttempt.user_id == current_user.id)
        .order_by(QuizAttempt.submitted_at.desc())
    ).all()

    completed_ids = sorted([r.lesson_id for r in rows if r.completed and r.lesson_id in LESSONS_BY_ID])
    total_lessons = len(LESSONS)
    completion_pct = round((len(completed_ids) / total_lessons) * 100, 1) if total_lessons else 0.0

    return {
        "user_id": current_user.id,
        "completed_lessons": completed_ids,
        "completed_count": len(completed_ids),
        "total_lessons": total_lessons,
        "completion_percentage": completion_pct,
        "quiz_attempts": [
            {
                "id": a.id,
                "lesson_id": a.lesson_id,
                "score": a.score,
                "total_questions": a.total_questions,
                "submitted_at": a.submitted_at.isoformat(),
            }
            for a in attempts
        ],
    }


@router.post("/progress")
def update_progress(
    payload: ProgressUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    if payload.lesson_id not in LESSONS_BY_ID:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lesson '{payload.lesson_id}' was not found.",
        )

    _ensure_learning_tables(db)
    existing = db.scalar(
        select(LearningProgress).where(
            LearningProgress.user_id == current_user.id,
            LearningProgress.lesson_id == payload.lesson_id,
        )
    )
    now = _utc_now()
    if existing is None:
        record = LearningProgress(
            user_id=current_user.id,
            lesson_id=payload.lesson_id,
            completed=payload.completed,
            completed_at=now,
        )
        db.add(record)
    else:
        existing.completed = payload.completed
        if payload.completed:
            existing.completed_at = now

    db.commit()
    return get_progress(db=db, current_user=current_user)


@router.get("/quizzes")
def list_quizzes(lesson_id: str | None = None) -> dict:
    if lesson_id is not None:
        if lesson_id not in LESSONS_BY_ID:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lesson '{lesson_id}' was not found.",
            )
        target_ids = [lesson_id]
    else:
        target_ids = [lesson["id"] for lesson in LESSONS]

    # Never expose correct_index or answer keys in GET /quizzes!
    quizzes_payload = []
    for lid in target_ids:
        questions = QUIZZES.get(lid, [])
        quizzes_payload.append(
            {
                "lesson_id": lid,
                "lesson_title": LESSONS_BY_ID[lid]["title"],
                "questions": [
                    {
                        "id": q["id"],
                        "question": q["question"],
                        "options": q["options"],
                    }
                    for q in questions
                ],
            }
        )

    return {"quizzes": quizzes_payload}


@router.post("/quizzes/submit")
def submit_quiz(
    payload: QuizSubmissionRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    if payload.lesson_id not in LESSONS_BY_ID:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lesson '{payload.lesson_id}' was not found.",
        )

    questions = QUIZZES.get(payload.lesson_id, [])
    if not questions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No quiz is available for lesson '{payload.lesson_id}'.",
        )

    score = 0
    results = []
    for q in questions:
        selected = payload.answers.get(q["id"])
        is_correct = selected == q["correct_index"]
        if is_correct:
            score += 1
        results.append(
            {
                "question_id": q["id"],
                "selected_index": selected,
                "correct_index": q["correct_index"],
                "is_correct": is_correct,
                "explanation": q["explanation"],
            }
        )

    total_questions = len(questions)
    passed = score == total_questions

    _ensure_learning_tables(db)
    attempt = QuizAttempt(
        user_id=current_user.id,
        lesson_id=payload.lesson_id,
        score=score,
        total_questions=total_questions,
        submitted_at=_utc_now(),
    )
    db.add(attempt)

    # Automatically mark lesson completed when user passes the quiz
    if passed:
        existing = db.scalar(
            select(LearningProgress).where(
                LearningProgress.user_id == current_user.id,
                LearningProgress.lesson_id == payload.lesson_id,
            )
        )
        if existing is None:
            db.add(
                LearningProgress(
                    user_id=current_user.id,
                    lesson_id=payload.lesson_id,
                    completed=True,
                    completed_at=_utc_now(),
                )
            )
        else:
            existing.completed = True
            existing.completed_at = _utc_now()

    db.commit()

    return {
        "lesson_id": payload.lesson_id,
        "score": score,
        "total_questions": total_questions,
        "score_percentage": round((score / total_questions) * 100, 1),
        "passed": passed,
        "results": results,
    }