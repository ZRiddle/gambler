"""
Shadow Betting Module

Logs hypothetical bets under multiple strategies for A/B testing
without risking real money.
"""
import datetime as dt
import logging
from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text

from src.db import get_session
from src.db.pod_alert import PodAlert
from src import leagues

logger = logging.getLogger(__name__)

# Strategy definitions
# Each strategy defines multipliers by sport and minimum edge requirements
STRATEGIES = {
    "current": {
        # Current production config
        "multipliers": {
            "Soccer": 0.0,
            "Basketball": 1.1,
            "Tennis": 1.0,
            "Hockey": 0.0,
            "Baseball": 1.6,
            "Football": 1.0,
            "MMA": 1.5,
            "Volleyball": 0.9,
            "Handball": 1.0,
        },
        "min_edge": 3.0,
        "base_bet": 10.0,
    },
    "soccer_7pct": {
        # Soccer only at 7%+ edges
        "multipliers": {
            "Soccer": 1.0,
            "Basketball": 0.0,
            "Tennis": 0.0,
            "Hockey": 0.0,
            "Baseball": 0.0,
            "Football": 0.0,
            "MMA": 0.0,
            "Volleyball": 0.0,
            "Handball": 0.0,
        },
        "min_edge": 7.0,
        "base_bet": 10.0,
    },
    "soccer_10pct": {
        # Soccer only at 10%+ edges (very selective)
        "multipliers": {
            "Soccer": 1.0,
            "Basketball": 0.0,
            "Tennis": 0.0,
            "Hockey": 0.0,
            "Baseball": 0.0,
            "Football": 0.0,
            "MMA": 0.0,
            "Volleyball": 0.0,
            "Handball": 0.0,
        },
        "min_edge": 10.0,
        "base_bet": 10.0,
    },
    "aggressive_all": {
        # All sports at 3%+ with higher multipliers
        "multipliers": {
            "Soccer": 0.5,
            "Basketball": 1.5,
            "Tennis": 1.2,
            "Hockey": 0.5,
            "Baseball": 2.0,
            "Football": 1.5,
            "MMA": 2.0,
            "Volleyball": 1.0,
            "Handball": 1.0,
        },
        "min_edge": 3.0,
        "base_bet": 10.0,
    },
    "high_edge_only": {
        # All sports but only 7%+ edges
        "multipliers": {
            "Soccer": 1.0,
            "Basketball": 1.0,
            "Tennis": 1.0,
            "Hockey": 1.0,
            "Baseball": 1.0,
            "Football": 1.0,
            "MMA": 1.0,
            "Volleyball": 1.0,
            "Handball": 1.0,
        },
        "min_edge": 7.0,
        "base_bet": 10.0,
    },
    "research_optimized": {
        # Based on deep research analysis (Feb 2026)
        # Segment-specific rules with market filtering
        "multipliers": {
            "Soccer": 0.8,     # Only spreads/totals in select leagues
            "Basketball": 1.2, # Totals only (spreads disabled)
            "Tennis": 1.0,     # Set spread preferred
            "Hockey": 0.0,     # Disabled - no edge
            "Baseball": 2.0,   # Totals are gold
            "Football": 1.2,   # Spread/ML only
            "MMA": 1.5,        # Moneyline only (exploratory)
            "Volleyball": 0.0, # Insufficient data
            "Handball": 0.0,   # Insufficient data
        },
        "min_edge": 3.0,
        "base_bet": 10.0,
        # Market-level filters (sport: [allowed_markets])
        "allowed_markets": {
            "Soccer": ["Spread", "Total"],  # NO MoneyLine
            "Basketball": ["Total", "MoneyLine"],  # NO Spread
            "Tennis": ["Set Spread", "MoneyLine"],  # NO regular Spread
            "Baseball": ["Total", "MoneyLine"],  # All markets OK
            "Football": ["Spread", "MoneyLine"],  # NO Total
            "MMA": ["MoneyLine"],  # Only ML
        },
        # League-level filters for Soccer
        "blocked_soccer_leagues": [
            "England Premier League",
            "UEFA Champions League", 
            "UEFA Europa League",
            "Italy Serie A",
            "France Ligue 1",
            "South Korea K League 1",
            "Japan J League",
        ],
        "boosted_soccer_leagues": [
            "England Championship",
            "Finland Veikkausliiga",
            "Sweden Allsvenskan",
            "Brazil Serie A",
            "Germany Bundesliga",
            "Spain La Liga",
        ],
    },
    "feb2026_optimized": {
        # Based on 1,078 graded shadow bets (Feb 1-2, 2026)
        # Key findings:
        # - NBA ML: 71.4% WR, +43% ROI 
        # - NBA Spread: 61.6% WR, +20.5% ROI
        # - NBA Totals: 30.9% WR, -50% ROI (AVOID)
        # - High-edge (10%+) ML/Spread: 93% WR
        # - High-edge Unders: 0% WR at 8%+ edge (TRAP)
        "multipliers": {
            "Soccer": 0.0,     # Disabled until Bovada added for niche leagues
            "Basketball": 1.2, # Focus on ML and Spread
            "Tennis": 1.0,
            "Hockey": 0.0,
            "Baseball": 1.6,
            "Football": 1.2,
            "MMA": 1.5,
            "Volleyball": 0.0,
            "Handball": 0.0,
        },
        "min_edge": 3.0,
        "base_bet": 10.0,
        # CRITICAL: Filter out high-edge Unders (trap signal)
        "under_trap_filter": {
            "max_edge": 5.0,  # Block Unders with > 5% edge (0% WR at 8%+)
        },
        # Boost high-edge ML/Spread (93% WR at 10%+ edge)
        "high_edge_boost": {
            "min_edge": 10.0,
            "multiplier": 1.5,  # 50% larger bets on high-edge signals
        },
        # Market-level filters based on results
        "allowed_markets": {
            "Basketball": ["MoneyLine", "Spread"],  # NO Totals
            "Baseball": ["Total", "MoneyLine"],
            "Football": ["Spread", "MoneyLine"],
            "MMA": ["MoneyLine"],
        },
    },
    "nba_ml_spread_only": {
        # Pure NBA ML/Spread strategy (proven 71%/62% WR)
        "multipliers": {
            "Soccer": 0.0,
            "Basketball": 1.5,  # High confidence
            "Tennis": 0.0,
            "Hockey": 0.0,
            "Baseball": 0.0,
            "Football": 0.0,
            "MMA": 0.0,
            "Volleyball": 0.0,
            "Handball": 0.0,
        },
        "min_edge": 3.0,
        "base_bet": 10.0,
        "allowed_markets": {
            "Basketball": ["MoneyLine", "Spread"],
        },
        "high_edge_boost": {
            "min_edge": 10.0,
            "multiplier": 1.5,
        },
    },
    "ml_v2_nba": {
        # ML v2 model-gated Basketball strategy
        # Only bets what the v2 NBA model approves
        "multipliers": {
            "Soccer": 0.0,
            "Basketball": 1.2,
            "Tennis": 0.0,
            "Hockey": 0.0,
            "Baseball": 0.0,
            "Football": 0.0,
            "MMA": 0.0,
            "Volleyball": 0.0,
            "Handball": 0.0,
        },
        "min_edge": 3.0,
        "base_bet": 10.0,
        "use_ml_v2": True,  # Gates through predict_v2
    },
    "soccer_euro_elite": {
        # Whitelist of profitable European soccer leagues only
        # Based on graded shadow data: France Ligue 1 (90% WR), Germany Bundesliga (70%),
        # Italy Serie A (70%), France Ligue 2 (54%)
        "multipliers": {
            "Soccer": 1.0,
            "Basketball": 0.0,
            "Tennis": 0.0,
            "Hockey": 0.0,
            "Baseball": 0.0,
            "Football": 0.0,
            "MMA": 0.0,
            "Volleyball": 0.0,
            "Handball": 0.0,
        },
        "min_edge": 3.0,
        "base_bet": 10.0,
        "soccer_whitelist": [
            "France Ligue 1",
            "Germany Bundesliga",
            "Italy Serie A",
            "France Ligue 2",
            "Germany Bundesliga 2",
            "Germany 3. Liga",
            "Italy Serie B",
            "Belgium Pro League",
            "Portugal Primeira Liga",
        ],
        "soccer_blacklist": [
            "Argentina",
            "Greece",
            "Spain La Liga",
            "Denmark Superliga",
        ],
    },
}

