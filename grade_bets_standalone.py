#!/usr/bin/env python3
"""
Standalone grading script that avoids grequests conflicts.
"""
import requests
import sqlite3
from datetime import datetime, timedelta
import re

API_KEY = '217b1a270ff79943fcc6be5f478cab0c'
DB_PATH = 'bet.db'

SPORT_KEYS = {
    'Basketball': ['basketball_nba', 'basketball_ncaab'],
    'Hockey': ['icehockey_nhl'],
    'Football': ['americanfootball_nfl', 'americanfootball_ncaaf'],
    'Baseball': ['baseball_mlb'],
}

def get_scores(sport_key, days_from=3):
    """Fetch completed scores from The-Odds-API."""
    url = f'https://api.the-odds-api.com/v4/sports/{sport_key}/scores'
    params = {'apiKey': API_KEY, 'daysFrom': days_from}
    try:
        resp = requests.get(url, params=params, timeout=30)
        if resp.status_code == 200:
            return [s for s in resp.json() if s.get('completed')]
        else:
            print(f"API error {resp.status_code}: {resp.text[:100]}")
            return []
    except Exception as e:
        print(f"Error fetching {sport_key}: {e}")
        return []

def normalize_team(name):
    """Normalize team name for matching."""
    return re.sub(r'[^a-z]', '', name.lower())

def find_matching_score(event_name, scores):
    """Find a matching score for an event."""
    event_norm = normalize_team(event_name)
    for score in scores:
        home_norm = normalize_team(score['home_team'])
        away_norm = normalize_team(score['away_team'])
        if home_norm in event_norm or away_norm in event_norm:
            return score
    return None

def get_final_score(score_obj, team_name):
    """Get final score for a team."""
    team_norm = normalize_team(team_name)
    for s in score_obj.get('scores', []):
        if normalize_team(s['name']) == team_norm or team_norm in normalize_team(s['name']):
            return int(s['score'])
    return None

def grade_bet(bet, score):
    """Grade a single bet. Returns True=win, False=loss, None=can't grade."""
    market = bet['market']
    outcome = bet['outcome']
    points = float(bet['points'] or 0)
    
    scores_list = score.get('scores', [])
    if len(scores_list) != 2:
        return None
    
    home_team = score['home_team']
    away_team = score['away_team']
    home_score = int(scores_list[0]['score']) if scores_list[0]['name'] == home_team else int(scores_list[1]['score'])
    away_score = int(scores_list[1]['score']) if scores_list[1]['name'] == away_team else int(scores_list[0]['score'])
    
    # Fix: get scores correctly
    for s in scores_list:
        if s['name'] == home_team:
            home_score = int(s['score'])
        elif s['name'] == away_team:
            away_score = int(s['score'])
    
    total = home_score + away_score
    
    if market == 'MoneyLine':
        # Determine which team was bet on
        if normalize_team(outcome) in normalize_team(home_team):
            return home_score > away_score
        elif normalize_team(outcome) in normalize_team(away_team):
            return away_score > home_score
        else:
            return None
    
    elif market == 'Spread':
        # Determine which team, apply spread
        if normalize_team(outcome) in normalize_team(home_team):
            return (home_score + points) > away_score
        elif normalize_team(outcome) in normalize_team(away_team):
            return (away_score + points) > home_score
        else:
            return None
    
    elif market == 'Total':
        if 'over' in outcome.lower():
            return total > points
        elif 'under' in outcome.lower():
            return total < points
        else:
            return None
    
    return None

def main():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    stats = {'checked': 0, 'graded': 0, 'wins': 0, 'losses': 0, 'no_match': 0}
    
    # Get ungraded bets
    cursor.execute("""
        SELECT id, sport, league, event_name, market, outcome, points, game_start_timestamp, hypothetical_amount
        FROM shadow_bet 
        WHERE is_graded = 0 
        AND game_start_timestamp < ?
    """, (int((datetime.now() - timedelta(hours=3)).timestamp() * 1000),))
    
    bets = cursor.fetchall()
    stats['checked'] = len(bets)
    print(f"Found {len(bets)} ungraded bets")
    
    # Group by sport
    by_sport = {}
    for bet in bets:
        sport = bet['sport']
        if sport not in by_sport:
            by_sport[sport] = []
        by_sport[sport].append(dict(bet))
    
    # Process each sport
    for sport, sport_bets in by_sport.items():
        sport_keys = SPORT_KEYS.get(sport, [])
        if not sport_keys:
            stats['no_match'] += len(sport_bets)
            continue
        
        # Fetch all scores for this sport
        all_scores = []
        for key in sport_keys:
            all_scores.extend(get_scores(key))
        
        print(f"{sport}: {len(sport_bets)} bets, {len(all_scores)} completed games")
        
        for bet in sport_bets:
            score = find_matching_score(bet['event_name'], all_scores)
            if not score:
                stats['no_match'] += 1
                continue
            
            result = grade_bet(bet, score)
            if result is None:
                stats['no_match'] += 1
                continue
            
            profit = bet['hypothetical_amount'] * 0.91 if result else -bet['hypothetical_amount']
            
            cursor.execute("""
                UPDATE shadow_bet 
                SET is_graded = 1, is_winner = ?, hypothetical_profit = ?, graded_at = ?
                WHERE id = ?
            """, (result, profit, datetime.now(), bet['id']))
            
            stats['graded'] += 1
            if result:
                stats['wins'] += 1
            else:
                stats['losses'] += 1
    
    conn.commit()
    conn.close()
    
    print(f"\nResults:")
    print(f"  Checked: {stats['checked']}")
    print(f"  Graded: {stats['graded']}")
    print(f"  Record: {stats['wins']}-{stats['losses']}")
    print(f"  No match: {stats['no_match']}")
    
    if stats['graded'] > 0:
        win_rate = stats['wins'] / stats['graded'] * 100
        print(f"  Win rate: {win_rate:.1f}%")

if __name__ == '__main__':
    main()
