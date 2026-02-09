# Scoring, Grading & Backtest Design Specification

**Status:** Design Complete
**Author:** ML/Backtest Analyst
**Date:** February 9, 2026
**For:** Pipeline Engineer implementation reference

---

## Table of Contents

1. [Audit of Existing Grading Logic](#1-audit-of-existing-grading-logic)
2. [Comprehensive Grading for All Market Types](#2-comprehensive-grading-for-all-market-types)
3. [Backtesting Framework Design](#3-backtesting-framework-design)
4. [Training Data Integration](#4-training-data-integration)
5. [CLV Pipeline Design](#5-clv-pipeline-design)

---

## 1. Audit of Existing Grading Logic

### 1.1 Shadow Grading (`src/shadow_grading.py`)

**Data Source:** The Odds API (`api.the-odds-api.com/v4`) - free tier, 500 requests/month.

**Score Fetching:**
- `get_scores(sport_key, days_from=3)` fetches completed game scores per sport key.
- Sport keys mapped via `SPORT_KEY_MAP` (Basketball, Baseball, Football, Hockey, MMA, Tennis).
- Soccer uses `SOCCER_LEAGUE_MAP` for league-specific keys (9 leagues mapped).

**Event Matching (WEAK POINT):**
- `match_score_to_shadow_bet()` uses fuzzy string matching: checks if `home_team` or `away_team` appears anywhere in `event_name`.
- Time check: score timestamp within 2 hours of `game_start_timestamp`.
- **Gap:** Only checks `home in event_name or away in event_name` -- will false-match when one team name is a substring of another (e.g., "Portland" matching "Portland Trail Blazers vs Portland Timbers"). No bidirectional check that both teams match.

**Grading by Market:**

| Market | Function | Logic | Push Handling | Issues |
|--------|----------|-------|---------------|--------|
| Spread | `grade_spread_bet()` | Adds points to bet team's score, checks if > opponent | None (returns True/False only) | No push detection (`adjusted == opponent` returns False = loss) |
| Moneyline | `grade_moneyline_bet()` | Checks which team scored more; handles "draw" | None for ties in non-draw markets | Tie in non-draw moneyline returns `None` (ungraded), should be push for some sports |
| Total | `grade_total_bet()` | Sums scores, compares to points line | None (`total == points` returns None) | Push case returns None instead of explicit push |

**Profit Calculation:**
- `calculate_profit()` uses hardcoded -110 odds assumption (`amount * 0.91` for wins).
- **Gap:** Does not use the actual bet odds stored in `shadow_bet.bet_odds`. Massive inaccuracy for favorites/underdogs.

**Key Gaps Identified:**
1. No push detection for spreads (exact match = loss instead of push)
2. No push detection for totals (exact match = ungraded instead of push)
3. Profit calculation ignores actual odds
4. Fuzzy matching has false-positive risk
5. No period-specific grading (1H, 1Q scores not extracted)
6. No handling for cancelled/postponed games
7. No OT inclusion/exclusion rules
8. Soccer draws in moneyline handled, but other sports' ties not
9. No team total grading
10. No set spread/set total grading (Tennis, Volleyball)

### 1.2 Backtest Grading (`scripts/backtest_with_results.py`)

**Grading Function:** `grade_opportunity()` (lines 168-254)

| Market | Logic | Push Handling | Issues |
|--------|-------|---------------|--------|
| h2h (ML) | Winner determination by score comparison | `result = "P"` on tie | Correct for most US sports; incorrect for soccer where draw is a valid outcome, not a push |
| totals | `total > line` for Over, `total < line` for Under | `result = "P"` when `total == line` | Correct |
| spreads | `adjusted_score > opponent_score` after adding line | `result = "P"` when equal | Correct |

**Improvements over shadow_grading.py:**
- Uses event_id matching (no fuzzy matching needed)
- Push handling for all three markets
- Uses actual odds for profit calculation via `calculate_profit()`

**Key Gaps:**
1. No period-specific grading
2. No special market support (set spreads, corners, team totals, etc.)
3. Soccer h2h push should be "draw outcome not bet on" = loss, not push
4. No cancelled/postponed game handling

### 1.3 CLV Backfill (`scripts/backfill_clv.py`)

**Purpose:** Fetches historical odds snapshot ~1 hour before game start to capture closing line.

**Matching:** Uses `match_event()` with `normalize_team_name()` -- better than shadow_grading's fuzzy matching. Handles abbreviations and suffixes.

**CLV Calculation:**
```
CLV = (closing_implied_prob - bet_implied_prob) * 100
```
Positive CLV = we got a better price than the closing line.

**Key Gaps:**
1. Only fetches one snapshot per date/sport group -- may miss the true closing line
2. No Pinnacle-specific closing line extraction (falls back to first bookmaker)
3. No handling for line changes between snapshot and game start

---

## 2. Comprehensive Grading for All Market Types

### 2.1 Core Market Grading

#### 2.1.1 Moneyline (h2h)

```
Grade(bet_outcome, home_score, away_score, sport, is_draw_market):

  if game_cancelled or game_postponed:
    return VOID (refund)

  if sport == Soccer:
    # Three-way moneyline: home/draw/away are all distinct outcomes
    actual_result = HOME if home_score > away_score
                    DRAW if home_score == away_score
                    AWAY if away_score > home_score

    if bet_outcome matches actual_result: WIN
    else: LOSS
    # NOTE: There is no "push" in soccer ML. Draw is a real outcome.

  elif sport in [Basketball, Baseball, Football, Hockey, MMA]:
    # Two-way moneyline: tie = push (extremely rare in NBA/NFL due to OT)
    if home_score > away_score:
      winner = home_team
    elif away_score > home_score:
      winner = away_team
    else:
      return PUSH  # Ties in US sports (rare, mainly NFL/NHL regular season)

    if bet_outcome == winner: WIN
    else: LOSS

  elif sport in [Tennis, Volleyball]:
    # No draw possible in completed matches
    if bet_outcome == match_winner: WIN
    else: LOSS
```

**OT Rules by Sport:**
| Sport | OT Included in ML? | Notes |
|-------|--------------------|----|
| Basketball (NBA) | Yes | Games always have a winner |
| Basketball (NCAAB) | Yes | Games always have a winner |
| Football (NFL) | Yes | Regular season ties possible |
| Football (NCAAF) | Yes | Games always have a winner |
| Baseball (MLB) | Yes (extra innings) | Games always have a winner |
| Hockey (NHL) | Depends on book | Regulation-time ML excludes OT/SO; standard ML includes OT/SO. **Default to regulation-time for Pinnacle pricing** |
| Soccer | No OT in standard | 90 min + injury time only. Extra time/penalties only in knockout rounds -- separate market |
| MMA | Yes | Fights always end with a winner (unless draw/NC) |
| Tennis | Yes | Matches always complete |

#### 2.1.2 Spread

```
Grade(bet_team, spread_points, home_score, away_score):

  if game_cancelled or game_postponed:
    return VOID

  if bet_team == home_team:
    adjusted = home_score + spread_points
    opponent = away_score
  else:  # away team
    adjusted = away_score + spread_points
    opponent = home_score

  if adjusted > opponent: WIN
  elif adjusted < opponent: LOSS
  elif adjusted == opponent: PUSH  # Exact push on whole-number spreads
```

**Half-point spread note:** Lines like -3.5, +7.5 cannot push. Only whole-number spreads (and quarter-number Asian handicaps) can push.

**Asian Handicap (quarter lines):** POD includes quarter-line spreads like +0.25, -1.75. These split the bet:
```
Grade_Asian_Handicap(bet_team, spread_points, home_score, away_score):
  # e.g., +0.25 = half on +0 and half on +0.5
  lower = floor(spread_points * 2) / 2  # round down to nearest 0.5
  upper = ceil(spread_points * 2) / 2   # round up to nearest 0.5

  result_lower = grade_spread(bet_team, lower, home_score, away_score)
  result_upper = grade_spread(bet_team, upper, home_score, away_score)

  # Combine: each half independently
  profit = (profit_for(result_lower, half_stake) +
            profit_for(result_upper, half_stake))
```

**OT inclusion for spreads:** Same as moneyline rules per sport. Hockey spreads are typically regulation-time.

#### 2.1.3 Totals (Over/Under)

```
Grade(bet_side, total_line, home_score, away_score):

  if game_cancelled or game_postponed:
    return VOID

  actual_total = home_score + away_score

  if bet_side == "Over":
    if actual_total > total_line: WIN
    elif actual_total < total_line: LOSS
    else: PUSH
  elif bet_side == "Under":
    if actual_total < total_line: WIN
    elif actual_total > total_line: LOSS
    else: PUSH
```

**Quarter-line totals** (e.g., 210.25): Same Asian handicap split logic as spreads.

#### 2.1.4 Team Totals

Team totals are scored against a single team's score, not the combined total:

```
Grade(bet_side, total_line, team_score):

  if bet_side == "Over":
    if team_score > total_line: WIN
    elif team_score < total_line: LOSS
    else: PUSH
  elif bet_side == "Under":
    if team_score < total_line: WIN
    elif team_score > total_line: LOSS
    else: PUSH
```

**Team identification:** The market name includes the team (e.g., `"Total - Los Angeles Lakers"`). Parse the team name from the market string to determine which team's score to use.

### 2.2 Sport-Specific Markets

#### 2.2.1 Set Spread / Set Total (Tennis, Volleyball)

For Tennis and Volleyball, "Set Spread" and "Set Total" use the number of sets won, not game/point scores.

```
Grade_Set_Spread(bet_team, spread, sets_won_team, sets_won_opponent):
  adjusted = sets_won_team + spread
  if adjusted > sets_won_opponent: WIN
  elif adjusted < sets_won_opponent: LOSS
  else: PUSH

Grade_Set_Total(bet_side, line, total_sets):
  # total_sets = sets_won_home + sets_won_away (e.g., 3 in a 2-1 match)
  # Same as regular total logic
```

#### 2.2.2 Corners, Bookings, Shots on Goal (Soccer props)

These markets (e.g., `Corners Total`, `Corners Spread`, `Corners MoneyLine`) use stat-specific totals instead of game score. Grading logic is identical to standard markets but requires stat-specific data.

**Data source challenge:** The Odds API does not provide corner/booking/shot statistics. These markets **cannot be graded** with current data sources.

**Recommendation:** Mark these as `UNGRADED` with reason `"no_stat_source"`. Consider adding a soccer stats API (e.g., football-data.org, API-FOOTBALL) for future grading.

#### 2.2.3 Prop Markets (MMA, Baseball)

Markets like `Goes The Distance`, `Total Strikes`, `Total Takedowns`, `Total Strikeouts`, `Total Hits`:
- **Cannot be graded** with The Odds API alone.
- Require sport-specific stats APIs.
- **Recommendation:** Mark as `UNGRADED`. Low volume, not worth the API cost.

### 2.3 Period-Specific Grading

Periods from `get_period()` in `src/db/pod_alert.py`:

| Period Code | Meaning | Sports |
|-------------|---------|--------|
| `Game` | Full game | Basketball, Baseball, Football, MMA |
| `Reg` | Regulation (no OT) | Soccer, Hockey |
| `1H` | First half | Basketball, Football, Soccer, Baseball (1-5 innings) |
| `2H` | Second half | Basketball, Football, Soccer |
| `Q1`-`Q3` | Quarters | Basketball, Football |
| `P1`-`P3` | Periods/Sets | Hockey periods, Tennis/Volleyball sets |
| `Qual` | Qualifying | Tennis |
| `WinFnl` | Win Final | Tennis |

**Score requirements by period:**

| Period | Required Data | How to Get |
|--------|---------------|------------|
| Game/Reg | Final score | The Odds API scores endpoint |
| 1H | Half-time score | **NOT available** from The Odds API. Requires sport-specific API. |
| Q1-Q3 | Quarter scores | **NOT available** from The Odds API. |
| P1-P3 | Period/set scores | **NOT available** from The Odds API for periods. Set scores available for Tennis from some APIs. |

**Recommendation for period grading:**
1. **Phase 1 (Now):** Grade only `Game` and `Reg` period bets using The Odds API.
2. **Phase 2 (Future):** Integrate period-specific score sources:
   - NBA: `nba_api` Python package or `api.sportradar.com`
   - NFL/NCAAF: ESPN API or Sportradar
   - Soccer: API-FOOTBALL for half-time scores
   - NHL: NHL Stats API for period scores
3. Mark `1H`, `Q1`, `P1`, etc. bets as `UNGRADED` with reason `"period_scores_unavailable"`.

### 2.4 Edge Cases

#### Cancelled / Postponed Games
```
if game.status in ["cancelled", "postponed", "abandoned"]:
  return VOID  # Bet is refunded, profit = 0

if game.status == "suspended" and partial_score_available:
  # Some books grade suspended games based on partial results
  # if the game reached a "natural conclusion point"
  return VOID  # Default to VOID unless specific book rules apply
```

#### Walkovers (Tennis)
If a player retires or withdraws before the match starts, most books void all bets. If retirement happens mid-match, rules vary by book -- default to VOID for consistency.

#### Draw/No Contest (MMA)
- No Contest: VOID (refund)
- Draw: ML bets on either fighter = LOSS. Only "Draw" outcome bets = WIN.

#### Shortened Games (Baseball)
- If game is called after 5 innings (4.5 if home team leading), it counts as official.
- Games called before: VOID.
- For 1H (first 5 innings) bets: official if 5 innings completed.

---

## 3. Backtesting Framework Design

### 3.1 Architecture Overview

```
                    +------------------+
                    | Strategy Config  |
                    | (from STRATEGIES |
                    |  dict or custom) |
                    +--------+---------+
                             |
                    +--------v---------+
                    | Historical Data  |
                    | Loader           |
                    | (unified schema) |
                    +--------+---------+
                             |
              +--------------+--------------+
              |                             |
    +---------v----------+    +-------------v---------+
    | Opportunity Finder |    | Walk-Forward          |
    | (edge calculation, |    | Simulation Engine     |
    |  strategy filters) |    | (train on D, sim D+N) |
    +---------+----------+    +-------------+---------+
              |                             |
    +---------v----------+    +-------------v---------+
    | Bet Sizer          |    | ML Model (optional)   |
    | (Kelly/fixed/strat)|    | (predict_is_good)     |
    +---------+----------+    +-------------+---------+
              |                             |
              +--------------+--------------+
                             |
                    +--------v---------+
                    | Grader           |
                    | (Section 2 logic)|
                    +--------+---------+
                             |
                    +--------v---------+
                    | P&L Calculator   |
                    | & Metrics        |
                    +------------------+
```

### 3.2 Input Specification

```python
@dataclass
class BacktestConfig:
    # Strategy
    strategy_name: str           # Key into STRATEGIES dict, or "custom"
    custom_strategy: dict = None # If strategy_name == "custom"

    # Data range
    start_date: datetime         # Inclusive
    end_date: datetime           # Exclusive
    sports: list[str] = None     # Filter by sport name, None = all

    # Bet sizing
    sizing_method: str = "fixed" # "fixed", "kelly", "strategy"
    fixed_unit: float = 10.0     # For fixed sizing
    kelly_fraction: float = 0.25 # For fractional Kelly
    bankroll: float = 1000.0     # Starting bankroll

    # ML integration (optional)
    use_ml_filter: bool = False  # Apply ML model as filter
    ml_model_path: str = None    # Path to saved model

    # Walk-forward simulation
    walk_forward: bool = False
    train_window_days: int = 90
    test_window_days: int = 7
    retrain_frequency_days: int = 7  # Re-train every N days

    # Filters
    min_edge: float = 2.0
    max_edge: float = 50.0
    max_time_to_game_hours: float = 96.0
    min_bet_limit: int = 500
```

### 3.3 Process Pipeline

**Step 1: Load Historical Data**
```python
def load_historical_data(config: BacktestConfig) -> pd.DataFrame:
    """
    Load from unified historical_odds table.
    Returns DataFrame with columns:
      timestamp, event_id, sport, league, home_team, away_team,
      commence_time, market, outcome, point, sharp_price (Pinnacle),
      soft_book, soft_price, period
    """
```

**Step 2: Identify Opportunities**
```python
def find_opportunities(data: pd.DataFrame, config: BacktestConfig) -> pd.DataFrame:
    """
    For each (event, market, outcome, point) combination:
    1. Find Pinnacle price as sharp reference
    2. Find best soft book price
    3. Calculate edge = (soft_decimal * sharp_prob) - 1
    4. Apply strategy filters (min_edge, allowed_markets, etc.)
    5. Apply timing filters (time_to_game, staleness)
    Returns opportunity DataFrame.
    """
```

**Step 3: Size Bets**
```python
def size_bets(opportunities: pd.DataFrame, config: BacktestConfig,
              bankroll_series: pd.Series = None) -> pd.DataFrame:
    """
    Assigns bet_amount to each opportunity based on sizing_method:

    fixed: config.fixed_unit for all bets
    strategy: Uses STRATEGIES multiplier * base_bet (matches shadow_betting.py)
    kelly: f * bankroll * (edge / (decimal_odds - 1))
           where f = kelly_fraction, edge from sharp pricing
    """
```

**Step 4: Apply ML Filter (Optional)**
```python
def apply_ml_filter(opportunities: pd.DataFrame,
                    config: BacktestConfig) -> pd.DataFrame:
    """
    Load model, build features for each opportunity,
    filter to only those where model.predict_is_good() == True.
    """
```

**Step 5: Grade Against Results**
```python
def grade_all(opportunities: pd.DataFrame,
              scores: dict[str, GameScore]) -> pd.DataFrame:
    """
    For each opportunity:
    1. Look up game result by event_id
    2. Call appropriate grading function from Section 2
    3. Set result = W/L/P/VOID/UNGRADED
    4. Calculate profit using actual odds
    """
```

**Step 6: Compute Metrics**
```python
def compute_backtest_metrics(graded: pd.DataFrame,
                             config: BacktestConfig) -> BacktestResult:
    """Returns comprehensive metrics."""
```

### 3.4 Output Specification

```python
@dataclass
class BacktestResult:
    # Summary
    total_bets: int
    graded_bets: int
    ungraded_bets: int
    wins: int
    losses: int
    pushes: int
    voids: int

    # P&L
    total_wagered: float
    total_profit: float
    roi_pct: float                   # profit / wagered * 100
    win_rate: float                  # wins / (wins + losses)

    # Risk metrics
    sharpe_ratio: float              # daily_returns.mean() / daily_returns.std() * sqrt(252)
    max_drawdown_pct: float          # max peak-to-trough in cumulative P&L
    max_drawdown_duration_days: int  # longest drawdown period
    profit_factor: float             # gross_wins / gross_losses
    kelly_growth_rate: float         # geometric mean return

    # CLV metrics
    avg_clv_pct: float               # average CLV across all bets
    clv_win_correlation: float       # correlation between CLV and win rate

    # Time series
    daily_pnl: pd.Series             # date-indexed daily P&L
    cumulative_pnl: pd.Series        # date-indexed cumulative P&L
    bankroll_series: pd.Series       # if Kelly sizing, bankroll over time

    # Breakdowns
    by_sport: dict[str, dict]        # metrics per sport
    by_market: dict[str, dict]       # metrics per market type
    by_book: dict[str, dict]         # metrics per sportsbook
    by_edge_bucket: dict[str, dict]  # metrics per edge range
    by_month: dict[str, dict]        # metrics per month

    # Individual bets (for drill-down)
    bet_log: pd.DataFrame            # full log of every bet + result
```

### 3.5 Metric Calculations

**ROI:**
```python
roi = total_profit / total_wagered * 100
# Only count W and L bets in wagered (not pushes/voids)
```

**Sharpe Ratio:**
```python
daily_returns = daily_pnl / daily_wagered  # daily ROI
sharpe = daily_returns.mean() / daily_returns.std() * np.sqrt(252)
# Use 252 for annualization (trading days equivalent)
```

**Max Drawdown:**
```python
cumulative = cumulative_pnl
running_max = cumulative.cummax()
drawdown = cumulative - running_max
max_drawdown = drawdown.min()
max_drawdown_pct = max_drawdown / running_max.at[drawdown.idxmin()] * 100
```

**Profit Factor:**
```python
gross_wins = sum(profit for profit in profits if profit > 0)
gross_losses = abs(sum(profit for profit in profits if profit < 0))
profit_factor = gross_wins / gross_losses if gross_losses > 0 else float('inf')
```

### 3.6 Walk-Forward Simulation

The walk-forward engine simulates realistic production conditions:

```
Timeline:
  |---Train Window---|---Test Window---|---Retrain---|---Test---|  ...
  |     90 days      |     7 days      |   re-train  |  7 days  |

For each step:
  1. Train model on data up to date D
  2. Simulate betting from D+1 to D+N using that model
  3. Record all bets and P&L
  4. Advance: D = D+N, retrain if retrain_frequency reached
```

```python
def walk_forward_backtest(config: BacktestConfig) -> BacktestResult:
    all_bets = []
    current_date = config.start_date + timedelta(days=config.train_window_days)

    while current_date < config.end_date:
        # Train on all data up to current_date
        train_data = load_data(config.start_date, current_date)
        model = train_model(train_data)

        # Simulate test window
        test_end = min(current_date + timedelta(days=config.test_window_days),
                       config.end_date)
        test_opps = find_opportunities(
            load_data(current_date, test_end), config)

        # Filter with model
        if config.use_ml_filter:
            test_opps = apply_ml_filter(test_opps, model)

        # Grade and record
        graded = grade_all(test_opps, scores)
        all_bets.append(graded)

        current_date = test_end

    return compute_backtest_metrics(pd.concat(all_bets), config)
```

---

## 4. Training Data Integration

### 4.1 Feature Mapping to Historical Data

The ML v2 pipeline uses 23 features defined in `FEATURE_COLS` (`src/ml/v2/features.py`). Here is how each maps to historical data:

| # | Feature | Source | Historical Availability | Notes |
|---|---------|--------|------------------------|-------|
| 1 | `alert_staleness` | `game_start_timestamp - alert_timestamp` | Reconstructable | For historical backfill: use `odds_snapshot_timestamp` as proxy for alert time |
| 2 | `line_movement_velocity` | `perc_change / time_to_game_seconds` | Partially | Requires multiple snapshots to compute. Approximate from consecutive historical odds snapshots. |
| 3 | `hour_of_day` | `game_start_timestamp` | Yes | Directly from commence_time |
| 4 | `historical_league_roi` | Target encoding from training data | Yes | Computed during training |
| 5 | `implied_probability` | `no_vig_price` (Pinnacle) | Yes | Compute from Pinnacle odds in historical snapshot |
| 6 | `bet_probability` | Actual bet odds | Yes | From soft book odds in snapshot |
| 7 | `prob_lift` | `(implied_prob - bet_prob) / implied_prob` | Yes | Derived from #5 and #6 |
| 8 | `time_to_game` | `time_to_game_seconds / 3600` | Yes | `commence_time - snapshot_time` |
| 9 | `bet_limit` | POD bet_limit field | **POD-specific** | Not available in The Odds API historical data. **Use default (1000) or impute from sport/league.** |
| 10 | `market_spread` | market == "Spread" | Yes | From market type |
| 11 | `market_ml` | market == "MoneyLine" | Yes | From market type |
| 12 | `market_total` | market == "Total" | Yes | From market type |
| 13 | `period_game` | period in ["Reg", "Game"] | Partial | The Odds API only provides full-game odds. Set to 1 for all historical data. |
| 14 | `period_1h` | period == "1H" | No | Historical data from The Odds API is full-game only |
| 15 | `sport_encoded` | Frequency encoding | Yes | From sport key |
| 16 | `league_encoded` | Frequency encoding | Yes | From league/sport key |
| 17 | `book_id` | Sportsbook identifier | Yes | Map from book key (e.g., "betonlineag" -> book_id 3) |
| 18 | `edge_pct` | `prob_lift * 100` | Yes | Derived |
| 19 | `under_trap_flag` | Under + edge > 5% | Yes | Derived from outcome + edge |
| 20 | `high_edge_flag` | ML/Spread + edge > 10% | Yes | Derived from market + edge |
| 21 | `country_encoded` | Frequency encoding from league | Yes | Parse from league name |
| 22 | `points_value` | Spread/total line value | Yes | From odds data point field |
| 23 | `perc_change` | Line movement percentage | Partial | Requires consecutive snapshots. Compute as `(old_odds - new_odds) / old_odds * 100`. |

**Summary:** 19 of 23 features are directly available or easily derived from historical odds API data. 4 features have caveats:
- `bet_limit`: POD-specific. Impute with sport-level defaults.
- `line_movement_velocity` and `perc_change`: Require multiple snapshots. Approximate or set to 0.
- `period_1h`: Historical API only has full-game data. Always 0 for historical.

### 4.2 Feature Reconstruction for Historical Data

```python
def build_features_from_historical(snapshot: pd.DataFrame,
                                   pinnacle_odds: pd.Series,
                                   soft_odds: pd.Series,
                                   commence_time: pd.Series,
                                   snapshot_time: datetime) -> pd.DataFrame:
    """
    Reconstruct the 23 FEATURE_COLS from historical odds data.

    snapshot: Historical odds snapshot from The Odds API
    pinnacle_odds: Pinnacle odds (American) per opportunity
    soft_odds: Soft book odds (American) per opportunity
    """
    features = pd.DataFrame()

    # Timing features
    time_to_game_s = (commence_time - snapshot_time).dt.total_seconds()
    features["alert_staleness"] = time_to_game_s.clip(lower=0)
    features["time_to_game"] = time_to_game_s / 3600.0
    features["hour_of_day"] = commence_time.dt.hour

    # Odds features
    features["implied_probability"] = pinnacle_odds.apply(american_to_prob)
    features["bet_probability"] = soft_odds.apply(american_to_prob)
    features["prob_lift"] = (
        (features["implied_probability"] - features["bet_probability"]) /
        features["implied_probability"]
    ).clip(-1, 1)
    features["edge_pct"] = features["prob_lift"] * 100

    # Imputed/default features
    features["bet_limit"] = 1000  # default
    features["line_movement_velocity"] = 0  # unknown from single snapshot
    features["perc_change"] = 0  # unknown from single snapshot

    # Market/period flags (from market column)
    # ... (standard encoding)

    return features
```

### 4.3 Period-Aware Training Strategy

**Recommended approach: Unified model with period as feature (option B).**

**Options evaluated:**

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| A. Separate models per period | Train Game model, 1H model, etc. | Clean separation | Insufficient 1H/Q data. Only ~5% of bets are non-game period. |
| B. Unified with period features | Single model, `period_game` and `period_1h` as features | More training data, model learns period effects | Historical data is all full-game, may not generalize to 1H |
| C. Rolling window only | Train on last N days regardless | Avoids era shift | Small training sets |

**Justification for B:**
- Historical data (The Odds API) is all full-game, so `period_game=1, period_1h=0` for all historical rows.
- POD data includes 1H/Q alerts. The model can learn from the period features when POD data is included.
- The core edge signals (implied_prob, bet_prob, prob_lift) are period-agnostic -- a mispriced line is mispriced regardless of period.

### 4.4 Handling the Data Gap (Oct 2024 - Feb 2026)

**Problem:** 15-month gap between last real bets and first shadow bets. Sport distribution completely shifted (Soccer-heavy -> Basketball-heavy).

**Recommended data weighting strategy:**

```python
def compute_sample_weights(df: pd.DataFrame) -> np.ndarray:
    """
    Compute training sample weights using exponential time decay
    + era-specific adjustments.
    """
    # Base: exponential decay with half-life of 90 days
    now = datetime.utcnow()
    days_ago = (now - df["game_start_timestamp"]).dt.days
    time_weight = np.exp(-0.693 * days_ago / 90)  # half-life = 90 days

    # Era adjustment: upweight recent shadow bets
    era_weight = np.where(
        df["source"] == "shadow",
        1.5,  # 50% boost for shadow bets (recent, current sport mix)
        1.0
    )

    # Sport relevance: upweight sports we're actively betting
    active_sports = {"Basketball", "Baseball", "Football", "MMA", "Tennis"}
    sport_weight = np.where(
        df["sport"].isin(active_sports),
        1.2,
        0.8
    )

    return time_weight * era_weight * sport_weight
```

**XGBoost integration:**
```python
model.fit(X, y, sample_weight=compute_sample_weights(raw_df))
```

### 4.5 Training Data Pipeline

```
Data Sources:
  1. bet table + pod_alert (4,177 graded, Jul-Oct 2024)
  2. shadow_bet table (1,078 graded + grading 89K ungraded)
  3. Historical odds (The Odds API) -> synthetic opportunities

Pipeline:
  a) Load all three sources into unified DataFrame
  b) Compute features via build_features() or build_features_from_historical()
  c) Compute target: is_winner for graded bets, synthetic grading for historical
  d) Apply sample weights
  e) Split by sport if enough data (nba/mlb/general)
  f) Walk-forward CV to evaluate
  g) Train final model on all data
```

---

## 5. CLV Pipeline Design

### 5.1 Overview

CLV (Closing Line Value) measures whether we got a better price than the closing line. It is the strongest predictor of long-term profitability -- bettors who consistently beat the closing line will be profitable.

### 5.2 Closing Line Capture Methodology

**Definition:** The closing line is Pinnacle's odds at the moment the game starts (or the last available snapshot before kickoff).

**Current approach (backfill_clv.py):** Fetches one historical snapshot ~1 hour before game start. This is a reasonable approximation but may miss late line movements.

**Improved methodology:**

```python
def capture_closing_line(event_id: str, sport_key: str,
                         commence_time: datetime) -> ClosingLineData:
    """
    Capture closing line with multiple snapshot strategy.

    Ideal: Query at T-5min, T-15min, T-30min, T-60min
    API constraint: Historical API returns next available snapshot AFTER
                    the requested timestamp.

    Strategy:
      1. Primary: Snapshot at T-10min (closest to actual close)
      2. Fallback: Snapshot at T-30min
      3. Fallback: Snapshot at T-60min
      4. Use Pinnacle odds if available, else consensus of sharp books
    """
    target_times = [
        commence_time - timedelta(minutes=10),
        commence_time - timedelta(minutes=30),
        commence_time - timedelta(minutes=60),
    ]

    for target in target_times:
        snapshot = fetch_historical_odds(sport_key, target.isoformat())
        if snapshot and event_id in snapshot:
            pinnacle = extract_pinnacle_odds(snapshot[event_id])
            if pinnacle:
                return ClosingLineData(
                    closing_odds=pinnacle,
                    snapshot_time=target,
                    source="pinnacle",
                    minutes_before_start=(commence_time - target).minutes
                )

    return None
```

**Real-time capture (for live system):**
```python
# In the main betting loop, after bet placement:
def schedule_closing_line_capture(bet_id: int, event_id: str,
                                   commence_time: datetime):
    """
    Schedule a job to capture the closing line just before game start.
    Uses APScheduler or similar.
    """
    capture_time = commence_time - timedelta(minutes=5)
    scheduler.add_job(
        capture_and_store_closing_line,
        trigger="date",
        run_date=capture_time,
        args=[bet_id, event_id],
    )
```

### 5.3 CLV Calculation

```python
def calculate_clv(bet_odds: int, closing_odds: int) -> CLVResult:
    """
    Calculate CLV in multiple formats.

    Args:
        bet_odds: American odds at time of bet placement
        closing_odds: American odds at close (Pinnacle)

    Returns:
        CLVResult with percentage and cents measures
    """
    bet_prob = american_to_prob(bet_odds)
    close_prob = american_to_prob(closing_odds)

    # Method 1: Probability CLV (current implementation)
    # Positive = we got a better price (lower probability = higher payout)
    clv_prob = (close_prob - bet_prob) * 100  # in percentage points

    # Method 2: No-vig CLV
    # More accurate: removes vig from closing line first
    # Requires both sides of the closing market
    # clv_novig = (close_novig_prob - bet_prob) * 100

    # Method 3: Cents CLV
    # How many cents per dollar of edge
    bet_decimal = american_to_decimal(bet_odds)
    close_decimal = american_to_decimal(closing_odds)
    clv_cents = ((bet_decimal / close_decimal) - 1) * 100

    return CLVResult(
        clv_prob_pct=clv_prob,
        clv_cents=clv_cents,
        bet_implied_prob=bet_prob,
        closing_implied_prob=close_prob,
    )
```

### 5.4 CLV Storage Schema

Add to the `bet` and `shadow_bet` tables:

```sql
-- For bet table (already partially exists)
ALTER TABLE bet ADD COLUMN IF NOT EXISTS closing_odds INTEGER;
ALTER TABLE bet ADD COLUMN IF NOT EXISTS closing_timestamp INTEGER;
ALTER TABLE bet ADD COLUMN IF NOT EXISTS clv_prob_pct REAL;
ALTER TABLE bet ADD COLUMN IF NOT EXISTS clv_cents REAL;
ALTER TABLE bet ADD COLUMN IF NOT EXISTS closing_source TEXT;  -- 'pinnacle', 'consensus', 'manual'

-- For shadow_bet table (new columns)
ALTER TABLE shadow_bet ADD COLUMN IF NOT EXISTS closing_odds INTEGER;
ALTER TABLE shadow_bet ADD COLUMN IF NOT EXISTS closing_timestamp INTEGER;
ALTER TABLE shadow_bet ADD COLUMN IF NOT EXISTS clv_prob_pct REAL;
ALTER TABLE shadow_bet ADD COLUMN IF NOT EXISTS clv_cents REAL;
```

### 5.5 CLV as a Feature

CLV should be used as a **validation metric**, not a training feature, because:
1. CLV is not known at bet placement time (it's a post-hoc measure).
2. Using CLV as a feature would be data leakage.

However, CLV can be used to:
- **Validate strategies:** Strategies with positive CLV are fundamentally sound.
- **Detect stale alerts:** Negative CLV suggests the line moved against us before we could bet.
- **Calibrate edge estimates:** Compare POD edge_pct to realized CLV to detect systematic over/under-estimation.

```python
def clv_validation_report(bets: pd.DataFrame) -> dict:
    """
    Generate CLV validation report.

    Key questions:
    1. What fraction of bets have positive CLV?
    2. Is CLV correlated with win rate?
    3. Does higher edge_pct at alert time translate to higher CLV?
    4. Which sports/markets have best CLV capture?
    """
    return {
        "pct_positive_clv": (bets["clv_prob_pct"] > 0).mean(),
        "mean_clv": bets["clv_prob_pct"].mean(),
        "clv_win_rate_corr": bets["clv_prob_pct"].corr(bets["is_winner"]),
        "edge_clv_corr": bets["edge_pct"].corr(bets["clv_prob_pct"]),
        "by_sport": bets.groupby("sport")["clv_prob_pct"].agg(["mean", "count"]).to_dict(),
        "by_market": bets.groupby("market")["clv_prob_pct"].agg(["mean", "count"]).to_dict(),
    }
```

### 5.6 CLV Backfill Priority

Given the 500 requests/month API limit, prioritize CLV backfill:

1. **Priority 1:** Recent shadow bets (Feb 2026) -- most actionable for strategy validation.
2. **Priority 2:** Historical bet table entries with `closing_odds IS NULL` -- validates real betting performance.
3. **Priority 3:** Historical odds for backtest synthetic data -- lower priority, can use single snapshot.

**API budget allocation:**
- 300 requests/month for real-time closing line capture (new bets)
- 150 requests/month for backfill of graded shadow bets
- 50 requests/month for ad-hoc analysis

---

## Appendix A: Grading Function Signatures

```python
@dataclass
class GradeResult:
    result: str           # "W", "L", "P" (push), "VOID", "UNGRADED"
    profit: float         # Positive for win, negative for loss, 0 for push/void
    reason: str = ""      # For VOID/UNGRADED: explanation
    home_score: int = None
    away_score: int = None
    period_scores: dict = None  # {"1H": [55, 48], "Q1": [28, 22], ...}

def grade_bet(
    market: str,           # "MoneyLine", "Spread", "Total", "Set Spread", etc.
    outcome: str,          # Team name, "Over", "Under", "Draw"
    points: float,         # Spread/total line (0 for ML)
    sport: str,            # "Basketball", "Soccer", etc.
    period: str,           # "Game", "Reg", "1H", "Q1", "P1", etc.
    home_team: str,
    away_team: str,
    home_score: float,     # Final (or period) score
    away_score: float,
    bet_odds: int,         # American odds at placement
    bet_amount: float,
    game_status: str = "completed",  # "completed", "cancelled", "postponed"
) -> GradeResult:
    """
    Universal grading function. Routes to market-specific logic.
    """
```

## Appendix B: The Odds API Sport Key Reference

| Sport | Primary Key | Additional Keys |
|-------|------------|-----------------|
| NBA | `basketball_nba` | |
| NCAAB | `basketball_ncaab` | |
| NFL | `americanfootball_nfl` | |
| NCAAF | `americanfootball_ncaaf` | |
| MLB | `baseball_mlb` | |
| NHL | `icehockey_nhl` | |
| MMA | `mma_mixed_martial_arts` | |
| Soccer (EPL) | `soccer_epl` | |
| Soccer (La Liga) | `soccer_spain_la_liga` | |
| Soccer (Bundesliga) | `soccer_germany_bundesliga` | |
| Soccer (Serie A) | `soccer_italy_serie_a` | |
| Soccer (Ligue 1) | `soccer_france_ligue_one` | |
| Soccer (MLS) | `soccer_usa_mls` | |
| Soccer (Champions League) | `soccer_uefa_champs_league` | |
| Tennis (ATP) | `tennis_atp_french_open` | varies by tournament |

## Appendix C: Book ID Mapping

From `src/ml/v2/features.py` and sportsbook config:

| book_id | Book Name | Odds API Key | Notes |
|---------|-----------|-------------|-------|
| 1 | Bovada | `bovada` | |
| 2 | BetUS | `betus` | |
| 3 | BetOnline | `betonlineag` | Primary book |
| 4 | EveryGame | `everygame` | |
| 5 | NitroBetting | - | Merged to 6 (BetWhale) |
| 6 | BetWhale | - | |
| 7 | SportsBetting | - | Merged to 3 (BetOnline) |
| 8 | BetNow | - | |

## Appendix D: Priority Implementation Order

1. **Fix shadow_grading.py push handling** -- Quick win, fixes data quality.
2. **Fix profit calculation to use actual odds** -- Critical for accurate P&L.
3. **Implement universal `grade_bet()` function** -- Foundation for everything else.
4. **Build backtest runner** with BacktestConfig + BacktestResult.
5. **Add CLV columns** to shadow_bet table.
6. **Implement real-time CLV capture** in betting loop.
7. **Build historical feature reconstruction** for The Odds API data.
8. **Implement walk-forward simulation** engine.
9. **Add sample weighting** to ML training pipeline.
10. **Integrate period-specific score sources** (Phase 2, requires new APIs).
