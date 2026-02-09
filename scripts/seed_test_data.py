#!/usr/bin/env python3
"""Seed database with test data for line shopping development."""
import datetime as dt
import random
from typing import List

from src.db import (
    get_session, init_db, Base, get_engine,
    Book, Event, Line, Sport, Team, League, PodAlert
)


def clear_database():
    """Clear all tables."""
    print("Clearing database...")
    Base.metadata.drop_all(bind=get_engine())
    init_db()


def create_test_data():
    """Create comprehensive test data."""
    session = get_session()
    
    print("Creating sports and leagues...")
    # Sports
    nfl = Sport(id=1, name="Football")
    nba = Sport(id=2, name="Basketball")
    session.add_all([nfl, nba])
    
    # Leagues
    nfl_league = League(id=1, name="NFL", sport_id=1)
    nba_league = League(id=2, name="NBA", sport_id=2)
    session.add_all([nfl_league, nba_league])
    
    print("Creating teams...")
    # NFL Teams
    nfl_teams = [
        Team(id=1, name="Kansas City Chiefs", sport_id=1),
        Team(id=2, name="Buffalo Bills", sport_id=1),
        Team(id=3, name="Dallas Cowboys", sport_id=1),
        Team(id=4, name="San Francisco 49ers", sport_id=1),
        Team(id=5, name="Philadelphia Eagles", sport_id=1),
        Team(id=6, name="Miami Dolphins", sport_id=1),
    ]
    
    # NBA Teams
    nba_teams = [
        Team(id=101, name="Los Angeles Lakers", sport_id=2),
        Team(id=102, name="Boston Celtics", sport_id=2),
        Team(id=103, name="Golden State Warriors", sport_id=2),
        Team(id=104, name="Milwaukee Bucks", sport_id=2),
        Team(id=105, name="Denver Nuggets", sport_id=2),
        Team(id=106, name="Phoenix Suns", sport_id=2),
    ]
    
    session.add_all(nfl_teams + nba_teams)
    
    print("Creating events...")
    # Create events starting at different times
    events = []
    event_id = 1
    
    # NFL games
    for i in range(0, len(nfl_teams), 2):
        event = Event(
            id=event_id,
            sport_id=1,
            league_id=1,
            home_team_id=nfl_teams[i].id,
            away_team_id=nfl_teams[i+1].id,
            name=f"{nfl_teams[i+1].name} @ {nfl_teams[i].name}",
            start_time=dt.datetime.utcnow() + dt.timedelta(hours=random.randint(2, 72))
        )
        events.append(event)
        event_id += 1
    
    # NBA games
    for i in range(0, len(nba_teams), 2):
        event = Event(
            id=event_id,
            sport_id=2,
            league_id=2,
            home_team_id=nba_teams[i].id,
            away_team_id=nba_teams[i+1].id,
            name=f"{nba_teams[i+1].name} @ {nba_teams[i].name}",
            start_time=dt.datetime.utcnow() + dt.timedelta(hours=random.randint(1, 48))
        )
        events.append(event)
        event_id += 1
    
    session.add_all(events)
    
    print("Creating lines with varied odds...")
    # Create lines for each event at each book
    books = session.query(Book).all()
    
    for event in events:
        # Base odds for this game
        base_spread = random.choice([-7, -3.5, -1, 2.5, 6.5, 10])
        base_total = random.choice([210, 220.5, 228, 235.5, 242])
        
        for book in books:
            # Add some variance to odds between books
            spread_juice = random.choice([-115, -110, -108, -105, -102, 100])
            total_juice = random.choice([-115, -110, -108, -105, -102])
            ml_home = random.choice([-200, -150, -120, 110, 150, 200])
            ml_away = -ml_home + random.randint(-20, 20)
            
            # Spread lines
            lines = [
                Line(
                    book_id=book.id,
                    event_id=event.id,
                    team_id=event.home_team_id,
                    market="Spread",
                    period="game",
                    name=session.query(Team).get(event.home_team_id).name,
                    value=str(base_spread),
                    last_odds=spread_juice,
                    is_active=True,
                    max_bet=random.choice([1000, 2000, 5000])
                ),
                Line(
                    book_id=book.id,
                    event_id=event.id,
                    team_id=event.away_team_id,
                    market="Spread",
                    period="game",
                    name=session.query(Team).get(event.away_team_id).name,
                    value=str(-base_spread),
                    last_odds=spread_juice,
                    is_active=True,
                    max_bet=random.choice([1000, 2000, 5000])
                ),
                # Totals
                Line(
                    book_id=book.id,
                    event_id=event.id,
                    market="Total",
                    period="game",
                    name=f"Over {base_total}",
                    value=str(base_total),
                    last_odds=total_juice,
                    is_active=True,
                    max_bet=random.choice([1000, 2000, 5000])
                ),
                Line(
                    book_id=book.id,
                    event_id=event.id,
                    market="Total",
                    period="game",
                    name=f"Under {base_total}",
                    value=str(base_total),
                    last_odds=total_juice,
                    is_active=True,
                    max_bet=random.choice([1000, 2000, 5000])
                ),
                # Moneylines
                Line(
                    book_id=book.id,
                    event_id=event.id,
                    team_id=event.home_team_id,
                    market="MoneyLine",
                    period="game",
                    name=session.query(Team).get(event.home_team_id).name,
                    last_odds=ml_home,
                    is_active=True,
                    max_bet=random.choice([1000, 2000, 5000])
                ),
                Line(
                    book_id=book.id,
                    event_id=event.id,
                    team_id=event.away_team_id,
                    market="MoneyLine",
                    period="game",
                    name=session.query(Team).get(event.away_team_id).name,
                    last_odds=ml_away,
                    is_active=True,
                    max_bet=random.choice([1000, 2000, 5000])
                ),
            ]
            
            session.add_all(lines)
    
    print("Creating POD alerts...")
    # Create some POD alerts for testing
    alerts = []
    for i, event in enumerate(events[:3]):  # First 3 events
        home_team = session.query(Team).get(event.home_team_id)
        away_team = session.query(Team).get(event.away_team_id)
        
        alerts.extend([
            PodAlert(
                id=i*3 + 1,
                sport=nfl.name if event.sport_id == 1 else nba.name,
                match=event.name,
                market="Spread",
                period="game",
                outcome=home_team.name,
                points=base_spread,
                no_vig_price=-108,  # Sharp line
                game_start_timestamp=int(event.start_time.timestamp() * 1000),
                bet_limit=5000,
                alert_timestamp=int(dt.datetime.utcnow().timestamp() * 1000)
            ),
            PodAlert(
                id=i*3 + 2,
                sport=nfl.name if event.sport_id == 1 else nba.name,
                match=event.name,
                market="Total",
                period="game",
                outcome=f"Over {base_total}",
                points=base_total,
                no_vig_price=-107,
                game_start_timestamp=int(event.start_time.timestamp() * 1000),
                bet_limit=3000,
                alert_timestamp=int(dt.datetime.utcnow().timestamp() * 1000)
            ),
        ])
    
    session.add_all(alerts)
    
    print("Committing to database...")
    session.commit()
    session.close()
    
    print(f"Created {len(events)} events with {len(books)} books worth of lines")
    print(f"Created {len(alerts)} POD alerts")


