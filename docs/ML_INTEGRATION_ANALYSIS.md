# ML Integration Analysis & Recommendations

**Status:** Analysis Complete
**Author:** ML/Backtest Analyst
**Date:** February 9, 2026
**Depends on:** [SCORING_AND_BACKTEST_DESIGN.md](SCORING_AND_BACKTEST_DESIGN.md), [DATA_COVERAGE_MATRIX.md](DATA_COVERAGE_MATRIX.md)

---

## 1. Data Quality Audit

### 1.1 Current Data Inventory

| Source | Total Records | Graded | Grading Rate | Time Range |
|--------|--------------|--------|-------------|------------|
| Real bets (`bet`) | 6,192 | 4,177 | 67.4% | Jul - Oct 2024, Feb 2026 |
| Shadow bets (`shadow_bet`) | 89,911 | 1,078 | 1.2% | Feb 1-9, 2026 |
| POD alerts (`pod_alert`) | 423,674 | N/A | N/A | Jul 2024 - Feb 2026 (with gap) |
| Historical odds | 0 | N/A | N/A | Not yet ingested |
| Game results | 0 | N/A | N/A | Not yet ingested |

### 1.2 Graded Shadow Bets -- Quality Assessment

Of 1,078 graded shadow bets (all Basketball, Feb 1-2 2026):

| Edge Bucket | Count | Win Rate | Notes |
|-------------|-------|----------|-------|
| 3-5% | 494 | 54.3% | Reasonable -- slightly above 50% expected |
| 5-7% | 170 | 21.2% | **Suspiciously low** -- under trap effect |
| 7-10% | 192 | 23.4% | **Suspiciously low** -- confirmed under trap |
| 10%+ | 222 | 93.2% | **Extremely high** -- genuine edge at high levels |

The 5-10% bucket being at ~22% win rate vs 93.2% at 10%+ confirms the Under Trap pattern documented in `EDGE_ANALYSIS_FEB2026.md`. This is not a data quality issue -- it is a genuine market signal.

### 1.3 Real Bets -- Quality Assessment

4,177 graded real bets (Jul-Oct 2024), sport breakdown:

| Sport | Bets | Win Rate | Assessment |
|-------|------|----------|------------|
| Soccer | 2,271 | 48.5% | Slightly below 50% -- consistent with soccer being harder to beat |
| Baseball | 605 | 58.2% | Strong edge -- MLB totals historically profitable |
| Basketball | 532 | 52.4% | Modest edge -- mid-season 2024 |
| Football | 370 | 52.2% | Modest edge |
| Tennis | 197 | 51.3% | Barely above breakeven |
| Hockey | 78 | 52.6% | Small sample |
| Handball | 71 | 47.9% | Below 50% -- no edge |
| MMA | 42 | 71.4% | Very high but tiny sample |

### 1.4 POD Alert Feature Completeness

| Feature Field | Available | Rate | Notes |
|---------------|-----------|------|-------|
| `perc_change` | 413,490 | 97.6% | Available for alert-triggered rows |
| `time_to_game_seconds` | 423,674 | 100% | Always present |
| `bet_limit` | 10,183 | **2.4%** | Only from event scraper (non-alert rows) |
| `no_vig_price` | 10,183 | **2.4%** | Only from event scraper (non-alert rows) |
| `change_from/to` | ~413K | ~97.6% | Matches perc_change availability |

**Critical finding:** `bet_limit` and `no_vig_price` are only populated for ~2.4% of alerts (those fetched via the event scraper, not the alert stream). This means:
- The ML feature `bet_limit` will be 1000 (default) for 97.6% of training data
- `implied_probability` (derived from `no_vig_price`) will be unreliable for most alert-only rows
- **Recommendation:** For historical reconstruction, impute `bet_limit` at sport-level medians. Use `change_to` odds as a proxy for Pinnacle pricing when `no_vig_price` is missing.

### 1.5 The 15-Month Gap Problem

| Period | Data Available | Assessment |
|--------|---------------|------------|
| Jul-Oct 2024 | 4,177 real bets + 280K+ POD alerts | Full coverage, Soccer-dominated |
| Nov 2024 - Jan 2026 | ~2,000 POD alerts (Jul 2025 batch only) | **CRITICAL GAP** |
| Feb 2026 | 89,911 shadow bets + ~36K POD alerts | Basketball-dominated |

**Sport distribution shift:**
- 2024: 54% Soccer, 13% Basketball, 10% Baseball
- 2026: 52% Soccer (shadow), 35% Basketball (shadow), <1% Baseball

This is a **regime change**, not just a gap. A model trained on 2024 data will have learned Soccer-heavy patterns and will apply them to a Basketball-heavy environment.

