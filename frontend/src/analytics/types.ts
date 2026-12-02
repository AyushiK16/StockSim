export interface AnalyticsHolding {
  stock_id: number;
  ticker: string;
  name: string;
  sector: string;
  quantity: number;
  average_price: number;
  current_price: number;
  invested_value: number;
  current_value: number;
  profit_loss: number;
  profit_loss_percentage: number;
  portfolio_weight_pct: number;
  equity_weight_pct: number;
  data_source: string;
}

export interface PortfolioAnalytics {
  total_value: number;
  cash_balance: number;
  invested_value: number;
  current_equities_value: number;
  total_profit_loss: number;
  profit_loss_percentage: number;
  diversification_score: number;
  risk_level: string;
  data_source: string;
  methodology_note: string;
  asset_allocation: { asset_class: string; value: number; percentage: number }[];
  holdings: AnalyticsHolding[];
}

export interface SectorAllocation {
  sector: string;
  current_value: number;
  invested_value: number;
  profit_loss: number;
  equity_allocation_pct: number;
  portfolio_allocation_pct: number;
  tickers: string[];
}

export interface SectorResponse {
  total_equities_value: number;
  sector_count: number;
  data_source: string;
  sectors: SectorAllocation[];
}

export interface RiskAnalysis {
  overall_health_score: number;
  diversification_score: number;
  risk_level: string;
  metrics: {
    annualized_volatility_pct: number | null;
    max_drawdown_pct: number | null;
    value_at_risk_95_pct: number | null;
    beta: number | null;
    beta_note?: string;
    correlation_matrix: Record<string, Record<string, number | null>> | null;
    data_source: string;
    observations_used: number;
    insufficient_data_explanation?: string;
  };
  alerts: {
    risk_severity: 'info' | 'medium' | 'high';
    affected_stock_or_sector: string;
    explanation: string;
    educational_recommendation: string;
  }[];
}

export type ScenarioType =
  | 'market_drop'
  | 'single_stock_drop'
  | 'sector_drop'
  | 'correlated_drop';

export interface ScenarioRequest {
  scenario_type: ScenarioType;
  shock_pct: number;
  target_ticker: string | null;
  target_sector: string | null;
}

export interface ScenarioResult {
  is_simulation: boolean;
  data_source: string;
  disclaimer: string;
  scenario: ScenarioRequest;
  baseline_total_value: number;
  simulated_total_value: number;
  cash_balance_unchanged: number;
  portfolio_value_change: number;
  portfolio_value_change_pct: number;
  positions: {
    ticker: string;
    sector: string;
    shock_applied: boolean;
    applied_shock_pct: number;
    value_before: number;
    value_after: number;
    value_change: number;
  }[];
}

export interface Lesson {
  id: string;
  order: number;
  title: string;
  category: string;
  difficulty: string;
  estimated_minutes: number;
  summary: string;
  content: string;
  key_takeaway: string;
}

export interface LessonsResponse {
  total: number;
  lessons: Lesson[];
}

export interface LearningProgress {
  user_id: number;
  completed_lessons: string[];
  completed_count: number;
  total_lessons: number;
  completion_percentage: number;
  quiz_attempts: {
    id: number;
    lesson_id: string;
    score: number;
    total_questions: number;
    submitted_at: string;
  }[];
}

export interface QuizQuestion {
  id: string;
  question: string;
  options: string[];
}

export interface QuizzesResponse {
  quizzes: {
    lesson_id: string;
    lesson_title: string;
    questions: QuizQuestion[];
  }[];
}

export type QuizAnswers = Partial<Record<string, number>>;

export interface QuizResult {
  lesson_id: string;
  score: number;
  total_questions: number;
  score_percentage: number;
  passed: boolean;
  results: {
    question_id: string;
    selected_index: number | null;
    correct_index: number;
    is_correct: boolean;
    explanation: string;
  }[];
}
