#!/usr/bin/env python3
"""
Niche League Analysis - Find profitable edges in lesser-followed markets.

Uses:
1. POD alert history to identify high-edge leagues
2. Shadow bet results to validate actual performance
3. Odds API historical data for backtesting
"""

import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import requests
import os

# Configuration
API_KEY = os.environ.get('ODDS_API_KEY', '80f545e743ed8a5fc8cf49a5081a9bce')
SHARP_BOOKS = ['pinnacle', 'betfair_ex_uk', 'betfair_ex_eu']
SOFT_BOOKS = ['bovada', 'betonlineag', 'mybookieag', 'betus', 'everygame']
MIN_EDGE = 3.0

def get_sport_map():
    return {1: 'Soccer', 2: 'Basketball', 3: 'Hockey', 4: 'Baseball', 5: 'Football', 6: 'Tennis', 7: 'MMA', 8: 'Golf'}

def analyze_pod_alerts(conn):
    """Analyze POD alerts to find high-edge leagues."""
    sport_map = get_sport_map()
    
    query = '''
    SELECT 
        sport_id,
        league,
        market,
        COUNT(*) as alerts,
        AVG(perc_change) as avg_edge,
        MIN(created_at) as first_seen,
        MAX(created_at) as last_seen
    FROM pod_alert
    WHERE perc_change >= 3.0
    GROUP BY sport_id, league, market
    HAVING COUNT(*) >= 50
    ORDER BY avg_edge DESC
    '''
    
    df = pd.read_sql_query(query, conn)
    df['sport'] = df['sport_id'].map(sport_map)
    df['days_active'] = (pd.to_datetime(df['last_seen']) - pd.to_datetime(df['first_seen'])).dt.days
    df['alerts_per_day'] = df['alerts'] / df['days_active'].clip(lower=1)
    
    return df

def analyze_shadow_bets(conn):
    """Analyze graded shadow bets to find actual profitable segments."""
    query = '''
    SELECT 
        sport,
        league,
        market,
        outcome,
        edge_pct,
        is_winner,
        hypothetical_profit,
        bet_odds,
        created_at
    FROM shadow_bet
    WHERE is_graded = 1
    '''
    
    df = pd.read_sql_query(query, conn)
    
    # Group by sport/league/market
    results = df.groupby(['sport', 'league', 'market']).agg(
        bets=('is_winner', 'count'),
        wins=('is_winner', 'sum'),
        profit=('hypothetical_profit', 'sum'),
        avg_edge=('edge_pct', 'mean'),
        avg_odds=('bet_odds', 'mean')
    ).reset_index()
    
    results['win_rate'] = (results['wins'] / results['bets'] * 100).round(1)
    results['roi'] = (results['profit'] / (results['bets'] * 10) * 100).round(1)
    
    return results.sort_values('profit', ascending=False)

def analyze_by_edge_bucket(conn):
    """Analyze performance by edge percentage buckets."""
    query = '''
    SELECT 
        sport,
        market,
        edge_pct,
        is_winner,
        hypothetical_profit
    FROM shadow_bet
    WHERE is_graded = 1
    '''
    
    df = pd.read_sql_query(query, conn)
    
    # Create edge buckets
    df['edge_bucket'] = pd.cut(df['edge_pct'], 
                               bins=[0, 4, 6, 8, 10, 15, 100],
                               labels=['3-4%', '4-6%', '6-8%', '8-10%', '10-15%', '15%+'])
    
    results = df.groupby(['sport', 'market', 'edge_bucket']).agg(
        bets=('is_winner', 'count'),
        wins=('is_winner', 'sum'),
        profit=('hypothetical_profit', 'sum')
    ).reset_index()
    
    results['win_rate'] = (results['wins'] / results['bets'] * 100).round(1)
    results['roi'] = (results['profit'] / (results['bets'] * 10) * 100).round(1)
    
    return results

def find_opportunity_gaps(conn):
    """Find leagues with high alert edge but few shadow bets (untapped opportunity)."""
    
    # Get alert data
    alerts_query = '''
    SELECT 
        sport_id,
        league,
        market,
        COUNT(*) as alerts,
        AVG(perc_change) as avg_edge
    FROM pod_alert
    WHERE perc_change >= 5.0
    GROUP BY sport_id, league, market
    HAVING COUNT(*) >= 100
    '''
    alerts_df = pd.read_sql_query(alerts_query, conn)
    alerts_df['sport'] = alerts_df['sport_id'].map(get_sport_map())
    
    # Get shadow bet data
    shadow_query = '''
    SELECT 
        sport,
        league,
        market,
        COUNT(*) as shadow_bets,
        SUM(CASE WHEN is_graded = 1 THEN 1 ELSE 0 END) as graded
    FROM shadow_bet
    GROUP BY sport, league, market
    '''
    shadow_df = pd.read_sql_query(shadow_query, conn)
    
    # Merge and find gaps
    merged = alerts_df.merge(
        shadow_df, 
        on=['sport', 'league', 'market'], 
        how='left'
    ).fillna(0)
    
    merged['coverage_pct'] = (merged['shadow_bets'] / merged['alerts'] * 100).round(1)
    merged = merged[merged['coverage_pct'] < 10]  # Less than 10% coverage
    
    return merged.sort_values('avg_edge', ascending=False)

def main():
    conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'bet.db'))
    
    print("=" * 80)
    print("NICHE LEAGUE EDGE ANALYSIS")
    print("=" * 80)
    print()
    
    # 1. High-edge alerts
    print("=== TOP HIGH-EDGE ALERT SOURCES (5%+ avg edge, 100+ alerts) ===")
    alerts = analyze_pod_alerts(conn)
    top_alerts = alerts[alerts['avg_edge'] >= 5.0].head(30)
    print(top_alerts[['sport', 'league', 'market', 'alerts', 'avg_edge', 'alerts_per_day']].to_string(index=False))
    print()
    
    # 2. Actual shadow bet performance
    print("=== SHADOW BET PERFORMANCE BY SEGMENT (min 10 bets) ===")
    shadow_results = analyze_shadow_bets(conn)
    shadow_results = shadow_results[shadow_results['bets'] >= 10]
    print(shadow_results.to_string(index=False))
    print()
    
    # 3. Performance by edge bucket
    print("=== PERFORMANCE BY EDGE BUCKET ===")
    edge_analysis = analyze_by_edge_bucket(conn)
    edge_analysis = edge_analysis[edge_analysis['bets'] >= 10]
    print(edge_analysis.to_string(index=False))
    print()
    
    # 4. Untapped opportunities
    print("=== UNTAPPED OPPORTUNITIES (high edge, low coverage) ===")
    gaps = find_opportunity_gaps(conn)
    print(gaps.head(20).to_string(index=False))
    print()
    
    # Summary recommendations
    print("=" * 80)
    print("RECOMMENDATIONS")
    print("=" * 80)
    
    # Find profitable segments
    profitable = shadow_results[shadow_results['roi'] > 5]
    if len(profitable) > 0:
        print("\n✅ PROFITABLE SEGMENTS (ROI > 5%):")
        print(profitable[['sport', 'league', 'market', 'bets', 'win_rate', 'roi', 'profit']].to_string(index=False))
    
    # Find segments to avoid
    losing = shadow_results[shadow_results['roi'] < -10]
    if len(losing) > 0:
        print("\n❌ SEGMENTS TO AVOID (ROI < -10%):")
        print(losing[['sport', 'league', 'market', 'bets', 'win_rate', 'roi', 'profit']].to_string(index=False))
    
    conn.close()

if __name__ == '__main__':
    main()
