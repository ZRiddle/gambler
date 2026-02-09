"""Feature engineering for ML v2 pipeline.

Loads data from bet.db and engineers 26 features for bet quality prediction.
Supports multi-source training: real bets, shadow bets, and historical reconstructions.
"""

import os
import sqlite3
from datetime import datetime, timezone

import numpy as np
import pandas as pd

# Path to bet.db at project root
_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "bet.db")

# Sport ID mappings
SPORT_MAP = {
    1: "Football", 2: "Soccer", 3: "Tennis", 4: "Basketball",
    5: "Hockey", 6: "Volleyball", 7: "Handball", 8: "MMA",
    9: "Baseball", 10: "Table Tennis", 11: "Rugby Union", 12: "Boxing",
}

# Book ID normalization (merge sister books)
BOOK_MERGE = {5: 6, 7: 3}  # Nitro->BetWhale, SBetting->BetOnline


def _get_conn():
    return sqlite3.connect(os.path.normpath(_DB_PATH))


def load_bet_data() -> pd.DataFrame:
    """Load graded bets joined with pod_alert, event, and line tables."""
    query = """
    SELECT
        b.id as bet_id,
        b.book_id,
        b.event_id,
        b.bet_amount,
        b.win_amount,
        b.odds as bet_odds_raw,
        b.is_winner,
        b.created_at as bet_created_at,
        pa.sport_id,
        pa.timestamp as alert_timestamp,
        pa.game_start_timestamp,
        pa.time_to_game_seconds,
        pa.league,
        pa.event_name,
        pa.perc_change,
        pa.change_from,
        pa.change_to,
        pa.period,
        pa.market,
        pa.points,
        pa.outcome,
        pa.no_vig_price,
        pa.bet_limit,
        e.start_date as event_start_date,
        l.last_odds as line_odds,
        l.name as line_name
    FROM bet b
    JOIN pod_alert pa ON b.alert_id = pa.id
    JOIN event e ON b.event_id = e.id
    LEFT JOIN line l ON b.line_id = l.id
    WHERE b.is_winner IS NOT NULL
      AND b.alert_id IS NOT NULL
      AND b.alert_id > 0
      AND b.to_win > 0
    ORDER BY e.start_date
    """
    with _get_conn() as conn:
        df = pd.read_sql_query(query, conn)
    df["source"] = "bet"
    return df


def load_shadow_data() -> pd.DataFrame:
    """Load graded shadow bets joined with pod_alert."""
    query = """
    SELECT
        sb.id as bet_id,
        NULL as book_id,
        NULL as event_id,
        sb.hypothetical_amount as bet_amount,
        CASE WHEN sb.is_winner = 1
            THEN sb.hypothetical_amount + sb.hypothetical_profit
            ELSE sb.hypothetical_amount + sb.hypothetical_profit
        END as win_amount,
        sb.bet_odds as bet_odds_raw,
        sb.is_winner,
        sb.created_at as bet_created_at,
        pa.sport_id,
        pa.timestamp as alert_timestamp,
        pa.game_start_timestamp,
        pa.time_to_game_seconds,
        COALESCE(sb.league, pa.league) as league,
        COALESCE(sb.event_name, pa.event_name) as event_name,
        pa.perc_change,
        pa.change_from,
        pa.change_to,
        COALESCE(sb.market, pa.market) as market,
        sb.points,
        COALESCE(sb.outcome, pa.outcome) as outcome,
        sb.no_vig_price,
        pa.bet_limit,
        pa.period,
        NULL as event_start_date,
        sb.bet_odds as line_odds,
        NULL as line_name
    FROM shadow_bet sb
    JOIN pod_alert pa ON sb.alert_id = pa.id
    WHERE sb.is_graded = 1
      AND sb.is_winner IS NOT NULL
    ORDER BY sb.game_start_timestamp
    """
    with _get_conn() as conn:
        df = pd.read_sql_query(query, conn)
    df["source"] = "shadow"
    return df


