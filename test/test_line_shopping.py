"""Tests for line shopping functionality."""
import datetime as dt
import pytest
from unittest.mock import Mock, patch

from src.db import (
    get_session, init_db, Base, get_engine,
    Book, Event, Line, Sport, Team, BestLine, AccountStatus
)
from src.line_shopping.aggregator import LineAggregator
from src.line_shopping.router import BetRouter, RouteOption, RouteDecision
from src.line_shopping.monitor import LineMonitor, LineMovement, SteamMove


@pytest.fixture
def setup_test_db():
    """Setup test database with sample data."""
    # Create test database
    Base.metadata.drop_all(bind=get_engine())
    init_db()
    
    session = get_session()
    
    # Add test books
    bovada = Book(id=1, name="Bovada")
    betonline = Book(id=2, name="BetOnline")
    everygame = Book(id=3, name="Everygame")
    session.add_all([bovada, betonline, everygame])
    
    # Add test sport and teams
    nfl = Sport(id=1, name="Football")
    chiefs = Team(id=1, name="Kansas City Chiefs", sport_id=1)
    bills = Team(id=2, name="Buffalo Bills", sport_id=1)
    session.add_all([nfl, chiefs, bills])
    
    # Add test event
    event = Event(
        id=1,
        sport_id=1,
        home_team_id=1,
        away_team_id=2,
        name="Buffalo Bills @ Kansas City Chiefs",
        start_time=dt.datetime.utcnow() + dt.timedelta(hours=24)
    )
    session.add(event)
    
    # Add test lines with different odds
    lines = [
        # Spread lines
        Line(
            book_id=1, event_id=1, team_id=1,
            market="Spread", period="game", name="Kansas City Chiefs",
            value="-7", last_odds=-110, is_active=True
        ),
        Line(
            book_id=2, event_id=1, team_id=1,
            market="Spread", period="game", name="Kansas City Chiefs",
            value="-7", last_odds=-105, is_active=True  # Better odds
        ),
        Line(
            book_id=3, event_id=1, team_id=1,
            market="Spread", period="game", name="Kansas City Chiefs",
            value="-7", last_odds=-115, is_active=True
        ),
        # Total lines
        Line(
            book_id=1, event_id=1,
            market="Total", period="game", name="Over 48.5",
            value="48.5", last_odds=-110, is_active=True
        ),
        Line(
            book_id=2, event_id=1,
            market="Total", period="game", name="Over 48.5",
            value="48.5", last_odds=-108, is_active=True  # Better odds
        ),
    ]
    session.add_all(lines)
    session.commit()
    
    yield session
    
    session.close()


def test_line_aggregator(setup_test_db):
    """Test line aggregation finds best prices."""
    session = setup_test_db
    aggregator = LineAggregator(session)
    
    # Aggregate lines for event
    best_lines = aggregator.aggregate_event_lines(event_id=1)
    
    # Should find best lines for spread and total
    assert len(best_lines) >= 2
    
    # Check spread best line
    spread_key = [k for k in best_lines.keys() if "Spread" in k][0]
    spread_best = best_lines[spread_key]
    
    assert spread_best.best_odds == -105  # BetOnline has best
    assert spread_best.best_book_id == 2
    assert spread_best.second_odds == -110
    assert spread_best.edge_bps > 0
    assert spread_best.books_available == 3


def test_bet_router(setup_test_db):
    """Test bet routing logic."""
    session = setup_test_db
    router = BetRouter(session)
    
    # Mock balance and heat functions
    with patch.object(router, '_get_book_balance', return_value=1000.0):
        with patch.object(router, '_calculate_heat_level', return_value=0.3):
            decision = router.find_best_route(
                event_id=1,
                market="Spread",
                side="home",
                period="game",
                value="-7",
                target_amount=500
            )
    
    assert decision.primary_route is not None
    assert decision.primary_route.book_id == 2  # BetOnline has best odds
    assert decision.primary_route.odds == -105
    assert decision.total_amount == 500
    assert len(decision.overflow_routes) == 0  # Should fit in one book


def test_bet_router_with_overflow(setup_test_db):
    """Test bet routing with overflow to multiple books."""
    session = setup_test_db
    router = BetRouter(session)
    
    # Mock balance and limits
    def mock_balance(book_id):
        return {1: 500, 2: 300, 3: 1000}[book_id]
    
    with patch.object(router, '_get_book_balance', side_effect=mock_balance):
        with patch.object(router, '_calculate_heat_level', return_value=0.3):
            with patch.object(router, '_get_max_bet', return_value=250):
                decision = router.find_best_route(
                    event_id=1,
                    market="Spread",
                    side="home",
                    period="game",
                    value="-7",
                    target_amount=500
                )
    
    assert decision.primary_route.book_id == 2  # Best odds
    assert len(decision.overflow_routes) > 0  # Need overflow
    assert decision.total_amount <= 500


def test_steam_detection(setup_test_db):
    """Test steam move detection."""
    session = setup_test_db
    monitor = LineMonitor(session)
    
    # Create line movements
    current_time = dt.datetime.utcnow()
    movements = [
        LineMovement(
            line_id=1, book_name="Bovada", market="Spread",
            old_odds=-110, new_odds=-115, movement_size=5,
            timestamp=current_time
        ),
        LineMovement(
            line_id=2, book_name="BetOnline", market="Spread",
            old_odds=-105, new_odds=-110, movement_size=5,
            timestamp=current_time
        ),
        LineMovement(
            line_id=3, book_name="Everygame", market="Spread",
            old_odds=-115, new_odds=-120, movement_size=5,
            timestamp=current_time
        ),
    ]
    
    # Detect steam
    steam_moves = monitor._detect_steam(movements)
    
    assert len(steam_moves) > 0
    steam = steam_moves[0]
    
    assert steam.books_moved == 3
    assert steam.consensus_direction == -1  # Odds getting worse
    assert steam.steam_confidence > 0.5
    assert monitor.should_follow_steam(steam)


def test_account_heat_tracking(setup_test_db):
    """Test account heat level calculation."""
    session = setup_test_db
    
    # Update heat for Bovada
    heat = AccountStatus.update_heat_level(session, book_id=1)
    
    # With no bets, heat should be low
    assert heat == 0.0
    
    # Get safe books
    safe_books = AccountStatus.get_safe_books(session)
    assert len(safe_books) >= 3  # All books should be safe


def test_line_shopping_opportunities(setup_test_db):
    """Test finding line shopping opportunities."""
    session = setup_test_db
    aggregator = LineAggregator(session)
    
    # First aggregate all lines
    aggregator.aggregate_event_lines(event_id=1)
    
    # Find opportunities
    opportunities = aggregator.find_line_shopping_opportunities(
        min_edge_bps=10,  # Low threshold for test
        min_books=2
    )
    
    # Should find at least spread opportunity
    assert len(opportunities) >= 1
    
    opp = opportunities[0]
    assert opp.edge_bps > 0
    assert opp.best_book_id == 2  # BetOnline