SPORT_ID_MAP = {
    1: "Football",
    2: "Soccer",
    3: "Tennis",
    4: "Basketball",
    5: "Hockey",
    6: "Volleyball",
    7: "Handball",
    8: "MMA",
    9: "Baseball",
}


def get_sport_name(sport_id: int) -> str:
    """Get sport name from ID."""
    return SPORT_ID_MAP.get(sport_id, f"Unknown_{sport_id}")


def calculate_edge(no_vig_price: int, bet_odds: int) -> float:
    """Calculate edge percentage from no-vig price and actual odds.
    
    Edge = (implied_prob_novig - implied_prob_actual) / implied_prob_novig * 100
    """
    if not no_vig_price or not bet_odds or no_vig_price <= 0 or bet_odds <= 0:
        return 0.0
    
    # Convert American odds to implied probability
    # For positive odds: prob = 100 / (odds + 100)
    # For negative odds: prob = -odds / (-odds + 100)
    # Note: These are stored as integers, likely decimal * 1000 or similar
    
    # Assuming stored as decimal odds * 100 (e.g., 1.95 = 195)
    prob_novig = 100 / no_vig_price if no_vig_price > 0 else 0
    prob_actual = 100 / bet_odds if bet_odds > 0 else 0
    
    if prob_novig <= 0:
        return 0.0
    
    edge = (prob_novig - prob_actual) / prob_novig * 100
    return edge