def load_historical_data(max_rows: int = 100000) -> pd.DataFrame:
    """Load graded historical opportunities from historical_odds + game_result.

    Reconstructs features from The Odds API and football-data.co.uk data
    that has been ingested into the historical_odds and game_result tables.

    Args:
        max_rows: Maximum rows to return (sampled randomly for training efficiency).
    """
    query = """
    SELECT
        ho.id as bet_id,
        ho.book_id,
        NULL as event_id,
        10.0 as bet_amount,
        CASE
            WHEN gr.home_score IS NOT NULL THEN
                CASE
                    -- Moneyline grading
                    WHEN ho.market = 'h2h' AND ho.outcome = ho.home_team
                         AND gr.home_score > gr.away_score THEN
                        CASE WHEN ho.price_american > 0
                             THEN 10.0 + 10.0 * ho.price_american / 100.0
                             ELSE 10.0 + 10.0 * 100.0 / ABS(ho.price_american)
                        END
                    WHEN ho.market = 'h2h' AND ho.outcome = ho.away_team
                         AND gr.away_score > gr.home_score THEN
                        CASE WHEN ho.price_american > 0
                             THEN 10.0 + 10.0 * ho.price_american / 100.0
                             ELSE 10.0 + 10.0 * 100.0 / ABS(ho.price_american)
                        END
                    -- Spread grading
                    WHEN ho.market = 'spreads' AND ho.outcome = ho.home_team
                         AND (gr.home_score - gr.away_score + ho.point) > 0 THEN
                        CASE WHEN ho.price_american > 0
                             THEN 10.0 + 10.0 * ho.price_american / 100.0
                             ELSE 10.0 + 10.0 * 100.0 / ABS(ho.price_american)
                        END
                    WHEN ho.market = 'spreads' AND ho.outcome = ho.away_team
                         AND (gr.away_score - gr.home_score - ho.point) > 0 THEN
                        CASE WHEN ho.price_american > 0
                             THEN 10.0 + 10.0 * ho.price_american / 100.0
                             ELSE 10.0 + 10.0 * 100.0 / ABS(ho.price_american)
                        END
                    -- Total grading
                    WHEN ho.market = 'totals' AND ho.outcome = 'Over'
                         AND (gr.home_score + gr.away_score) > ho.point THEN
                        CASE WHEN ho.price_american > 0
                             THEN 10.0 + 10.0 * ho.price_american / 100.0
                             ELSE 10.0 + 10.0 * 100.0 / ABS(ho.price_american)
                        END
                    WHEN ho.market = 'totals' AND ho.outcome = 'Under'
                         AND (gr.home_score + gr.away_score) < ho.point THEN
                        CASE WHEN ho.price_american > 0
                             THEN 10.0 + 10.0 * ho.price_american / 100.0
                             ELSE 10.0 + 10.0 * 100.0 / ABS(ho.price_american)
                        END
                    ELSE 0.0
                END
            ELSE NULL
        END as win_amount,
        ho.price_american as bet_odds_raw,
        CASE
            WHEN gr.home_score IS NOT NULL THEN
                CASE
                    WHEN ho.market = 'h2h' AND ho.outcome = ho.home_team
                         AND gr.home_score > gr.away_score THEN 1
                    WHEN ho.market = 'h2h' AND ho.outcome = ho.away_team
                         AND gr.away_score > gr.home_score THEN 1
                    WHEN ho.market = 'spreads' AND ho.outcome = ho.home_team
                         AND (gr.home_score - gr.away_score + ho.point) > 0 THEN 1
                    WHEN ho.market = 'spreads' AND ho.outcome = ho.away_team
                         AND (gr.away_score - gr.home_score - ho.point) > 0 THEN 1
                    WHEN ho.market = 'totals' AND ho.outcome = 'Over'
                         AND (gr.home_score + gr.away_score) > ho.point THEN 1
                    WHEN ho.market = 'totals' AND ho.outcome = 'Under'
                         AND (gr.home_score + gr.away_score) < ho.point THEN 1
                    ELSE 0
                END
            ELSE NULL
        END as is_winner,
        ho.created_at as bet_created_at,
        NULL as sport_id,
        ho.snapshot_timestamp as alert_timestamp,
        ho.commence_time as game_start_timestamp,
        (ho.commence_time - ho.snapshot_timestamp) as time_to_game_seconds,
        ho.league,
        ho.home_team || ' vs ' || ho.away_team as event_name,
        0.0 as perc_change,
        NULL as change_from,
        NULL as change_to,
        CASE
            WHEN ho.market = 'h2h' THEN 'Moneyline'
            WHEN ho.market = 'spreads' THEN 'Spread'
            WHEN ho.market = 'totals' THEN 'Total'
            ELSE ho.market
        END as market,
        ho.point as points,
        ho.outcome,
        -- Use Pinnacle price as no_vig reference when available
        pin.price_american as no_vig_price,
        1000 as bet_limit,
        'Game' as period,
        NULL as event_start_date,
        ho.price_american as line_odds,
        NULL as line_name,
        ho.sport_key
    FROM historical_odds ho
    JOIN game_result gr
        ON ho.sport_key = gr.sport_key
        AND ho.home_team = gr.home_team
        AND ho.away_team = gr.away_team
        AND ABS(ho.commence_time - gr.commence_time) < 7200
    LEFT JOIN historical_odds pin
        ON pin.source_id = ho.source_id
        AND pin.market = ho.market
        AND pin.outcome = ho.outcome
        AND pin.is_pinnacle = 1
        AND ABS(pin.snapshot_timestamp - ho.snapshot_timestamp) < 86400
    WHERE ho.is_pinnacle = 0
      AND gr.completed = 1
      AND ho.price_american IS NOT NULL
      AND gr.home_score IS NOT NULL
      AND gr.away_score IS NOT NULL
    ORDER BY RANDOM()
    LIMIT :max_rows
    """
    try:
        with _get_conn() as conn:
            df = pd.read_sql_query(query, conn, params={"max_rows": max_rows})
    except Exception:
        # Tables may not exist yet
        df = pd.DataFrame()

    if df.empty:
        return df

    # Map sport_key to sport_id (1=Soccer, 3=Basketball, 4=Hockey, 7=Football, 8=MMA, 9=Baseball)
    sport_key_to_id = {}
    # All soccer leagues map to sport_id 1
    for key in df["sport_key"].unique():
        if isinstance(key, str):
            if key.startswith("soccer_"):
                sport_key_to_id[key] = 1
            elif key.startswith("basketball_"):
                sport_key_to_id[key] = 3
            elif key.startswith("americanfootball_"):
                sport_key_to_id[key] = 7
            elif key.startswith("icehockey_"):
                sport_key_to_id[key] = 4
            elif key.startswith("baseball_"):
                sport_key_to_id[key] = 9
            elif key.startswith("mma_"):
                sport_key_to_id[key] = 8
    df["sport_id"] = df["sport_key"].map(sport_key_to_id).fillna(1).astype(int)
    df = df.drop(columns=["sport_key"])

    # Filter to rows with graded outcomes
    df = df[df["is_winner"].notna()].copy()
    df["source"] = "historical"
    return df