---

## 2. Feature Reconstruction for Historical Data

### 2.1 Feature Availability Matrix

| # | Feature | From Real Bets | From Shadow Bets | From Hist. Odds API | From Football-data CSV | Imputation Strategy |
|---|---------|---------------|------------------|--------------------|-----------------------|---------------------|
| 1 | `alert_staleness` | Direct | Direct | Approximate (snapshot_time - commence_time) | None (set to median) | Time-based proxy |
| 2 | `line_movement_velocity` | Direct | Direct via alert | Requires 2+ snapshots | None | Set to 0 or exclude |
| 3 | `hour_of_day` | Direct | Direct | Direct | Direct | None needed |
| 4 | `historical_league_roi` | Computed | Computed | Computed from backtest | Computed from backtest | Target encoding |
| 5 | `implied_probability` | Direct (no_vig) | Direct (no_vig) | From Pinnacle odds | From PSH/PSD/PSA | None needed |
| 6 | `bet_probability` | Direct (line_odds) | Direct (bet_odds) | From soft book odds | From B365/BW odds | None needed |
| 7 | `prob_lift` | Derived | Derived | Derived | Derived | None needed |
| 8 | `time_to_game` | Direct | Direct | Derived | None (set to 24h default) | Sport-level median |
| 9 | `bet_limit` | Direct (2.4%) | Via alert (2.4%) | **Not available** | **Not available** | Sport-level default |
| 10-12 | `market_*` flags | Direct | Direct | Direct | Direct | None needed |
| 13-14 | `period_*` flags | Direct | Direct | All `period_game=1` | All `period_game=1` | None needed |
| 15 | `sport_encoded` | Direct | Direct | Direct | Fixed (Soccer=1.0) | None needed |
| 16 | `league_encoded` | Direct | Direct | Derived | Direct | Frequency encoding |
| 17 | `book_id` | Direct | 0 (shadow) | Mapped from book key | Mapped from column | Book ID mapping |
| 18 | `edge_pct` | Derived | Derived | Derived | Derived | None needed |
| 19 | `under_trap_flag` | Derived | Derived | Derived | Derived | None needed |
| 20 | `high_edge_flag` | Derived | Derived | Derived | Derived | None needed |
| 21 | `country_encoded` | Derived | Derived | Derived | Derived | None needed |
| 22 | `points_value` | Direct | Direct | Direct | Direct (AHh) | None needed |
| 23 | `perc_change` | Direct | Via alert | Requires 2+ snapshots | None | Set to 0 |

**Summary:** 19/23 features are directly available or easily derived. 4 features need special handling:
- `bet_limit` (feature 9): Impute with sport defaults: Basketball=5000, Soccer=1000, Football=5000, Baseball=3000
- `line_movement_velocity` (feature 2): Set to 0 for single-snapshot historical data. This feature will only be informative for POD-sourced data.
- `perc_change` (feature 23): Same as above. Set to 0 for historical data.
- `alert_staleness` (feature 1): For historical data, use `commence_time - snapshot_time` as proxy.

### 2.2 Feature Distribution Comparison Concern

Features 2, 9, and 23 will have fundamentally different distributions between POD data and historical reconstruction:
- POD data: `bet_limit` ranges from 500 to 50,000; `perc_change` from 3% to 30%
- Historical: `bet_limit` = constant (imputed); `perc_change` = 0

**Recommendation:** When mixing data sources, add a binary `source_is_pod` feature to let the model learn that these features are only meaningful for POD-sourced rows.

---

## 3. Model Training Strategy

### 3.1 Option Analysis: How to Handle the Gap

**Option A: 2024 data only (real bets)**
- Pros: Clean data, known outcomes, consistent features
- Cons: 4,177 samples, Soccer-dominated, 15 months stale
- Expected: Overfits to 2024 Soccer patterns

**Option B: 2026 shadow bets only (after grading ~25K+)**
- Pros: Recent, relevant sport mix (Basketball-heavy matches current trading)
- Cons: Shadow bets (not real money), only ~25K grade-able, all from 9-day window
- Expected: Best for current conditions but may overfit to small time window

**Option C: Combined with time decay weighting (RECOMMENDED)**
- Training data: all 4,177 real bets + all graded shadow bets + historical reconstructions
- Apply exponential time decay: half-life = 90 days
- Apply source weighting: shadow bets 1.5x (recent + relevant), historical 0.8x
- Apply sport relevance weighting: active sports (Basketball, Baseball, Football, MMA, Tennis) get 1.2x
- Add `source_is_pod` and `data_era` features to help model segment