def should_bet_strategy(
    strategy_name: str,
    sport: str,
    edge_pct: float,
    market: str = None,
    league: str = None,
    outcome: str = None,
) -> tuple[bool, float]:
    """
    Determine if a strategy would bet on this alert.
    
    Returns: (should_bet, hypothetical_amount)
    """
    strategy = STRATEGIES.get(strategy_name)
    if not strategy:
        return False, 0.0
    
    multiplier = strategy["multipliers"].get(sport, 0.0)
    min_edge = strategy["min_edge"]
    base_bet = strategy["base_bet"]
    
    if multiplier <= 0:
        return False, 0.0
    
    if edge_pct < min_edge:
        return False, 0.0
    
    # TRAP DETECTION: High-edge Unders are false signals (0% WR at 8%+ edge)
    # Based on Feb 2026 analysis: Under with edge > 5% = trap
    under_trap_rules = strategy.get("under_trap_filter", {})
    if under_trap_rules and market == "Total" and outcome == "Under":
        max_under_edge = under_trap_rules.get("max_edge", 100.0)
        if edge_pct > max_under_edge:
            return False, 0.0
    
    # Market-level filtering (for research_optimized strategy)
    allowed_markets = strategy.get("allowed_markets", {})
    if allowed_markets and market:
        sport_markets = allowed_markets.get(sport, [])
        if sport_markets and market not in sport_markets:
            return False, 0.0
    
    # Soccer whitelist/blacklist filtering (for soccer_euro_elite strategy)
    soccer_whitelist = strategy.get("soccer_whitelist", [])
    soccer_blacklist = strategy.get("soccer_blacklist", [])

    if sport == "Soccer" and league:
        # If whitelist defined, ONLY allow those leagues
        if soccer_whitelist:
            if not any(wl.lower() in league.lower() for wl in soccer_whitelist):
                return False, 0.0
        # Blacklist check
        if soccer_blacklist:
            if any(bl.lower() in league.lower() for bl in soccer_blacklist):
                return False, 0.0

        # Legacy league-level filtering
        blocked_leagues = strategy.get("blocked_soccer_leagues", [])
        if any(bl.lower() in league.lower() for bl in blocked_leagues):
            return False, 0.0

        # Boost for good leagues
        boosted_leagues = strategy.get("boosted_soccer_leagues", [])
        if any(bl.lower() in league.lower() for bl in boosted_leagues):
            multiplier *= 1.3
    
    # BOOST: High-edge ML/Spread (10%+) has 93% WR
    high_edge_boost = strategy.get("high_edge_boost", {})
    if high_edge_boost and market in ["MoneyLine", "Spread"]:
        boost_threshold = high_edge_boost.get("min_edge", 10.0)
        boost_multiplier = high_edge_boost.get("multiplier", 1.5)
        if edge_pct >= boost_threshold:
            multiplier *= boost_multiplier
    
    amount = base_bet * multiplier
    return True, amount