def load_all_data(include_historical: bool = True) -> pd.DataFrame:
    """Load and combine bet + shadow bet + historical data.

    Args:
        include_historical: Whether to include historical reconstructions.
    """
    bet_df = load_bet_data()
    shadow_df = load_shadow_data()
    dfs = [bet_df, shadow_df]

    if include_historical:
        hist_df = load_historical_data()
        if not hist_df.empty:
            dfs.append(hist_df)

    df = pd.concat(dfs, ignore_index=True)
    return df


def _american_to_perc(odds: float) -> float:
    """Convert American odds to implied probability."""
    if odds is None or np.isnan(odds):
        return 0.5
    if odds < 0:
        return odds / (odds - 100)
    if odds == 0:
        return 0.5
    return 100 / (100 + odds)


def _extract_country(league: str) -> str:
    """Extract country from league name."""
    if not league or not isinstance(league, str):
        return "Unknown"
    cleaned = league.replace("1 ", "").replace("1st ", "").replace("A ", "").replace("2 ", "").strip()
    parts = cleaned.split(" ")
    return parts[0] if parts else "Unknown"


def build_features(df: pd.DataFrame, league_roi_map: dict = None, sport_enc_map: dict = None, league_enc_map: dict = None) -> pd.DataFrame:
    """Engineer all features from raw data.

    Args:
        df: Raw data from load_all_data()
        league_roi_map: Pre-computed league ROI map (for inference). If None, computed from df.
        sport_enc_map: Pre-computed sport encoding map (for inference). If None, computed from df.
        league_enc_map: Pre-computed league encoding map (for inference). If None, computed from df.

    Returns:
        DataFrame with engineered features and encoding maps.
    """
    out = pd.DataFrame(index=df.index)

    # Use line_odds as primary bet odds, fall back to bet_odds_raw
    bet_odds = df["line_odds"].fillna(df["bet_odds_raw"]).astype(float)

    # 1. alert_staleness (seconds from alert to game start)
    out["alert_staleness"] = (
        df["game_start_timestamp"].astype(float) - df["alert_timestamp"].astype(float)
    ).clip(lower=0).fillna(0)

    # 2. line_movement_velocity
    ttg = df["time_to_game_seconds"].astype(float).replace(0, np.nan)
    out["line_movement_velocity"] = (df["perc_change"].astype(float) / ttg).fillna(0).clip(-10, 10)

    # 3. hour_of_day (from game_start_timestamp)
    out["hour_of_day"] = pd.to_datetime(df["game_start_timestamp"], unit="s", errors="coerce").dt.hour.fillna(12).astype(int)

    # 4. historical_league_roi (target encoding)
    if league_roi_map is None:
        league_wins = df.groupby("league")["is_winner"].agg(["sum", "count"])
        league_roi_map = (league_wins["sum"] / league_wins["count"]).to_dict()
    out["historical_league_roi"] = df["league"].map(league_roi_map).fillna(0.5)

    # 5. implied_probability
    out["implied_probability"] = df["no_vig_price"].astype(float).apply(_american_to_perc)

    # 6. bet_probability
    out["bet_probability"] = bet_odds.apply(_american_to_perc)

    # 7. prob_lift
    out["prob_lift"] = np.where(
        out["implied_probability"] > 0,
        (out["implied_probability"] - out["bet_probability"]) / out["implied_probability"],
        0,
    )

    # 8. time_to_game (hours)
    out["time_to_game"] = df["time_to_game_seconds"].astype(float) / 3600.0

    # 9. bet_limit
    out["bet_limit"] = df["bet_limit"].astype(float).fillna(1000)

    # 10-12. market flags
    market = df["market"].fillna("").str.lower()
    out["market_spread"] = market.isin(["spread", "set spread"]).astype(int)
    out["market_ml"] = (market == "moneyline").astype(int)
    out["market_total"] = (market == "total").astype(int)

    # 13-14. period flags
    period = df["period"].fillna("").str.lower()
    out["period_game"] = period.isin(["reg", "game"]).astype(int)
    out["period_1h"] = (period == "1h").astype(int)

    # 15. sport encoding (frequency encoding)
    sport_name = df["sport_id"].map(SPORT_MAP).fillna("Other")
    if sport_enc_map is None:
        sport_enc_map = sport_name.value_counts(normalize=True).to_dict()
    out["sport_encoded"] = sport_name.map(sport_enc_map).fillna(0.01)

    # 16. league encoding (frequency encoding)
    if league_enc_map is None:
        league_enc_map = df["league"].value_counts(normalize=True).to_dict()
    out["league_encoded"] = df["league"].map(league_enc_map).fillna(0.01)

    # 17. book_id (normalized)
    out["book_id"] = df["book_id"].map(lambda x: BOOK_MERGE.get(x, x) if pd.notna(x) else 0).astype(int)

    # 18. edge_pct
    out["edge_pct"] = out["prob_lift"] * 100

    # 19. under_trap_flag (Under with edge > 5% = trap signal)
    outcome_lower = df["outcome"].fillna("").str.lower()
    out["under_trap_flag"] = ((outcome_lower == "under") & (out["edge_pct"] > 5)).astype(int)

    # 20. high_edge_flag (ML/Spread with edge > 10% = high value)
    out["high_edge_flag"] = (
        (out["market_ml"] | out["market_spread"]) & (out["edge_pct"] > 10)
    ).astype(int)

    # 21. country (frequency encoded)
    country = df["league"].apply(_extract_country)
    country_freq = country.value_counts(normalize=True)
    out["country_encoded"] = country.map(country_freq).fillna(0.01)

    # 22. points_value
    out["points_value"] = pd.to_numeric(df["points"], errors="coerce").abs().fillna(0)

    # 23. perc_change
    out["perc_change"] = df["perc_change"].astype(float).fillna(0)

    # 24. source_is_pod -- binary flag: 1 if from POD (real/shadow), 0 if historical
    out["source_is_pod"] = df["source"].isin(["bet", "shadow"]).astype(int)

    # 25. data_era -- categorical: 0=2024 real bets, 1=gap backfill/historical, 2=2026 shadow
    era_map = {"bet": 0, "shadow": 2, "historical": 1}
    out["data_era"] = df["source"].map(era_map).fillna(1).astype(int)

    # 26. days_since_epoch -- continuous time feature (scaled 0-1)
    epoch = pd.Timestamp("2024-07-01", tz="UTC")
    # game_start_timestamp may be in seconds (historical) or milliseconds (POD)
    gst = df["game_start_timestamp"].astype(float)
    # Heuristic: if > 1e12, it's milliseconds
    gst_seconds = np.where(gst > 1e12, gst / 1000.0, gst)
    game_time = pd.to_datetime(
        pd.Series(gst_seconds, index=df.index), unit="s", utc=True, errors="coerce"
    )
    out["days_since_epoch"] = (game_time - epoch).dt.days.fillna(0).clip(0, 1000) / 1000.0

    # Store encoding maps as attributes for later use
    out.attrs["league_roi_map"] = league_roi_map
    out.attrs["sport_enc_map"] = sport_enc_map
    out.attrs["league_enc_map"] = league_enc_map

    return out


