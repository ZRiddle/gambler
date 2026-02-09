"""
Shadow Bet Grading Module

Fetches game scores and grades shadow bets using the universal grade_bet() function.
"""
import datetime as dt
import os
from typing import Dict, List, Optional
import requests
from sqlalchemy import text

from src.db import get_session
from src.data.grader import grade_bet, GradeResult, calculate_profit as calc_profit

# The-Odds-API config (free tier: 500 requests/month)
ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")
ODDS_API_BASE = "https://api.the-odds-api.com/v4"

# Sport key mapping (POD sport names to The-Odds-API keys)
SPORT_KEY_MAP = {
    "Basketball": ["basketball_nba", "basketball_ncaab"],
    "Baseball": ["baseball_mlb"],
    "Football": ["americanfootball_nfl", "americanfootball_ncaaf"],
    "Hockey": ["icehockey_nhl"],
    "MMA": ["mma_mixed_martial_arts"],
    "Tennis": [
        "tennis_atp_aus_open", "tennis_wta_aus_open",
        "tennis_atp_french_open", "tennis_wta_french_open",
    ],
    "Volleyball": [],  # Not well covered by The-Odds-API
}

# Soccer league mapping (POD league names to Odds API keys)
SOCCER_LEAGUE_MAP = {
    "Italy Serie A": "soccer_italy_serie_a",
    "Italy Serie B": "soccer_italy_serie_b",
    "Italy Serie C": "soccer_italy_serie_b",  # Closest match
    "Germany Bundesliga": "soccer_germany_bundesliga",
    "Germany 2. Bundesliga": "soccer_germany_bundesliga2",
    "France Ligue 1": "soccer_france_ligue_one",
    "France Ligue 2": "soccer_france_ligue_two",
    "Spain La Liga": "soccer_spain_la_liga",
    "Spain Segunda Division": "soccer_spain_segunda_division",
    "England Premier League": "soccer_epl",
    "England Championship": "soccer_efl_champ",
    "England League 1": "soccer_england_league1",
    "Colombia Primera A": "soccer_colombia_primera_a",
    "Brazil Serie A": "soccer_brazil_campeonato",
    "Brazil Serie B": "soccer_brazil_serie_b",
    "Argentina Primera Division": "soccer_argentina_primera_division",
    "Netherlands Eredivisie": "soccer_netherlands_eredivisie",
    "Belgium Pro League": "soccer_belgium_first_div",
    "Portugal Primeira Liga": "soccer_portugal_primeira_liga",
    "Turkey Super Lig": "soccer_turkey_super_league",
    "Scotland Premiership": "soccer_spl",
    "Mexico Liga MX": "soccer_mexico_ligamx",
    "USA MLS": "soccer_usa_mls",
    "UEFA Champions League": "soccer_uefa_champs_league",
    "UEFA Europa League": "soccer_uefa_europa_league",
    "UEFA Europa Conference League": "soccer_uefa_europa_conference_league",
}


def normalize_team_name(name: str) -> str:
    """Normalize team name for matching."""
    name = name.lower().strip()
    for suffix in [" fc", " sc", " cf", " afc", " united", " city"]:
        name = name.replace(suffix, "")
    return name.strip()


def get_scores(sport_key: str, days_from: int = 3) -> List[Dict]:
    """
    Fetch completed game scores from The-Odds-API.

    Args:
        sport_key: The-Odds-API sport key
        days_from: Number of days back to fetch scores

    Returns:
        List of score objects
    """
    if not ODDS_API_KEY:
        print("Warning: ODDS_API_KEY not set. Cannot fetch scores.")
        return []

    url = f"{ODDS_API_BASE}/sports/{sport_key}/scores"
    params = {
        "apiKey": ODDS_API_KEY,
        "daysFrom": days_from,
    }

    try:
        resp = requests.get(url, params=params, timeout=15)
        if resp.status_code == 200:
            remaining = resp.headers.get('x-requests-remaining', '?')
            print(f"  Fetched {sport_key} scores (quota remaining: {remaining})")
            return resp.json()
        else:
            print(f"Score API error for {sport_key}: {resp.status_code} - {resp.text[:200]}")
            return []
    except Exception as e:
        print(f"Score API exception for {sport_key}: {e}")
        return []


def match_score_to_shadow_bet(shadow_bet: Dict, scores: List[Dict]) -> Optional[Dict]:
    """
    Match a shadow bet to a score result using bidirectional team name matching
    and time proximity.

    Requires BOTH teams to match (not just one) to avoid false positives.
    """
    event_name = shadow_bet["event_name"].lower()
    game_start = shadow_bet["game_start_timestamp"]

    best_match = None
    best_time_diff = float("inf")

    for score in scores:
        if not score.get("completed"):
            continue

        home = normalize_team_name(score.get("home_team", ""))
        away = normalize_team_name(score.get("away_team", ""))

        if not home or not away:
            continue

        # Require BOTH teams to appear in the event name (bidirectional check)
        event_norm = normalize_team_name(event_name)
        home_match = home in event_norm or any(
            w in event_norm for w in home.split() if len(w) > 3
        )
        away_match = away in event_norm or any(
            w in event_norm for w in away.split() if len(w) > 3
        )

        if not (home_match and away_match):
            continue

        # Check if time is close (within 3 hours)
        score_time = score.get("commence_time")
        if score_time:
            try:
                score_dt = dt.datetime.fromisoformat(score_time.replace("Z", "+00:00"))
                score_ts = int(score_dt.timestamp() * 1000)
                time_diff = abs(score_ts - game_start)
                if time_diff < 3 * 60 * 60 * 1000:  # 3 hours
                    if time_diff < best_time_diff:
                        best_time_diff = time_diff
                        best_match = score
            except (ValueError, TypeError):
                pass

    return best_match