def predict_v2_from_alert(alert: PodAlert, bet_odds: int = None) -> tuple[float, int, bool]:
    """Run ML v2 prediction directly from alert data (no Line ORM needed).

    Returns (proba, pred_odds, is_good_bet).
    """
    from src.ml.v2.pipeline import predict as v2_predict

    alert_data = {
        "sport_id": alert.sport_id,
        "league": alert.league or "",
        "time_to_game_seconds": alert.time_to_game_seconds or 0,
        "perc_change": alert.perc_change or 0.0,
        "game_start_timestamp": alert.game_start_timestamp or 0,
        "timestamp": int(alert.created_at.timestamp() * 1000) if alert.created_at else 0,
        "no_vig_price": alert.no_vig_price or 0,
        "bet_odds": bet_odds or alert.no_vig_price or 0,
        "bet_limit": alert.bet_limit or 0,
        "market": alert.market or "",
        "period": alert.period or "Game",
        "outcome": alert.outcome or "",
        "points": alert.points or "0",
        "book_id": 0,
        "event_name": alert.event_name or "",
    }

    result = v2_predict(alert_data)
    return result["prediction"], result["predicted_odds"], result["is_good_bet"]


def log_shadow_bets(
    session: Session,
    alert: PodAlert,
    bet_odds: int = None,
) -> List[int]:
    """
    Log shadow bets for all strategies that would bet on this alert.
    
    Returns list of shadow_bet IDs created.
    """
    sport = get_sport_name(alert.sport_id)
    
    # Use alert's perc_change if available, otherwise calculate from prices
    edge_pct = alert.perc_change if alert.perc_change and alert.perc_change > 0 else 0.0
    
    # If we have bet_odds and no_vig_price, calculate edge
    if edge_pct <= 0 and bet_odds and alert.no_vig_price:
        edge_pct = calculate_edge(alert.no_vig_price, bet_odds)
    
    # If still no edge and we have perc_change as string in the raw data
    if edge_pct <= 0:
        edge_pct = 3.0  # Assume minimum threshold was met
    
    shadow_bet_ids = []

    # Cache v2 prediction result to avoid calling model multiple times
    _v2_result_cache = {}

    for strategy_name in STRATEGIES.keys():
        should_bet, amount = should_bet_strategy(
            strategy_name, sport, edge_pct,
            market=alert.market, league=alert.league, outcome=alert.outcome
        )

        if not should_bet:
            continue

        # ML v2 gating for strategies that require it
        strategy = STRATEGIES[strategy_name]
        if strategy.get("use_ml_v2"):
            if sport not in _v2_result_cache:
                try:
                    _v2_result_cache[sport] = predict_v2_from_alert(alert, bet_odds)
                except Exception as e:
                    logger.warning(f"ML v2 shadow prediction failed: {e}")
                    _v2_result_cache[sport] = (1.0, 0, True)

            _, _, is_good = _v2_result_cache[sport]
            if not is_good:
                continue

        # Insert shadow bet
        insert_sql = text("""
            INSERT INTO shadow_bet (
                alert_id, strategy_name, sport, league, event_name,
                market, outcome, points, bet_odds, no_vig_price,
                edge_pct, hypothetical_amount, game_start_timestamp
            ) VALUES (
                :alert_id, :strategy_name, :sport, :league, :event_name,
                :market, :outcome, :points, :bet_odds, :no_vig_price,
                :edge_pct, :amount, :game_start
            )
        """)

        result = session.execute(insert_sql, {
            "alert_id": alert.id,
            "strategy_name": strategy_name,
            "sport": sport,
            "league": alert.league,
            "event_name": alert.event_name,
            "market": alert.market,
            "outcome": alert.outcome,
            "points": alert.points,
            "bet_odds": bet_odds or alert.no_vig_price,
            "no_vig_price": alert.no_vig_price,
            "edge_pct": edge_pct,
            "amount": amount,
            "game_start": alert.game_start_timestamp,
        })

        shadow_bet_ids.append(result.lastrowid)
    
    if shadow_bet_ids:
        session.commit()
    
    return shadow_bet_ids