# Feature columns used for model training (all columns from build_features)
FEATURE_COLS = [
    "alert_staleness", "line_movement_velocity", "hour_of_day",
    "historical_league_roi", "implied_probability", "bet_probability",
    "prob_lift", "time_to_game", "bet_limit",
    "market_spread", "market_ml", "market_total",
    "period_game", "period_1h",
    "sport_encoded", "league_encoded",
    "book_id", "edge_pct", "under_trap_flag", "high_edge_flag",
    "country_encoded", "points_value", "perc_change",
    "source_is_pod", "data_era", "days_since_epoch",
]


def get_target(df: pd.DataFrame) -> pd.Series:
    """Compute target variable: 1 if bet was profitable (win_amount >= 97% of bet_amount)."""
    bet_amount = df["bet_amount"].astype(float).fillna(0)
    win_amount = df["win_amount"].astype(float).fillna(0)
    # For shadow/historical bets with is_winner directly
    mask_direct = df["source"].isin(["shadow", "historical"])
    target = pd.Series(0, index=df.index)
    target[~mask_direct] = (win_amount[~mask_direct] >= bet_amount[~mask_direct] * 0.97).astype(int)
    target[mask_direct] = df.loc[mask_direct, "is_winner"].astype(int)
    return target


# Training configuration for multi-source weighting
TRAINING_CONFIG = {
    "time_decay_halflife_days": 90,
    "source_weights": {
        "bet": 1.0,
        "shadow": 1.5,
        "historical": 0.8,
    },
    "sport_weights": {
        "Basketball": 1.3,
        "Baseball": 1.2,
        "Football": 1.1,
        "Soccer": 0.7,
        "Tennis": 0.9,
        "Hockey": 0.9,
        "MMA": 1.0,
    },
}


