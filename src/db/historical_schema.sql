-- Historical Data Schema for EVFrontRunner Backtesting & ML Pipeline
-- Run with: sqlite3 bet.db < src/db/historical_schema.sql
--
-- Designed to work alongside existing tables:
--   sport, book, event, line, bet, shadow_bet, pod_alert, best_line, account_status
--
-- New tables:
--   historical_odds     - normalized odds snapshots from any source
--   game_result         - game scores/results for grading
--   backtest_run        - backtest simulation metadata
--   backtest_bet        - individual bets within a backtest run
--   ingestion_log       - tracks what data has been ingested (for incremental pulls)
--   api_quota_usage     - tracks The Odds API credit usage


-- =============================================================================
-- 1. HISTORICAL ODDS SNAPSHOTS
-- =============================================================================
-- Normalized storage for odds from any source: The Odds API, football-data CSVs,
-- POD-reconstructed data, etc. One row per (snapshot, event, book, market, outcome).

CREATE TABLE IF NOT EXISTS historical_odds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    -- Source tracking
    source TEXT NOT NULL,           -- 'odds_api', 'football_data_csv', 'pod_reconstructed'
    source_id TEXT,                 -- External event ID from source (e.g., The Odds API event ID)
    snapshot_timestamp INTEGER NOT NULL,  -- Unix epoch seconds of the odds snapshot

    -- Event identification
    sport_key TEXT NOT NULL,        -- The Odds API sport key (e.g., 'basketball_nba', 'soccer_epl')
    sport_id INTEGER,              -- FK to sport table (nullable; mapped during processing)
    league TEXT,                    -- League name (normalized)
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    commence_time INTEGER NOT NULL, -- Unix epoch seconds of game start

    -- Market + Outcome
    market TEXT NOT NULL,           -- 'h2h', 'spreads', 'totals' (Odds API format)
    outcome TEXT NOT NULL,          -- Team name, 'Over', 'Under', 'Draw'
    point REAL,                     -- Spread/total line value (NULL for h2h)
    period TEXT DEFAULT 'full_game', -- 'full_game', '1h', 'q1', etc.

    -- Odds
    bookmaker TEXT NOT NULL,        -- Bookmaker key (e.g., 'pinnacle', 'betonlineag')
    book_id INTEGER,               -- FK to book table (nullable; mapped during processing)
    price_american INTEGER NOT NULL, -- American odds
    price_decimal REAL,             -- Decimal odds (computed)

    -- Data quality
    is_pinnacle INTEGER DEFAULT 0, -- 1 if this is Pinnacle (sharp reference)
    matched_confidence REAL DEFAULT 1.0,  -- 0-1, how confident the event match is
    stale_flag INTEGER DEFAULT 0,  -- 1 if snapshot is suspiciously old for game time

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (sport_id) REFERENCES sport(id),
    FOREIGN KEY (book_id) REFERENCES book(id)
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_ho_sport_key ON historical_odds(sport_key);
CREATE INDEX IF NOT EXISTS idx_ho_source ON historical_odds(source);
CREATE INDEX IF NOT EXISTS idx_ho_commence ON historical_odds(commence_time);
CREATE INDEX IF NOT EXISTS idx_ho_snapshot ON historical_odds(snapshot_timestamp);
CREATE INDEX IF NOT EXISTS idx_ho_bookmaker ON historical_odds(bookmaker);
CREATE INDEX IF NOT EXISTS idx_ho_market ON historical_odds(market, outcome);
CREATE INDEX IF NOT EXISTS idx_ho_event_lookup ON historical_odds(sport_key, home_team, away_team, commence_time);
CREATE INDEX IF NOT EXISTS idx_ho_source_id ON historical_odds(source_id);

-- Composite index for opportunity finding: find all odds for an event at a snapshot
CREATE INDEX IF NOT EXISTS idx_ho_snapshot_event ON historical_odds(
    source_id, snapshot_timestamp, market, outcome, point
);


-- =============================================================================
-- 2. GAME RESULTS
-- =============================================================================
-- Stores final scores and period scores for grading. One row per game.