def _extract_scores(score: Dict):
    """Extract home and away scores from API score object."""
    score_list = score.get("scores", [])
    if not score_list or len(score_list) < 2:
        return None, None

    home_team = score.get("home_team", "")
    away_team = score.get("away_team", "")

    home_score_val = None
    away_score_val = None
    for s in score_list:
        if s.get("name") == home_team:
            home_score_val = s.get("score")
        elif s.get("name") == away_team:
            away_score_val = s.get("score")

    # Fallback: positional (first=home, second=away)
    if home_score_val is None and len(score_list) >= 1:
        home_score_val = score_list[0].get("score")
    if away_score_val is None and len(score_list) >= 2:
        away_score_val = score_list[1].get("score")

    if home_score_val is not None and away_score_val is not None:
        try:
            return float(home_score_val), float(away_score_val)
        except (ValueError, TypeError):
            pass

    return None, None


def _get_soccer_sport_keys(bets: List[Dict]) -> List[str]:
    """Get unique Odds API sport keys for a list of soccer shadow bets."""
    keys = set()
    for bet in bets:
        league = bet.get("league", "")
        api_key = SOCCER_LEAGUE_MAP.get(league)
        if api_key:
            keys.add(api_key)
    return list(keys)


def run_grading_job(sport: str = None, days_back: int = 10) -> Dict:
    """
    Run grading job for ungraded shadow bets.

    Uses the universal grade_bet() function for correct push detection,
    actual odds-based profit calculation, and sport-specific rules.

    Args:
        sport: Optional sport filter (e.g., "Basketball")
        days_back: Number of days back to look for scores (default 10 to cover all Feb 1-9 bets)

    Returns summary of grading results.
    """
    results = {
        "checked": 0,
        "graded": 0,
        "wins": 0,
        "losses": 0,
        "pushes": 0,
        "no_match": 0,
        "ungraded_market": 0,
        "errors": 0,
    }

    with get_session() as session:
        # Get ungraded shadow bets from completed games
        cutoff_ms = int((dt.datetime.now() - dt.timedelta(days=days_back)).timestamp() * 1000)
        now_ms = int(dt.datetime.now().timestamp() * 1000)

        where_clause = """
            WHERE is_graded = 0
            AND game_start_timestamp >= :cutoff
            AND game_start_timestamp < :now
        """
        if sport:
            where_clause += " AND sport = :sport"

        query = text(f"SELECT * FROM shadow_bet {where_clause}")
        params = {"cutoff": cutoff_ms, "now": now_ms}
        if sport:
            params["sport"] = sport

        shadow_bets = session.execute(query, params).mappings().all()
        results["checked"] = len(shadow_bets)

        # Group by sport to minimize API calls
        by_sport = {}
        for sb in shadow_bets:
            s = sb["sport"]
            if s not in by_sport:
                by_sport[s] = []
            by_sport[s].append(dict(sb))

        # Fetch scores and grade
        for sport_name, bets in by_sport.items():
            # Determine which API sport keys to fetch
            if sport_name == "Soccer":
                # Use league-level mapping for soccer
                sport_keys = _get_soccer_sport_keys(bets)
                if not sport_keys:
                    print(f"  No soccer league mapping for leagues in {len(bets)} bets")
                    results["no_match"] += len(bets)
                    continue
            else:
                sport_keys = SPORT_KEY_MAP.get(sport_name, [])
                if not sport_keys:
                    results["no_match"] += len(bets)
                    continue

            # Fetch scores from all relevant leagues for this sport
            scores = []
            for sport_key in sport_keys:
                scores.extend(get_scores(sport_key, days_from=days_back))

            for bet in bets:
                try:
                    matched_score = match_score_to_shadow_bet(bet, scores)
                    if not matched_score:
                        results["no_match"] += 1
                        continue

                    home_score, away_score = _extract_scores(matched_score)
                    if home_score is None or away_score is None:
                        results["no_match"] += 1
                        continue

                    # Get bet parameters
                    bet_odds = int(bet.get("bet_odds") or -110)
                    bet_amount = float(bet.get("hypothetical_amount") or 10.0)
                    points = float(bet["points"]) if bet.get("points") else 0.0
                    market = bet["market"]
                    outcome = bet["outcome"]
                    period = "Game"  # Shadow bets are full-game for scores API

                    home_team = matched_score.get("home_team", "")
                    away_team = matched_score.get("away_team", "")

                    # Use universal grading function
                    grade_result = grade_bet(
                        market=market,
                        outcome=outcome,
                        points=points,
                        sport=sport_name,
                        period=period,
                        home_team=home_team,
                        away_team=away_team,
                        home_score=home_score,
                        away_score=away_score,
                        bet_odds=bet_odds,
                        bet_amount=bet_amount,
                    )

                    if grade_result.result == "UNGRADED":
                        results["ungraded_market"] += 1
                        continue

                    if grade_result.result == "VOID":
                        results["pushes"] += 1  # Count voids with pushes for simplicity
                        continue

                    # Determine is_winner for DB storage
                    if grade_result.result == "W":
                        is_winner = True
                        results["wins"] += 1
                    elif grade_result.result == "L":
                        is_winner = False
                        results["losses"] += 1
                    else:
                        # Push
                        is_winner = None
                        results["pushes"] += 1

                    # Build score string for result_score column
                    score_str = f"{int(home_score)}-{int(away_score)}"

                    # Update shadow bet
                    update_sql = text("""
                        UPDATE shadow_bet
                        SET is_graded = 1,
                            is_winner = :winner,
                            hypothetical_profit = :profit,
                            result_score = :score,
                            graded_at = :now
                        WHERE id = :id
                    """)
                    session.execute(update_sql, {
                        "winner": is_winner,
                        "profit": grade_result.profit,
                        "score": score_str,
                        "now": dt.datetime.now(),
                        "id": bet["id"],
                    })

                    results["graded"] += 1

                except Exception as e:
                    print(f"Grading error for bet {bet['id']}: {e}")
                    results["errors"] += 1

        session.commit()

    return results


