# EVFrontRunner Edge Analysis - February 2026

## Executive Summary

Based on 398K+ historical POD alerts and 1,078 graded shadow bets, we've identified clear patterns of where edge exists and where it doesn't.

**Bottom line:** NBA ML/Spread are crushing it (+$1,966 combined). NBA Totals are destroying returns (-$2,239). Niche soccer leagues show 15-24% average edge but we're not betting them.

---

## Current Performance (Shadow Bets, Feb 1-2, 2026)

| Segment | Bets | Win Rate | P/L | ROI |
|---------|------|----------|-----|-----|
| NBA MoneyLine | 297 | 71.4% | +$1,286 | +43.3% |
| NBA Spread | 331 | 61.6% | +$680 | +20.5% |
| **NBA Total** | **446** | **30.9%** | **-$2,239** | **-50.2%** |

### The Under Trap Pattern
High edge on Unders = **FALSE SIGNAL**

| Edge Bucket | Under Win Rate | P/L |
|-------------|---------------|-----|
| 3-4% | 42.1% | -$193 |
| 4-6% | 50.0% | -$37 |
| 6-8% | **3.7%** | -$1,223 |
| 8-10% | **0.0%** | -$504 |
| 10%+ | **0.0%** | -$144 |

**Interpretation:** When you see a high-edge Under, the market has already moved against it. Sharp books (Pinnacle) show Overs are the play, and soft books haven't caught up. By the time our alert fires, the edge is a mirage.

---

## Niche League Opportunities (Untapped)

These leagues show massive pricing inefficiency but we're not betting them because they're not on BetOnline:

| League | Alerts | Avg Edge | Book |
|--------|--------|----------|------|
| England Central League Reserves | 215 | **24.4%** | Bovada |
| England Premier League Cup U21 | 464 | **20.7%** | Bovada |
| Uruguay Cup | 242 | **19.8%** | Bovada |
| Romania Cup | 184 | **19.4%** | Bovada |
| England Pro Dev League U21 | 3,108 | **18.3%** | Bovada |
| Italy Primavera 2 | 213 | **18.2%** | Bovada |
| Argentina Primera B | 272 | **14.2%** | Bovada |
| Germany Oberliga | 1,687 | **14.9%** | Bovada |

**Why niche leagues have edge:**
1. Less liquidity = wider spreads
2. Fewer sharp bettors = slower line movement
3. Books use proxy models, not real pricing
4. Youth/reserve leagues have more variance = harder to model

---

## Immediate Actions

### 1. Filter Out High-Edge Unders ✅ DONE
Added `under_trap_filter` to shadow betting strategies:
```python
"under_trap_filter": {
    "max_edge": 5.0,  # Block Unders with > 5% edge
}
```

### 2. Boost High-Edge ML/Spread ✅ DONE
High-edge (10%+) ML/Spread has 93% WR. Now boosting bet size:
```python
"high_edge_boost": {
    "min_edge": 10.0,
    "multiplier": 1.5,  # 50% larger bets
}
```

### 3. Consider Disabling NBA Totals Entirely
Current config still allows NBA Totals. Recommend setting:
```toml
# In config.toml, under [books.betonline]
bad_market_matches = ["Total"]  # For Basketball
```

### 4. Fund Bovada ($100-200 seed)
Access to niche soccer leagues with 15-24% avg edge. Requires:
- Create/reactivate Bovada account
- Update `config.toml`: `[books.bovada] is_active = true`
- Refresh auth token: `poetry run gm auth -s bovada`

### 5. Focus on Alert-to-Bet Speed
For Totals that remain, line staleness is killing returns. Consider:
- Reduce `time_to_game_seconds` threshold
- Add CLV capture for real-time validation
- Filter out alerts where line has moved against us

---

## Growth Strategies

### Tier 1: Low Effort, High Impact
1. **Disable NBA Totals** → Stops -50% ROI bleed immediately
2. **Add Under filter** → Done, prevents trap bets
3. **Fund Bovada** → Access 15%+ edge niche soccer

### Tier 2: Medium Effort
1. **CLV Capture Automation** → Validate edge is real before betting
2. **Bovada niche soccer strategy** → Build specific good_leagues list
3. **Live odds streaming** → Catch line movements faster

### Tier 3: Exploration
1. **Legal US books** (DK, FanDuel) as alert-only scanner
2. **Browser automation for manual betting** on legal books
3. **Expand to more niche markets** (esports, international basketball)

---

## Technical Implementation

### New Shadow Strategies Added

**`feb2026_optimized`**: Implements all findings
- No NBA Totals
- Under trap filter (max 5% edge)
- High-edge boost (1.5x at 10%+)

**`nba_ml_spread_only`**: Pure NBA play
- Only ML and Spread
- High confidence (1.5x multiplier)
- High-edge boost

### Files Modified
- `src/shadow_betting.py` - Added new strategies and filters
- `scripts/niche_league_analysis.py` - Analysis script
- `scripts/recommended_filters.py` - Filter documentation

---

## Next Steps

1. **Verify bot running with new filters** (restart required for code changes)
2. **Decision on Bovada funding** - $100-200 seed recommended
3. **Monitor shadow bet P/L** with new strategies over next week
4. **Build niche soccer good_leagues list** for Bovada

---

*Analysis generated: February 3, 2026*
*Data source: 398,841 POD alerts, 1,078 graded shadow bets*