CREATE TABLE IF NOT EXISTS game_result (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    -- Source tracking
    source TEXT NOT NULL,           -- 'odds_api_scores', 'football_data_csv', 'manual'
    source_event_id TEXT,           -- External event ID from source

    -- Event identification
    sport_key TEXT NOT NULL,
    sport_id INTEGER,
    league TEXT,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    commence_time INTEGER NOT NULL, -- Unix epoch seconds

    -- Scores
    home_score INTEGER,            -- Final score (including OT where applicable)
    away_score INTEGER,
    home_score_regulation INTEGER,  -- Regulation-only score (for hockey ML)
    away_score_regulation INTEGER,

    -- Period scores (JSON)
    -- Format: {"1H": [55, 48], "2H": [52, 56], "Q1": [28, 22], ...}
    -- For soccer: {"1H": [1, 0], "2H": [1, 1]}
    -- For hockey: {"P1": [1, 0], "P2": [0, 1], "P3": [1, 1], "OT": [0, 1]}
    period_scores TEXT,            -- JSON dict of period -> [home, away]

    -- Game status
    status TEXT DEFAULT 'completed', -- 'completed', 'cancelled', 'postponed', 'suspended', 'walkover'
    completed INTEGER DEFAULT 1,

    -- Half-time scores (denormalized for quick access)
    ht_home_score INTEGER,
    ht_away_score INTEGER,

    -- Data quality
    matched_confidence REAL DEFAULT 1.0,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (sport_id) REFERENCES sport(id)
);

CREATE INDEX IF NOT EXISTS idx_gr_sport_key ON game_result(sport_key);
CREATE INDEX IF NOT EXISTS idx_gr_commence ON game_result(commence_time);
CREATE INDEX IF NOT EXISTS idx_gr_source_event ON game_result(source_event_id);
CREATE INDEX IF NOT EXISTS idx_gr_teams ON game_result(home_team, away_team, commence_time);
CREATE UNIQUE INDEX IF NOT EXISTS idx_gr_unique_event ON game_result(
    sport_key, home_team, away_team, commence_time
);


-- =============================================================================
-- 3. BACKTEST RUNS
-- =============================================================================
-- Metadata for each backtest simulation.