def get_strategy_performance(days: int = 30) -> Dict:
    """
    Get performance summary for each strategy.
    """
    with get_session() as session:
        query = text("""
            SELECT
                strategy_name,
                sport,
                COUNT(*) as total_bets,
                SUM(CASE WHEN is_graded = 1 THEN 1 ELSE 0 END) as graded_bets,
                SUM(CASE WHEN is_winner = 1 THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN is_winner = 0 AND is_graded = 1 THEN 1 ELSE 0 END) as losses,
                SUM(hypothetical_amount) as total_wagered,
                SUM(CASE WHEN is_graded = 1 THEN hypothetical_profit ELSE 0 END) as total_profit,
                ROUND(AVG(edge_pct), 2) as avg_edge
            FROM shadow_bet
            WHERE created_at >= datetime('now', :days_ago)
            GROUP BY strategy_name, sport
            ORDER BY strategy_name, total_bets DESC
        """)

        results = session.execute(query, {"days_ago": f"-{days} days"}).fetchall()

        performance = {}
        for row in results:
            strat = row[0]
            if strat not in performance:
                performance[strat] = {"sports": {}, "total": {"bets": 0, "graded": 0, "wins": 0, "losses": 0, "profit": 0}}

            perf = {
                "bets": row[2],
                "graded": row[3] or 0,
                "wins": row[4] or 0,
                "losses": row[5] or 0,
                "wagered": row[6] or 0,
                "profit": row[7] or 0,
                "avg_edge": row[8] or 0,
            }

            # Calculate ROI if we have graded bets
            if perf["graded"] > 0 and perf["wagered"] > 0:
                perf["roi"] = round(100 * perf["profit"] / perf["wagered"], 2)
            else:
                perf["roi"] = None

            performance[strat]["sports"][row[1]] = perf
            performance[strat]["total"]["bets"] += perf["bets"]
            performance[strat]["total"]["graded"] += perf["graded"]
            performance[strat]["total"]["wins"] += perf["wins"]
            performance[strat]["total"]["losses"] += perf["losses"]
            performance[strat]["total"]["profit"] += perf["profit"]

        return performance


if __name__ == "__main__":
    # First run grading job
    print("Running grading job...")
    print("=" * 60)
    results = run_grading_job(days_back=10)
    print(f"Checked: {results['checked']} bets")
    print(f"Graded: {results['graded']} bets")
    print(f"Wins: {results['wins']}, Losses: {results['losses']}, Pushes: {results['pushes']}")
    print(f"No match found: {results['no_match']}")
    print(f"Ungraded (exotic market): {results['ungraded_market']}")
    print(f"Errors: {results['errors']}")
    print("=" * 60)

    # Show current performance
    print("\nStrategy Performance Summary:")
    print("=" * 60)

    perf = get_strategy_performance()
    for strat, data in perf.items():
        total = data["total"]
        print(f"\n{strat}:")
        print(f"  Total: {total['bets']} bets, {total['graded']} graded")
        print(f"  Record: {total['wins']}-{total['losses']}")
        print(f"  Profit: ${total['profit']:.2f}")

        for sport_name, stats in data["sports"].items():
            roi_str = f"{stats['roi']}%" if stats['roi'] is not None else "N/A"
            print(f"    {sport_name}: {stats['bets']} bets, {stats['wins']}-{stats['losses']}, ROI: {roi_str}")