**Option D: Separate per-era models**
- Train separate models for 2024 vs 2026
- Use 2026 model for live trading, 2024 model for validation only
- Cons: Small sample sizes per model, no transfer learning benefit

### 3.2 Recommended Configuration

```python
TRAINING_CONFIG = {
    # Data sources to include
    "include_real_bets": True,      # 4,177 graded
    "include_shadow_bets": True,    # ~25,000+ after grading
    "include_historical": True,     # From The Odds API backfill + football-data CSVs

    # Weighting
    "time_decay_halflife_days": 90,
    "source_weights": {
        "bet": 1.0,      # Real bets - baseline
        "shadow": 1.5,   # Shadow bets - recent + relevant
        "historical": 0.8,  # Reconstructed - good for volume, noisier
    },
    "sport_weights": {
        "Basketball": 1.3,  # Current primary sport
        "Baseball": 1.2,
        "Football": 1.1,
        "Soccer": 0.7,     # Historically poor performance
        "Tennis": 0.9,
        "Hockey": 0.9,
        "MMA": 1.0,
    },

    # New features to add
    "additional_features": [
        "source_is_pod",    # Binary: 1 if from POD, 0 if historical reconstruction
        "data_era",         # 0=2024, 1=gap_backfill, 2=2026
        "days_since_epoch", # Continuous time feature (scaled)
    ],

    # Model configuration
    "sport_split_threshold": 200,  # Min samples for sport-specific model
    "walk_forward_folds": 5,
    "walk_forward_min_train_frac": 0.5,
}
```

### 3.3 Feature Engineering Updates

Add these to `src/ml/v2/features.py`:

```python
# New features for multi-source training
# 24. source_is_pod -- binary flag
out["source_is_pod"] = (df["source"].isin(["bet", "shadow"])).astype(int)

# 25. data_era -- categorical encoded
era_map = {"bet": 0, "shadow": 2, "historical": 1}
out["data_era"] = df["source"].map(era_map).fillna(1).astype(int)

# 26. days_since_epoch -- continuous time feature
epoch = pd.Timestamp("2024-07-01")
game_time = pd.to_datetime(df["game_start_timestamp"], unit="s", errors="coerce")
out["days_since_epoch"] = (game_time - epoch).dt.days.fillna(0).clip(0, 1000) / 1000.0
```

Updated FEATURE_COLS would grow from 23 to 26 features.

### 3.4 Walk-Forward Validation Design

For the combined dataset:

```
Timeline with expanded data:

|------- 2024 Real Bets -------|    |--- Gap (backfilled) ---|  |-- 2026 Shadow --|
Jul 2024            Oct 2024    Nov 2024              Jan 2026  Feb 2026

Walk-forward folds:
Fold 1: Train Jul-Aug 2024      -> Test Sep 2024
Fold 2: Train Jul-Sep 2024      -> Test Oct 2024
Fold 3: Train Jul-Oct 2024 + backfill -> Test Jan 2026 (if data available)
Fold 4: Train all prior          -> Test Feb 1-4, 2026
Fold 5: Train all prior          -> Test Feb 5-9, 2026
```

This tests the most critical question: **Does 2024 data help predict 2026 outcomes?**

---

## 4. Immediate Action Plan

### Step 1: Grade Shadow Bets (Priority: CRITICAL)

Run the new grading pipeline to convert 1.2% grading rate to ~30%+:

```bash
# Grade Basketball (highest priority, most data)
poetry run python -m src.data.grade_shadow_bets --sport Basketball --days-back 10

# Grade Hockey + Football
poetry run python -m src.data.grade_shadow_bets --sport Hockey --days-back 10
poetry run python -m src.data.grade_shadow_bets --sport Football --days-back 10

# Grade major Soccer leagues
poetry run python -m src.data.grade_shadow_bets --sport Soccer --days-back 10
```

**Expected yield:** ~25,000+ newly graded shadow bets (from ~29,750 grade-able standard market bets).

### Step 2: Ingest Football-Data CSVs (Priority: HIGH)

```bash
poetry run python -m src.data.ingest_football_data --dir historical_data/
```

**Expected yield:** ~1,752 match records with multi-bookmaker odds and results from 5 top European soccer leagues (2023-24 season).

### Step 3: Ingest Scores for All Sports (Priority: HIGH)

```bash
# Ingest scores into game_result table
for sport in basketball_nba basketball_ncaab icehockey_nhl americanfootball_nfl baseball_mlb; do
    poetry run python -m src.data.ingest_odds_api --scores-only --sport $sport --days 10
done
```

### Step 4: Retrain ML Models (Priority: MEDIUM)

After Steps 1-3 provide sufficient graded data:

