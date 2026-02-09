# Gambler System Optimization Plan

*Last Updated: January 28, 2025*

## Executive Summary

This document outlines a comprehensive plan to transform the Gambler betting system from its current state (-$15k loss) into a profitable operation. The plan is prioritized by impact and feasibility, with immediate actions to stop losses and systematic improvements to build sustainable profits.

## Current State Analysis

### System Status
- **Active Books**: 1 (BetOnline only)
- **Total P&L**: -$14,989 (6,099 bets)
- **Recent Performance**: Declining (profitable through Aug 2024, losses since)
- **Main Issues**: 
  - Soccer betting causing major losses (-$1,365)
  - ML model not enabled despite being available
  - Only using 1 of 8 integrated sportsbooks
  - No automated bet sizing or line shopping

### What's Working
- Baseball: +$403 (58.2% win rate)
- MMA: +$145 (71.4% win rate)
- Core infrastructure solid
- ML models show 10-25% ROI in testing

---

## 🚨 IMMEDIATE ACTIONS (This Week)

### 1. Stop the Bleeding
**Priority: CRITICAL**

- [ ] **Disable soccer betting immediately**
  ```toml
  # In config.toml under [sports.soccer]
  multiplier = 0.0  # Effectively disables soccer betting
  ```
  - Current losses: -$1,365 on 2,294 bets
  - Win rate: 47.9% (below breakeven)

- [ ] **Enable ML model for BetOnline**
  ```toml
  # In config.toml under [bet_config]
  use_ml_model = true
  ```
  - Model already exists for book 3 (BetOnline)
  - Expected savings: $38k/year based on backtesting

### 2. Activate Additional Sportsbooks
**Priority: HIGH**

- [ ] **Primary: Bovada (Book 1)**
  ```toml
  [books.bovada]
  is_active = true
  is_betting_active = true
  max_bet = 100  # Start conservative
  ```
  - Largest US book with best liquidity
  - Most betting opportunities

- [ ] **Secondary: BetWhale (Book 6)**
  ```toml
  [books.betwhale]
  is_active = true
  is_betting_active = true
  ```
  - We already have ML model trained
  - Good for line shopping

**Benefits of multiple books:**
- 5-10% better odds through line shopping
- Avoid account limits
- More betting opportunities

---

## 📈 HIGH-IMPACT FEATURES (Next 2-4 Weeks)

### 3. Implement Automated Bet Sizing
**Priority: HIGH**
**Expected Impact: +15-30% bankroll growth**

Create `src/bet_amount_optimizer.py`:
```python
def calculate_kelly_bet(win_prob, odds, bankroll, fraction=0.25):
    """
    Calculate optimal bet size using fractional Kelly Criterion
    
    Args:
        win_prob: Model's win probability
        odds: American odds offered
        bankroll: Current bankroll
        fraction: Kelly fraction (0.25 = quarter Kelly for safety)
    """
    # Convert American odds to decimal
    if odds > 0:
        decimal_odds = (odds / 100) + 1
    else:
        decimal_odds = (100 / abs(odds)) + 1
    
    # Kelly formula: f = (p * b - q) / b
    # where p = win_prob, q = 1-p, b = decimal_odds - 1
    b = decimal_odds - 1
    q = 1 - win_prob
    
    kelly_fraction = (win_prob * b - q) / b
    
    # Apply fractional Kelly and constraints
    bet_fraction = kelly_fraction * fraction
    bet_fraction = max(0, min(bet_fraction, 0.05))  # Max 5% of bankroll
    
    return bankroll * bet_fraction
```

### 4. Complete Line Shopping Integration
**Priority: HIGH**
**Expected Impact: +5-10% ROI**

Integrate existing `src/db/best_line.py`:
- [ ] Wire up to main betting loop
- [ ] Auto-select best line across all active books
- [ ] Log line shopping savings for tracking

### 5. Train ML Models for Remaining Books
**Priority: MEDIUM**
**Expected Impact: +10-25% ROI per book**

Training priority:
1. **Bovada** - Highest volume potential
2. **SportsBetting** - Similar to BetOnline
3. **EveryGame** - Good for specific leagues

Use existing pipeline:
```bash
# From src/ml/train.py
python src/ml/train.py 1  # Train for Bovada
python src/ml/train.py 7  # Train for SportsBetting
```

---

## 🚀 GROWTH FEATURES (1-2 Months)

### 6. Implement Live Betting
**Priority: MEDIUM**
**Expected Impact: 2-3x betting volume**

- [ ] Add WebSocket connections for real-time odds
- [ ] Focus on liquid markets: NBA, Tennis
- [ ] Implement in `src/book/live/`:
  - Real-time line updates
  - Fast bet placement
  - Live arbitrage detection