def compute_sample_weights(df: pd.DataFrame, config: dict = None) -> np.ndarray:
    """Compute per-sample training weights based on source, time, and sport.

    Combines three weight components:
    1. Source weight: real bets > shadow > historical
    2. Time decay: exponential decay with configurable half-life
    3. Sport relevance: upweight currently active/profitable sports

    Args:
        df: Raw DataFrame with source, game_start_timestamp, sport_id columns.
        config: Override for TRAINING_CONFIG. Uses module default if None.

    Returns:
        Array of weights, one per row in df.
    """
    cfg = config or TRAINING_CONFIG

    # 1. Source weights
    source_wt = df["source"].map(cfg["source_weights"]).fillna(0.8).astype(float).values

    # 2. Time decay: exp(-lambda * days_ago), where lambda = ln(2) / halflife
    halflife = cfg["time_decay_halflife_days"]
    decay_lambda = np.log(2) / halflife
    now_ts = datetime.now(timezone.utc).timestamp()
    game_ts = pd.to_numeric(df["game_start_timestamp"], errors="coerce").fillna(now_ts * 1000).values
    # Normalize: if > 1e12, it's milliseconds
    game_ts = np.where(game_ts > 1e12, game_ts / 1000.0, game_ts)
    days_ago = (now_ts - game_ts) / 86400.0
    days_ago = np.clip(days_ago, 0, 1000)
    time_wt = np.exp(-decay_lambda * days_ago)

    # 3. Sport weights
    sport_name = df["sport_id"].map(SPORT_MAP).fillna("Other")
    sport_wt = sport_name.map(cfg["sport_weights"]).fillna(0.8).astype(float).values

    # Combined weight (multiplicative)
    weights = source_wt * time_wt * sport_wt
    # Normalize so mean weight = 1.0
    mean_w = weights.mean()
    if mean_w > 0:
        weights = weights / mean_w
    return weights


def get_sport_category(sport_id: int) -> str:
    """Map sport_id to model category."""
    if sport_id == 3:
        return "nba"
    if sport_id == 9:
        return "mlb"
    return "general"


def split_by_sport(df_raw: pd.DataFrame, features: pd.DataFrame, target: pd.Series) -> dict:
    """Split data into sport-specific datasets.

    Returns dict of {sport_key: (features_df, target_series, raw_df)} for each sport model.
    """
    sport_col = df_raw["sport_id"]
    splits = {}
    for key, sport_ids in [("nba", [3]), ("mlb", [9]), ("general", None)]:
        if sport_ids:
            mask = sport_col.isin(sport_ids)
        else:
            mask = ~sport_col.isin([3, 9])
        if mask.sum() < 20:
            continue
        splits[key] = (
            features.loc[mask].copy(),
            target.loc[mask].copy(),
            df_raw.loc[mask].copy(),
        )
    return splits