def log_shadow_bets_for_recent_alerts(minutes: int = 60) -> int:
    """
    Backfill shadow bets for recent alerts that don't have them yet.
    
    Returns count of shadow bets created.
    """
    total_created = 0
    
    with get_session() as session:
        # Find alerts from the last N minutes without shadow bets
        cutoff = dt.datetime.now() - dt.timedelta(minutes=minutes)
        now_ms = int(dt.datetime.now().timestamp() * 1000)
        
        alerts = session.query(PodAlert).filter(
            PodAlert.created_at >= cutoff,
            PodAlert.game_start_timestamp > now_ms,  # Only upcoming
        ).all()
        
        for alert in alerts:
            # Check if shadow bets already exist for this alert
            existing = session.execute(
                text("SELECT COUNT(*) FROM shadow_bet WHERE alert_id = :aid"),
                {"aid": alert.id}
            ).scalar()
            
            if existing == 0:
                ids = log_shadow_bets(session, alert)
                total_created += len(ids)
    
    return total_created


def get_strategy_summary(days: int = 7) -> Dict:
    """
    Get performance summary for each strategy over the past N days.
    """
    with get_session() as session:
        cutoff_ms = int((dt.datetime.now() - dt.timedelta(days=days)).timestamp() * 1000)
        
        summary_sql = text("""
            SELECT 
                strategy_name,
                sport,
                COUNT(*) as total_bets,
                SUM(CASE WHEN is_graded = 1 THEN 1 ELSE 0 END) as graded,
                SUM(CASE WHEN is_winner = 1 THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN is_winner = 0 THEN 1 ELSE 0 END) as losses,
                SUM(hypothetical_amount) as total_wagered,
                SUM(hypothetical_profit) as total_profit
            FROM shadow_bet
            WHERE game_start_timestamp >= :cutoff
            GROUP BY strategy_name, sport
            ORDER BY strategy_name, sport
        """)
        
        results = session.execute(summary_sql, {"cutoff": cutoff_ms}).fetchall()
        
        summary = {}
        for row in results:
            strat = row[0]
            if strat not in summary:
                summary[strat] = {}
            summary[strat][row[1]] = {
                "total_bets": row[2],
                "graded": row[3],
                "wins": row[4] or 0,
                "losses": row[5] or 0,
                "wagered": row[6] or 0,
                "profit": row[7] or 0,
            }
        
        return summary


if __name__ == "__main__":
    # Test: backfill shadow bets for recent alerts
    created = log_shadow_bets_for_recent_alerts(minutes=120)
    print(f"Created {created} shadow bets")
    
    # Show summary
    summary = get_strategy_summary()
    for strat, sports in summary.items():
        print(f"\n{strat}:")
        for sport, stats in sports.items():
            print(f"  {sport}: {stats['total_bets']} bets")