def create_line_movements():
    """Simulate some line movements for steam detection."""
    session = get_session()
    
    print("\nSimulating line movements...")
    
    # Get some lines to move
    lines = session.query(Line).filter(
        Line.market == "Spread",
        Line.period == "game",
        Line.is_active == True
    ).limit(20).all()
    
    # Group by event and side
    from collections import defaultdict
    event_lines = defaultdict(list)
    
    for line in lines:
        key = (line.event_id, line.team_id)
        event_lines[key].append(line)
    
    # Create coordinated movement on first event
    if event_lines:
        first_key = list(event_lines.keys())[0]
        lines_to_move = event_lines[first_key]
        
        print(f"Moving {len(lines_to_move)} lines for steam effect...")
        for line in lines_to_move:
            # Make odds worse (steam)
            line.last_odds -= 5
            print(f"  {line.book.name}: {line.last_odds + 5} -> {line.last_odds}")
    
    session.commit()
    session.close()


if __name__ == "__main__":
    print("=== Seeding Test Data for Line Shopping ===\n")
    
    clear_database()
    create_test_data()
    create_line_movements()
    
    print("\n=== Test Data Created Successfully! ===")
    print("\nYou can now test with:")
    print("  gm shop aggregate         # Find best lines")
    print("  gm shop heat              # Check account heat")
    print("  gm shop steam             # Check for steam moves")
    print("  gm shop route 1 Spread home  # Route a specific bet")