### 7. Activate Steam Following
**Priority: MEDIUM**
**Expected Impact: +5-10% ROI**

Connect `LineMonitor` to betting:
```python
# In main betting loop
steam_moves = line_monitor.get_recent_steam(minutes=5)
for steam in steam_moves:
    if line_monitor.should_follow_steam(steam):
        # Place bet following steam direction
        place_steam_bet(steam)
```

Initial thresholds:
- Minimum 3 books moving
- Steam confidence > 0.7
- Max 10% of bankroll per steam play

### 8. Build Historical Simulator
**Priority: HIGH**
**Purpose: Test strategies before risking money**

Create `src/simulator/backtest.py`:
- [ ] Load historical bets and lines
- [ ] Test different strategies:
  - Kelly sizing parameters
  - Sport/league filters
  - Steam following thresholds
- [ ] Generate performance reports

---

## 🛡️ RISK MANAGEMENT (Ongoing)

### 9. Multi-Account Management
**Priority: MEDIUM**

- [ ] Implement account rotation
- [ ] Set up 2-3 accounts per book
- [ ] Rotation rules:
  - Switch when heat_level > 0.7
  - Distribute volume evenly
  - Track limits per account

### 10. Complete Service Monitoring
**Priority: LOW**

- [ ] Implement health checks:
  ```python
  # In gm/main.py
  async def OddsService.is_alive():
      # Check POD connection
      # Check scraping status
      return True/False
  ```
- [ ] Add auto-restart on failures
- [ ] Email/SMS alerts for issues

---

## 📊 OPTIMIZATION PARAMETERS

### Sport/League Focus

**INCREASE** (Positive ROI):
- Baseball: 6.36% ROI - Bet more
- MMA: 34.61% ROI - Max bet when available
- Handball: 18.89% ROI - Keep betting

**MAINTAIN** (Small positive ROI):
- Basketball: 0.8% ROI - Only with ML model
- Tennis: 1.34% ROI - Selective betting
- Football: 1.25% ROI - Major games only

**ELIMINATE** (Negative ROI):
- Soccer: -7.7% ROI - STOP IMMEDIATELY
- Hockey: -5.36% ROI - Avoid

### Betting Rules

```python
# Minimum thresholds
MIN_EDGE = 0.02  # 2% minimum edge from ML model
MIN_BOOKS = 3     # Require 3+ books for line shopping
MAX_BET_PCT = 0.05  # Max 5% of bankroll per bet

# Bet sizing
MIN_BET = 20      # Per current config
MAX_BET = 500     # Scale with bankroll
KELLY_FRACTION = 0.25  # Conservative Kelly
```

---

## 💰 EXPECTED OUTCOMES

### Financial Projections

**Month 1** (Immediate actions):
- Stop losses: +$500/month saved
- ML model enabled: +$300/month
- **Total: Turn -$500/month to +$300/month**

**Month 2-3** (High-impact features):
- Line shopping: +$200/month
- Kelly sizing: +$500/month
- New ML models: +$800/month
- **Total: +$1,800/month**

**Month 4-6** (Growth features):
- Live betting: +$1,500/month
- Steam following: +$700/month
- Multi-accounts: +$1,000/month
- **Total: +$5,000/month**

### Key Metrics to Track

- Win rate by sport/model
- ROI by book
- Account heat levels
- Line shopping savings
- Model accuracy drift

---

## 📋 IMPLEMENTATION TIMELINE

### Week 1: Emergency Fixes
- [x] Create this plan
- [ ] Disable soccer betting
- [ ] Enable ML model
- [ ] Activate Bovada

### Week 2-3: Core Features
- [ ] Implement Kelly sizing
- [ ] Complete line shopping
- [ ] Add monitoring dashboards

### Week 4-5: ML Expansion
- [ ] Train Bovada model
- [ ] Train SportsBetting model
- [ ] Validate model performance

### Week 6-8: Advanced Features
- [ ] Implement live betting
- [ ] Activate steam following
- [ ] Build simulator

### Ongoing: Optimization
- [ ] Monitor performance daily
- [ ] Adjust parameters weekly
- [ ] Scale successful strategies

---

## 🎯 Success Criteria

**Month 1**: Achieve profitability (any positive ROI)
**Month 3**: Consistent $2,000+/month profit
**Month 6**: Scale to $5,000+/month with <10% drawdown

---

## 📝 Notes

- All changes should be tested in simulator first
- Keep detailed logs for tax/analysis purposes
- Monitor account heat levels daily
- Be prepared to pause if losing streak hits
- This is a marathon, not a sprint

---

*This plan is a living document. Update weekly with progress and learnings.*