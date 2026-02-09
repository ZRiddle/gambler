"""Smart routing engine for optimal bet placement."""
import datetime as dt
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

from sqlalchemy.orm import Session

from src.db import get_session, Line, Bet, Book, BestLine, PodAlert
from src.utils.gm_logging import setup_logging
from src.bet.amount import get_bet_amount
from src.line_shopping.aggregator import LineAggregator
from src.pod import maps

logger = setup_logging(__name__)


@dataclass
class RouteOption:
    """Represents a betting route option."""
    book_id: int
    book_name: str
    line_id: int
    odds: int
    max_bet: float
    available_balance: float
    heat_level: float  # 0-1, higher = more heat
    last_bet_seconds: float
    can_bet: bool
    reason: Optional[str] = None


@dataclass
class RouteDecision:
    """Final routing decision."""
    primary_route: Optional[RouteOption]
    overflow_routes: List[Tuple[RouteOption, float]]  # (route, amount)
    total_amount: float
    expected_value: float


class BetRouter:
    """Routes bets to optimal books based on odds, limits, and account heat."""
    
    def __init__(self, session: Optional[Session] = None):
        self.session = session or get_session()
        self._balance_cache: Dict[int, float] = {}
        self._limit_cache: Dict[int, Dict[str, float]] = {}
        self.aggregator = LineAggregator(self.session)
        
    def find_best_route(self, event_id: int, market: str, side: str,
                       period: str = "game", value: Optional[str] = None,
                       target_amount: Optional[float] = None,
                       alert: Optional[PodAlert] = None) -> RouteDecision:
        """Find optimal routing for a bet.
        
        Args:
            event_id: Event to bet on
            market: Market type (Spread, Total, MoneyLine)
            side: Side to bet (home/away, over/under)
            period: Game period
            value: Line value for spreads/totals
            target_amount: Desired bet amount
            alert: Pod alert if applicable
            
        Returns:
            RouteDecision with optimal routing
        """
        # Get all available lines for this market
        lines = self._get_available_lines(event_id, market, side, period, value)
        
        if not lines:
            logger.warning(f"No lines available for {event_id} {market} {side}")
            return RouteDecision(None, [], 0, 0)
        
        # Build route options
        options = []
        for line in lines:
            option = self._build_route_option(line, alert)
            if option:
                options.append(option)
        
        # Sort by odds (best first)
        options.sort(key=lambda x: x.odds, reverse=True)
        
        # Filter to bettable options
        bettable = [opt for opt in options if opt.can_bet]
        
        if not bettable:
            logger.warning(f"No bettable options for {event_id} {market} {side}")
            return RouteDecision(None, [], 0, 0)
        
        # Determine bet amount if not specified
        if target_amount is None and alert:
            # Use first available line for amount calculation
            target_amount = get_bet_amount(lines[0], alert)
        
        if not target_amount or target_amount <= 0:
            return RouteDecision(None, [], 0, 0)
        
        # Route the bet
        return self._route_bet_amount(bettable, target_amount)
    
    def _get_available_lines(self, event_id: int, market: str, side: str,
                           period: str, value: Optional[str]) -> List[Line]:
        """Get all available lines matching criteria."""
        query = self.session.query(Line).filter(
            Line.event_id == event_id,
            Line.market == market,
            Line.period == period,
            Line.is_active == True
        )
        
        if value:
            query = query.filter(Line.value == value)
        
        lines = query.all()
        
        # Filter by side
        filtered = []
        for line in lines:
            line_side = self._get_line_side(line)
            if line_side == side:
                filtered.append(line)
                
        return filtered
    
    def _get_line_side(self, line: Line) -> str:
        """Determine which side a line represents."""
        if line.market == "Total":
            return "over" if "Over" in line.name else "under"
        elif line.market in ["Spread", "MoneyLine"]:
            event = line.event
            if event.home_team_id and line.team_id == event.home_team_id:
                return "home"
            elif event.away_team_id and line.team_id == event.away_team_id:
                return "away"
            # Fallback to name matching
            return "home" if event.home_team.name in line.name else "away"
        else:
            return line.name.lower().replace(" ", "_")
    
    def _build_route_option(self, line: Line, alert: Optional[PodAlert]) -> Optional[RouteOption]:
        """Build route option for a line."""
        book = line.book
        
        # Get balance
        balance = self._get_book_balance(book.id)
        
        # Get limits
        max_bet = self._get_max_bet(line)
        
        # Calculate heat level
        heat_level = self._calculate_heat_level(book.id)
        
        # Time since last bet
        last_bet_time = Bet.get_time_since_last_bet(self.session, line)
        
        # Determine if we can bet
        can_bet = True
        reason = None
        
        if balance < 10:
            can_bet = False
            reason = "Insufficient balance"
        elif heat_level > 0.8:
            can_bet = False
            reason = "Account too hot"
        elif last_bet_time < 30 and book.name != "Bovada":
            can_bet = False
            reason = "Too soon after last bet"
        
        return RouteOption(
            book_id=book.id,
            book_name=book.name,
            line_id=line.id,
            odds=line.last_odds,
            max_bet=min(max_bet, balance * 0.9),
            available_balance=balance,
            heat_level=heat_level,
            last_bet_seconds=last_bet_time,
            can_bet=can_bet,
            reason=reason
        )
    
    def _route_bet_amount(self, options: List[RouteOption], 
                         target_amount: float) -> RouteDecision:
        """Route bet amount across available options.
        
        Args:
            options: Available route options (sorted by odds)
            target_amount: Total amount to bet
            
        Returns:
            RouteDecision with routing plan
        """
        if not options:
            return RouteDecision(None, [], 0, 0)
        
        primary = options[0]
        overflow = []
        remaining = target_amount
        
        # Check if primary can handle full amount
        if primary.max_bet >= target_amount:
            return RouteDecision(
                primary_route=primary,
                overflow_routes=[],
                total_amount=target_amount,
                expected_value=self._calculate_ev(primary.odds, target_amount)
            )
        
        # Need to split across books
        routes = [(primary, min(primary.max_bet, remaining))]
        remaining -= routes[0][1]
        
        # Fill overflow books
        for option in options[1:]:
            if remaining <= 0:
                break
                
            amount = min(option.max_bet, remaining)
            if amount >= 10:  # Minimum bet size
                overflow.append((option, amount))
                remaining -= amount
        
        # Calculate total EV
        total_ev = sum(
            self._calculate_ev(route.odds, amount)
            for route, amount in routes + overflow
        )
        
        return RouteDecision(
            primary_route=primary,
            overflow_routes=overflow,
            total_amount=target_amount - remaining,
            expected_value=total_ev
        )
    
    def _get_book_balance(self, book_id: int) -> float:
        """Get current balance for a book."""
        if book_id in self._balance_cache:
            return self._balance_cache[book_id]
            
        # Get balance from book's API
        book = self.session.query(Book).get(book_id)
        if book and book.name in maps.BALANCE_FCN_BY_BOOK:
            try:
                balance = maps.BALANCE_FCN_BY_BOOK[book.name]()
                self._balance_cache[book_id] = balance
                return balance
            except Exception as e:
                logger.error(f"Failed to get balance for {book.name}: {e}")
                
        return 0.0
    
    def _get_max_bet(self, line: Line) -> float:
        """Get maximum bet for a line."""
        # First check line's stored max
        if line.max_bet and line.max_bet > 0:
            return line.max_bet
            
        # Otherwise use book defaults
        book_limits = {
            "Bovada": 5000,
            "BetOnline": 1000,
            "Everygame": 500,
            "BetUS": 500,
            "BetNow": 250,
            "BetWhale": 250,
            "Nitro": 1000,
            "Sportsbetting": 1000,
        }
        
        return book_limits.get(line.book.name, 100)
    
    def _calculate_heat_level(self, book_id: int) -> float:
        """Calculate account heat level (0-1).
        
        Higher values indicate more risk of limits/bans.
        """
        # Count recent bets
        recent_bets = self.session.query(Bet).filter(
            Bet.book_id == book_id,
            Bet.created_at > dt.datetime.utcnow() - dt.timedelta(days=7),
            Bet.status == "SUCCESS"
        ).count()
        
        # Count recent wins
        recent_wins = self.session.query(Bet).filter(
            Bet.book_id == book_id,
            Bet.created_at > dt.datetime.utcnow() - dt.timedelta(days=7),
            Bet.is_winner == True
        ).count()
        
        # Base heat from volume
        volume_heat = min(recent_bets / 50, 1.0)  # 50 bets/week = max heat
        
        # Win rate heat
        win_rate = recent_wins / max(recent_bets, 1)
        win_heat = max(0, (win_rate - 0.55) * 10)  # >55% win rate adds heat
        
        return min(volume_heat + win_heat, 1.0)
    
    def _calculate_ev(self, odds: int, amount: float) -> float:
        """Calculate expected value for American odds."""
        from src.utils.odds import american_to_prob
        
        # Assume fair probability is POD sharp line
        # For now, use simple 2% edge assumption
        prob = american_to_prob(odds)
        fair_prob = prob - 0.02
        
        if odds > 0:
            profit = amount * (odds / 100)
        else:
            profit = amount * (100 / abs(odds))
            
        ev = (fair_prob * profit) - ((1 - fair_prob) * amount)
        return ev
    
    def use_best_line_for_alert(self, alert: PodAlert, 
                               active_book_ids: Optional[List[int]] = None) -> Optional[RouteDecision]:
        """Use line aggregator to find and route to best line for an alert.
        
        This is the main entry point for line shopping integration.
        
        Args:
            alert: POD alert to match
            active_book_ids: List of book IDs to consider
            
        Returns:
            RouteDecision with optimal routing, or None if no match
        """
        # First update best lines for this event
        self.aggregator.aggregate_event_lines(alert.event_id)
        
        # Get best line for this market
        best_line = self.session.query(BestLine).filter_by(
            event_id=alert.event_id,
            period=alert.period,
            market=alert.market
        ).first()
        
        if not best_line:
            logger.debug(f"No best line found for alert {alert.id}")
            return None
            
        # Use the best line info to route
        return self.find_best_route(
            event_id=alert.event_id,
            market=alert.market,
            side=best_line.side,
            period=alert.period,
            value=best_line.value,
            alert=alert
        )
    
    def get_line_shopping_stats(self) -> Dict[str, float]:
        """Get statistics on line shopping performance.
        
        Returns:
            Dictionary with stats like average edge, total savings, etc.
        """
        # Calculate recent line shopping benefits
        recent_best_lines = self.session.query(BestLine).filter(
            BestLine.updated_at > dt.datetime.utcnow() - dt.timedelta(days=7),
            BestLine.edge_bps > 0
        ).all()
        
        if not recent_best_lines:
            return {
                "avg_edge_bps": 0,
                "total_opportunities": 0,
                "potential_savings": 0
            }
            
        avg_edge = sum(bl.edge_bps for bl in recent_best_lines) / len(recent_best_lines)
        
        # Estimate savings based on $100 bets
        total_savings = sum(
            bl.edge_bps * 0.01  # Convert bps to dollars on $100
            for bl in recent_best_lines
        )
        
        return {
            "avg_edge_bps": round(avg_edge, 1),
            "total_opportunities": len(recent_best_lines),
            "potential_savings": round(total_savings, 2),
            "books_used": len(set(bl.best_book_id for bl in recent_best_lines))
        }