CREATE TABLE IF NOT EXISTS backtest_run (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    -- Configuration
    name TEXT NOT NULL,             -- Descriptive name
    strategy_name TEXT NOT NULL,    -- Key into STRATEGIES dict or 'custom'
    strategy_config TEXT,           -- JSON: full strategy config used

    -- Data range
    start_date TEXT NOT NULL,       -- ISO date
    end_date TEXT NOT NULL,         -- ISO date
    sports_filter TEXT,             -- JSON array of sport names, NULL = all

    -- Sizing config
    sizing_method TEXT DEFAULT 'fixed',  -- 'fixed', 'kelly', 'strategy'
    unit_size REAL DEFAULT 10.0,
    starting_bankroll REAL DEFAULT 1000.0,

    -- ML config
    ml_model_used TEXT,             -- Model path or name, NULL if no ML
    ml_threshold REAL,              -- Prediction threshold used

    -- Results summary
    total_bets INTEGER DEFAULT 0,
    graded_bets INTEGER DEFAULT 0,
    wins INTEGER DEFAULT 0,
    losses INTEGER DEFAULT 0,
    pushes INTEGER DEFAULT 0,
    voids INTEGER DEFAULT 0,
    ungraded INTEGER DEFAULT 0,

    total_wagered REAL DEFAULT 0.0,
    total_profit REAL DEFAULT 0.0,
    roi_pct REAL DEFAULT 0.0,
    win_rate REAL DEFAULT 0.0,

    -- Risk metrics
    sharpe_ratio REAL,
    max_drawdown_pct REAL,
    max_drawdown_duration_days INTEGER,
    profit_factor REAL,

    -- CLV metrics
    avg_clv_pct REAL,

    -- Metadata
    duration_seconds REAL,          -- How long the backtest took to run
    notes TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_br_strategy ON backtest_run(strategy_name);
CREATE INDEX IF NOT EXISTS idx_br_created ON backtest_run(created_at DESC);


-- =============================================================================
-- 4. BACKTEST BETS
-- =============================================================================
-- Individual bets within a backtest run. Full audit trail.

CREATE TABLE IF NOT EXISTS backtest_bet (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,

    -- Event info
    source_event_id TEXT,          -- Links to historical_odds.source_id
    sport_key TEXT NOT NULL,
    league TEXT,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    commence_time INTEGER NOT NULL,

    -- Bet details
    market TEXT NOT NULL,           -- 'h2h', 'spreads', 'totals'
    outcome TEXT NOT NULL,
    point REAL,
    period TEXT DEFAULT 'full_game',
    bookmaker TEXT NOT NULL,
    bet_odds INTEGER NOT NULL,     -- American odds at bet placement

    -- Sharp reference
    sharp_odds INTEGER,            -- Pinnacle odds at same snapshot
    edge_pct REAL,                 -- Calculated edge vs sharp

    -- Sizing
    bet_amount REAL NOT NULL,

    -- Grading
    result TEXT,                   -- 'W', 'L', 'P', 'VOID', 'UNGRADED'
    profit REAL DEFAULT 0.0,
    home_score INTEGER,
    away_score INTEGER,

    -- CLV
    closing_odds INTEGER,          -- Closing line odds (Pinnacle)
    clv_prob_pct REAL,
    clv_cents REAL,

    -- Timing
    snapshot_timestamp INTEGER,    -- When the opportunity was identified
    time_to_game_hours REAL,

    -- ML prediction (if used)
    ml_prediction REAL,
    ml_is_good INTEGER,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (run_id) REFERENCES backtest_run(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_bb_run ON backtest_bet(run_id);
CREATE INDEX IF NOT EXISTS idx_bb_result ON backtest_bet(run_id, result);
CREATE INDEX IF NOT EXISTS idx_bb_sport ON backtest_bet(run_id, sport_key);
CREATE INDEX IF NOT EXISTS idx_bb_market ON backtest_bet(run_id, market);


-- =============================================================================
-- 5. INGESTION LOG
-- =============================================================================
-- Tracks what data has been ingested. Prevents duplicate API calls and enables
-- incremental ingestion.

CREATE TABLE IF NOT EXISTS ingestion_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    -- What was ingested
    source TEXT NOT NULL,           -- 'odds_api_historical', 'odds_api_scores', 'football_data_csv'
    sport_key TEXT NOT NULL,        -- Sport key for this ingestion
    query_date TEXT NOT NULL,       -- ISO date or timestamp queried
    markets TEXT,                   -- Comma-separated markets (e.g., 'h2h,spreads,totals')

    -- Result
    status TEXT DEFAULT 'success',  -- 'success', 'error', 'no_data', 'rate_limited'
    records_ingested INTEGER DEFAULT 0,
    events_found INTEGER DEFAULT 0,
    error_message TEXT,

    -- API usage
    credits_used INTEGER DEFAULT 0,

    -- File reference (for CSV ingestion)
    file_path TEXT,
    file_hash TEXT,                 -- MD5 hash to detect if file changed

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_il_source_sport ON ingestion_log(source, sport_key, query_date);
CREATE UNIQUE INDEX IF NOT EXISTS idx_il_unique_pull ON ingestion_log(
    source, sport_key, query_date, markets
);


-- =============================================================================
-- 6. API QUOTA USAGE
-- =============================================================================
-- Track The Odds API credit usage per month.

CREATE TABLE IF NOT EXISTS api_quota_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month TEXT NOT NULL,            -- 'YYYY-MM'
    credits_used INTEGER DEFAULT 0,
    credits_limit INTEGER DEFAULT 500,  -- Depends on plan
    plan_name TEXT DEFAULT 'free',

    -- Breakdown
    scores_credits INTEGER DEFAULT 0,
    historical_credits INTEGER DEFAULT 0,
    live_credits INTEGER DEFAULT 0,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_aqu_month ON api_quota_usage(month);


-- =============================================================================
-- 7. SCHEMA ADDITIONS TO EXISTING TABLES
-- =============================================================================
-- Add CLV columns to shadow_bet (if not already present).
-- These are idempotent: ALTER TABLE ... ADD COLUMN IF NOT EXISTS isn't supported
-- in all SQLite versions, so we use a safe pattern.

-- shadow_bet CLV columns (run these manually if needed):
-- ALTER TABLE shadow_bet ADD COLUMN closing_odds INTEGER;
-- ALTER TABLE shadow_bet ADD COLUMN closing_timestamp INTEGER;
-- ALTER TABLE shadow_bet ADD COLUMN clv_prob_pct REAL;
-- ALTER TABLE shadow_bet ADD COLUMN clv_cents REAL;


-- =============================================================================
-- 8. VIEWS
-- =============================================================================

-- View: Opportunities with edge (sharp vs soft at same snapshot)
CREATE VIEW IF NOT EXISTS v_historical_opportunities AS
SELECT
    sharp.source_id,
    sharp.sport_key,
    sharp.league,
    sharp.home_team,
    sharp.away_team,
    sharp.commence_time,
    sharp.snapshot_timestamp,
    sharp.market,
    sharp.outcome,
    sharp.point,
    sharp.period,
    sharp.price_american AS sharp_price,
    soft.bookmaker AS soft_book,
    soft.book_id AS soft_book_id,
    soft.price_american AS soft_price,
    -- Edge calculation: (soft_decimal * sharp_prob) - 1
    CASE
        WHEN sharp.price_american < 0 THEN
            (CASE WHEN soft.price_american > 0
                THEN (soft.price_american / 100.0 + 1) * (ABS(sharp.price_american) / (ABS(sharp.price_american) + 100.0)) - 1
                ELSE (100.0 / ABS(soft.price_american) + 1) * (ABS(sharp.price_american) / (ABS(sharp.price_american) + 100.0)) - 1
            END)
        ELSE
            (CASE WHEN soft.price_american > 0
                THEN (soft.price_american / 100.0 + 1) * (100.0 / (sharp.price_american + 100.0)) - 1
                ELSE (100.0 / ABS(soft.price_american) + 1) * (100.0 / (sharp.price_american + 100.0)) - 1
            END)
    END * 100 AS edge_pct
FROM historical_odds sharp
JOIN historical_odds soft
    ON sharp.source_id = soft.source_id
    AND sharp.snapshot_timestamp = soft.snapshot_timestamp
    AND sharp.market = soft.market
    AND sharp.outcome = soft.outcome
    AND (sharp.point IS soft.point OR (sharp.point = soft.point))
    AND sharp.period = soft.period
WHERE sharp.is_pinnacle = 1
  AND soft.is_pinnacle = 0;


-- View: Ingestion coverage summary
CREATE VIEW IF NOT EXISTS v_ingestion_coverage AS
SELECT
    source,
    sport_key,
    MIN(query_date) AS earliest_date,
    MAX(query_date) AS latest_date,
    COUNT(*) AS total_pulls,
    SUM(records_ingested) AS total_records,
    SUM(credits_used) AS total_credits
FROM ingestion_log
WHERE status = 'success'
GROUP BY source, sport_key;


-- View: Backtest run comparison
CREATE VIEW IF NOT EXISTS v_backtest_comparison AS
SELECT
    id,
    name,
    strategy_name,
    start_date,
    end_date,
    total_bets,
    wins,
    losses,
    pushes,
    ROUND(roi_pct, 2) AS roi_pct,
    ROUND(win_rate * 100, 1) AS win_rate_pct,
    ROUND(total_profit, 2) AS total_profit,
    ROUND(sharpe_ratio, 3) AS sharpe,
    ROUND(max_drawdown_pct, 2) AS max_dd_pct,
    ROUND(avg_clv_pct, 2) AS avg_clv,
    created_at
FROM backtest_run
ORDER BY created_at DESC;


-- View: Monthly API quota status
CREATE VIEW IF NOT EXISTS v_api_quota_status AS
SELECT
    month,
    plan_name,
    credits_used,
    credits_limit,
    credits_limit - credits_used AS credits_remaining,
    ROUND(CAST(credits_used AS REAL) / credits_limit * 100, 1) AS usage_pct,
    scores_credits,
    historical_credits,
    live_credits
FROM api_quota_usage
ORDER BY month DESC;