```python
# In src/ml/v2/pipeline.py, modify train_all() to:
# 1. Load expanded dataset (real + shadow + historical)
# 2. Apply sample weights from TRAINING_CONFIG
# 3. Add new features (source_is_pod, data_era, days_since_epoch)
# 4. Run walk-forward CV with new folds
# 5. Compare metrics to baseline
```

### Step 5: Backfill Historical Odds (Priority: LOW)

Only after validating that the model benefits from more data:

```bash
# Start with NBA (highest current value)
poetry run python -m src.data.ingest_odds_api --sport basketball_nba \
    --start 2024-11-01 --end 2026-01-31 --snapshots-per-day 2
```

---

## 5. Expected Performance Impact

### 5.1 With Graded Shadow Bets Only (~25K new samples)

| Metric | Current (1,078 shadow) | Expected (26,000+ shadow) | Change |
|--------|----------------------|--------------------------|--------|
| Training samples | ~5,255 | ~29,000+ | +450% |
| Sport coverage | Basketball only (shadow) | Basketball + Soccer + others | Broader |
| Recency | 2 days of data | 9 days of data | 4.5x |
| Walk-forward folds | 2-3 viable | 4-5 viable | More robust |

### 5.2 With Historical Backfill (additional ~5K-20K opportunities)

| Metric | Without Backfill | With NBA Backfill | Full Backfill |
|--------|-----------------|-------------------|---------------|
| Gap coverage | 0% | ~40% (NBA only) | ~80% |
| Continuity | Broken | Partial | Smooth |
| Model stability | Low | Medium | High |
| API cost | $0 | $59/mo | $119/mo |

### 5.3 Model Quality Expectations

Based on current walk-forward CV metrics from `src/ml/v2/pipeline.py`:
- Current mean_roi across folds: varies, often negative due to small data
- Expected improvement with 5x more training data: ROI should stabilize and become consistently positive for high-edge segments (10%+ edge)

**Key hypothesis to test:** If the model can learn to identify the Under Trap pattern from expanded data, it should be able to:
1. Filter out 5-10% edge Unders (currently 22% WR = massive losses)
2. Boost high-edge ML/Spread bets (currently 93% WR at 10%+)
3. Improve on the `under_trap_flag` feature already in the pipeline

---

## 6. Code Changes Required

### 6.1 `src/ml/v2/features.py`

Add `load_historical_data()` function to load from `historical_odds + game_result` tables, compute features, and merge with existing `load_all_data()`.

Add 3 new features to `FEATURE_COLS`:
- `source_is_pod` (binary)
- `data_era` (categorical: 0, 1, 2)
- `days_since_epoch` (continuous)

### 6.2 `src/ml/v2/validation.py`

Update `walk_forward_cv()` to handle multi-source data with non-contiguous time ranges. Add gap-aware fold splitting.

### 6.3 `src/ml/v2/pipeline.py`

Update `train_all()` to:
1. Call expanded data loader
2. Apply sample weights from config
3. Use updated feature columns
4. Log training metadata including data source breakdown

### 6.4 `src/ml/v2/models.py`

No changes needed -- `BetQualityModel` already supports `sample_weight` in `fit()` via XGBoost's `sample_weight` parameter.

---

## 7. Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Stale 2024 data hurts 2026 predictions | Medium | High | Time decay weighting + source features |
| Shadow bet grading errors (fuzzy matching) | Medium | Medium | Bidirectional matching + confidence scores |
| Insufficient historical data for gap | Low | Medium | Start with NBA-only backfill, cheapest approach |
| Model overfits to small 2026 window | High | Medium | Walk-forward CV catches this; expand grading ASAP |
| Under Trap pattern is specific to Feb 2026 | Medium | Low | Will be validated as more data grades |
| API quota exhaustion | Low | Low | Quota tracking in `api_quota_usage` table |

---

## 8. Summary Recommendations

1. **Grade shadow bets NOW** -- this is the single highest-impact action with zero API cost for Basketball bets. ~25,000 new training samples.

2. **Ingest football-data CSVs** -- free, immediate, adds 1,752 Soccer match records with Pinnacle + soft book odds.

3. **Add 3 new features** to handle multi-source data: `source_is_pod`, `data_era`, `days_since_epoch`.

4. **Use combined training with time decay** (Option C) -- the 2024 data provides baseline signal, 2026 shadow bets provide current market conditions.

5. **Do NOT invest in historical backfill ($59+/mo) until** the graded shadow bets + CSV data prove that more data actually improves walk-forward CV metrics.

6. **Run daily updates** via `poetry run python -m src.data.daily_update` to continuously grade new shadow bets and capture scores.
