#!/usr/bin/env python3
"""
Recommended Betting Filters Based on Historical Analysis

Based on 1,078 graded shadow bets (Feb 1-2, 2026):

PROFITABLE:
- NBA MoneyLine: 71.4% WR, +43.3% ROI, +$1,286 profit
- NBA Spread: 61.6% WR, +20.5% ROI, +$680 profit

UNPROFITABLE:
- NBA Total (esp. Unders): 30.9% WR, -50.2% ROI, -$2,239 loss

KEY INSIGHT: High edge on Unders = TRAP
- Under with 3-4% edge: 42% WR (acceptable)
- Under with 4-6% edge: 50% WR (expected)
- Under with 6-8% edge: 3.7% WR (DISASTER)
- Under with 8%+ edge: 0% WR (COMPLETE TRAP)

RECOMMENDED FILTERS:
1. DISABLE all NBA Totals (or at minimum, all Unders with edge > 5%)
2. INCREASE bet size on high-edge (10%+) ML and Spread
3. ADD niche soccer leagues (Bovada) - seeing 15%+ avg edge untapped
"""

# Filters to add to config.toml or bot logic
FILTERS = {
    # Disable these completely
    "disable_markets": [
        # ("Basketball", "NBA", "Total"),  # All NBA totals
    ],
    
    # Disable based on conditions
    "conditional_disable": [
        {
            "sport": "Basketball",
            "market": "Total",
            "outcome": "Under",
            "max_edge": 5.0,  # Disable Unders with edge > 5%
            "reason": "High edge Unders are traps (0% WR at 8%+ edge)"
        }
    ],
    
    # Increase confidence/bet size
    "boost_confidence": [
        {
            "sport": "Basketball",
            "markets": ["MoneyLine", "Spread"],
            "min_edge": 10.0,
            "multiplier": 1.5,  # 50% larger bets
            "reason": "93% WR on high-edge ML/Spread"
        }
    ],
    
    # Priority leagues (high edge, currently untapped)
    "priority_leagues": [
        {"league": "England Premier League Cup U21", "avg_edge": 16.5},
        {"league": "Germany Oberliga", "avg_edge": 14.9},
        {"league": "Italy Primavera 2", "avg_edge": 15.8},
        {"league": "England Pro Development League U21", "avg_edge": 14.2},
        {"league": "Belgium Nationale 1", "avg_edge": 13.3},
        {"league": "Argentina Primera B", "avg_edge": 14.2},
    ]
}

# SQL query to identify trap bets before placement
TRAP_DETECTION_QUERY = """
-- Detect likely trap bets (high-edge Unders)
SELECT *
FROM pending_bets
WHERE market = 'Total'
  AND outcome = 'Under'
  AND edge_pct > 5.0
"""

if __name__ == '__main__':
    import json
    print("=== RECOMMENDED FILTERS ===")
    print(json.dumps(FILTERS, indent=2))
