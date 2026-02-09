#!/usr/bin/env python3
"""
CLV (Closing Line Value) Analysis Report.

Analyzes betting edge by comparing placed odds to closing lines.
CLV is the gold standard for measuring betting skill.

Usage:
    python scripts/clv_analysis.py [--days 30]
"""

import argparse
import os
import sys
import sqlite3
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'bet.db')


def run_analysis(days: int = 30):
    """Run CLV analysis and print report."""
    conn = sqlite3.connect(DB_PATH)
    
    print("=" * 70)
    print("📈 CLV (CLOSING LINE VALUE) ANALYSIS REPORT")
    print("=" * 70)
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print()
    
    # Overall CLV stats
    cursor = conn.execute("""
        SELECT 
            COUNT(*) as total_bets,
            SUM(CASE WHEN clv_pct > 0 THEN 1 ELSE 0 END) as positive_clv,
            SUM(CASE WHEN clv_pct < 0 THEN 1 ELSE 0 END) as negative_clv,
            ROUND(AVG(clv_pct), 3) as avg_clv,
            ROUND(AVG(CASE WHEN clv_pct > 0 THEN clv_pct END), 3) as avg_positive_clv,
            ROUND(AVG(CASE WHEN clv_pct < 0 THEN clv_pct END), 3) as avg_negative_clv
        FROM shadow_bet
        WHERE closing_odds IS NOT NULL
    """)
    row = cursor.fetchone()
    total, pos, neg, avg_clv, avg_pos, avg_neg = row
    
    print("📊 OVERALL SHADOW BETS CLV")
    print("-" * 40)
    print(f"  Total bets with CLV data: {total}")
    print(f"  Beat closing line: {pos} ({100*pos/total:.1f}%)" if total else "  No data")
    print(f"  Lost to closing line: {neg} ({100*neg/total:.1f}%)" if total else "")
    print(f"  Average CLV: {avg_clv:+.2f}%" if avg_clv else "  Average CLV: N/A")
    print(f"  Avg when positive: {avg_pos:+.2f}%" if avg_pos else "")
    print(f"  Avg when negative: {avg_neg:.2f}%" if avg_neg else "")
    print()
    
    # CLV by Sport
    print("📊 CLV BY SPORT")
    print("-" * 40)
    cursor = conn.execute("""
        SELECT 
            sport,
            COUNT(*) as bets,
            ROUND(AVG(clv_pct), 2) as avg_clv,
            SUM(CASE WHEN clv_pct > 0 THEN 1 ELSE 0 END) as beat_close,
            SUM(CASE WHEN is_winner = 1 THEN hypothetical_profit ELSE -hypothetical_amount END) as pnl
        FROM shadow_bet
        WHERE closing_odds IS NOT NULL
        GROUP BY sport
        ORDER BY avg_clv DESC
    """)
    print(f"  {'Sport':<15} {'Bets':>6} {'Avg CLV':>10} {'Beat %':>8} {'PnL':>10}")
    for row in cursor:
        sport, bets, avg_clv, beat, pnl = row
        beat_pct = 100 * beat / bets if bets else 0
        pnl_str = f"${pnl:.0f}" if pnl else "N/A"
        print(f"  {sport:<15} {bets:>6} {avg_clv:>+10.2f}% {beat_pct:>7.1f}% {pnl_str:>10}")
    print()
    
    # CLV by Market
    print("📊 CLV BY MARKET TYPE")
    print("-" * 40)
    cursor = conn.execute("""
        SELECT 
            market,
            COUNT(*) as bets,
            ROUND(AVG(clv_pct), 2) as avg_clv,
            SUM(CASE WHEN clv_pct > 0 THEN 1 ELSE 0 END) as beat_close
        FROM shadow_bet
        WHERE closing_odds IS NOT NULL
        GROUP BY market
        ORDER BY avg_clv DESC
    """)
    print(f"  {'Market':<15} {'Bets':>6} {'Avg CLV':>10} {'Beat %':>8}")
    for row in cursor:
        market, bets, avg_clv, beat = row
        beat_pct = 100 * beat / bets if bets else 0
        print(f"  {market:<15} {bets:>6} {avg_clv:>+10.2f}% {beat_pct:>7.1f}%")
    print()
    
    # CLV Buckets vs Results
    print("📊 CLV BUCKETS VS WIN RATE (Critical Validation)")
    print("-" * 40)
    cursor = conn.execute("""
        SELECT 
            CASE 
                WHEN clv_pct > 3 THEN '1. Strong +CLV (>3%)'
                WHEN clv_pct > 0 THEN '2. Slight +CLV (0-3%)'
                WHEN clv_pct > -3 THEN '3. Slight -CLV (-3-0%)'
                ELSE '4. Strong -CLV (<-3%)'
            END as clv_bucket,
            COUNT(*) as bets,
            SUM(CASE WHEN is_winner = 1 THEN 1 ELSE 0 END) as wins,
            ROUND(AVG(clv_pct), 2) as avg_clv,
            SUM(CASE WHEN is_winner = 1 THEN hypothetical_profit ELSE -hypothetical_amount END) as pnl
        FROM shadow_bet
        WHERE closing_odds IS NOT NULL AND is_graded = 1
        GROUP BY clv_bucket
        ORDER BY clv_bucket
    """)
    print(f"  {'CLV Bucket':<25} {'Bets':>6} {'Wins':>6} {'Win%':>7} {'PnL':>10}")
    for row in cursor:
        bucket, bets, wins, avg_clv, pnl = row
        win_pct = 100 * wins / bets if bets else 0
        pnl_str = f"${pnl:.0f}" if pnl else "N/A"
        print(f"  {bucket:<25} {bets:>6} {wins:>6} {win_pct:>6.1f}% {pnl_str:>10}")
    print()
    
    # Recent CLV trend
    print("📊 RECENT CLV TREND (Last 100 graded)")
    print("-" * 40)
    cursor = conn.execute("""
        SELECT 
            ROUND(AVG(clv_pct), 2) as avg_clv,
            COUNT(*) as bets,
            SUM(CASE WHEN clv_pct > 0 THEN 1 ELSE 0 END) as beat
        FROM (
            SELECT clv_pct
            FROM shadow_bet
            WHERE closing_odds IS NOT NULL AND is_graded = 1
            ORDER BY graded_at DESC
            LIMIT 100
        )
    """)
    row = cursor.fetchone()
    if row and row[1]:
        avg_clv, bets, beat = row
        print(f"  Recent CLV: {avg_clv:+.2f}%")
        print(f"  Beat closing line: {beat}/{bets} ({100*beat/bets:.1f}%)")
    else:
        print("  Not enough graded bets with CLV data yet")
    print()
    
    # Real bets CLV
    cursor = conn.execute("""
        SELECT COUNT(*) FROM bet WHERE closing_odds IS NOT NULL
    """)
    real_clv_count = cursor.fetchone()[0]
    
    print("📊 REAL BETS CLV")
    print("-" * 40)
    if real_clv_count > 0:
        cursor = conn.execute("""
            SELECT 
                COUNT(*) as bets,
                ROUND(AVG((
                    CASE WHEN closing_odds > 0 THEN 100.0/(closing_odds+100) ELSE ABS(closing_odds)/(ABS(closing_odds)+100.0) END
                    - CASE WHEN odds > 0 THEN 100.0/(odds+100) ELSE ABS(odds)/(ABS(odds)+100.0) END
                ) * 100), 2) as avg_clv
            FROM bet
            WHERE closing_odds IS NOT NULL AND odds != 0
        """)
        row = cursor.fetchone()
        print(f"  Bets with CLV: {row[0]}")
        print(f"  Average CLV: {row[1]:+.2f}%" if row[1] else "  Average CLV: N/A")
    else:
        print("  No real bets have CLV data yet (capture runs before game time)")
    print()
    
    print("=" * 70)
    print("💡 INTERPRETATION:")
    print("  • Positive CLV = you got better odds than the market close")
    print("  • Consistent +CLV = PROVEN edge, regardless of short-term results")
    print("  • +CLV bets should have higher win rate than implied odds")
    print("=" * 70)
    
    conn.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='CLV Analysis Report')
    parser.add_argument('--days', type=int, default=30, help='Days to analyze')
    args = parser.parse_args()
    run_analysis(args.days)
