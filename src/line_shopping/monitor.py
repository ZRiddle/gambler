"""Line movement monitoring and steam detection."""
import asyncio
import datetime as dt
from typing import Dict, List, Optional, Set
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy import and_

from src.db import get_session, Line, Event, Book
from src.utils.gm_logging import setup_logging

logger = setup_logging(__name__)


@dataclass
class LineMovement:
    """Represents a line movement."""
    line_id: int
    book_name: str
    market: str
    old_odds: int
    new_odds: int
    movement_size: int
    timestamp: dt.datetime
    is_steam: bool = False


@dataclass
class SteamMove:
    """Represents coordinated line movement (steam)."""
    event_id: int
    market: str
    side: str
    movements: List[LineMovement]
    consensus_direction: int  # 1 = odds improving, -1 = odds worsening
    books_moved: int
    max_movement: int
    steam_confidence: float  # 0-1


class LineMonitor:
    """Monitor lines for movements and steam."""
    
    def __init__(self, session: Optional[Session] = None):
        self.session = session or get_session()
        self._line_history: Dict[int, Dict[str, int]] = {}  # line_id -> {timestamp: odds}
        self._steam_alerts: List[SteamMove] = []
        
    async def monitor_lines(self, refresh_seconds: int = 10):
        """Continuously monitor lines for movements.
        
        Args:
            refresh_seconds: How often to check for updates
        """
        logger.info("Starting line monitor")
        
        while True:
            try:
                movements = await self._check_movements()
                
                if movements:
                    logger.info(f"Detected {len(movements)} line movements")
                    
                    # Check for steam
                    steam_moves = self._detect_steam(movements)
                    
                    for steam in steam_moves:
                        logger.warning(
                            f"STEAM DETECTED: {steam.event_id} {steam.market} {steam.side} "
                            f"moved at {steam.books_moved} books, max {steam.max_movement} points"
                        )
                        self._steam_alerts.append(steam)
                        
            except Exception as e:
                logger.error(f"Error in line monitor: {e}")
                
            await asyncio.sleep(refresh_seconds)
    
    async def _check_movements(self) -> List[LineMovement]:
        """Check all active lines for movements."""
        # Get all active lines
        lines = self.session.query(Line).filter(
            Line.is_active == True,
            Line.event_id.in_(
                self.session.query(Event.id).filter(
                    Event.start_time > dt.datetime.utcnow(),
                    Event.start_time < dt.datetime.utcnow() + dt.timedelta(hours=24)
                )
            )
        ).all()
        
        movements = []
        current_time = dt.datetime.utcnow()
        
        for line in lines:
            # Check if we have history
            if line.id not in self._line_history:
                self._line_history[line.id] = {}
                
            history = self._line_history[line.id]
            
            # Check for movement
            if history and line.last_odds != list(history.values())[-1]:
                old_odds = list(history.values())[-1]
                movement = LineMovement(
                    line_id=line.id,
                    book_name=line.book.name,
                    market=line.market,
                    old_odds=old_odds,
                    new_odds=line.last_odds,
                    movement_size=abs(line.last_odds - old_odds),
                    timestamp=current_time
                )
                movements.append(movement)
                
            # Update history
            history[current_time.isoformat()] = line.last_odds
            
            # Keep only last hour of history
            cutoff = (current_time - dt.timedelta(hours=1)).isoformat()
            self._line_history[line.id] = {
                k: v for k, v in history.items() if k > cutoff
            }
            
        return movements
    
    def _detect_steam(self, movements: List[LineMovement], 
                     time_window: int = 300) -> List[SteamMove]:
        """Detect steam (coordinated line movement).
        
        Args:
            movements: Recent line movements
            time_window: Seconds to look for coordinated moves
            
        Returns:
            List of detected steam moves
        """
        if not movements:
            return []
            
        # Group movements by event and market
        from collections import defaultdict
        grouped = defaultdict(list)
        
        cutoff_time = dt.datetime.utcnow() - dt.timedelta(seconds=time_window)
        
        for move in movements:
            if move.timestamp < cutoff_time:
                continue
                
            # Get line details
            line = self.session.query(Line).get(move.line_id)
            if not line:
                continue
                
            key = (line.event_id, line.market, self._get_line_side(line))
            grouped[key].append(move)
        
        # Analyze each group for steam
        steam_moves = []
        
        for (event_id, market, side), group_moves in grouped.items():
            # Need multiple books moving
            if len(group_moves) < 2:
                continue
                
            # Check if moves are in same direction
            directions = [1 if m.new_odds > m.old_odds else -1 for m in group_moves]
            consensus = sum(directions)
            
            # Significant consensus?
            if abs(consensus) < len(group_moves) * 0.7:
                continue
                
            # Calculate steam confidence
            books_moved = len(set(m.book_name for m in group_moves))
            max_movement = max(m.movement_size for m in group_moves)
            
            # Sharp books moving = higher confidence
            sharp_books = {"Pinnacle", "Circa", "BetCRIS"}
            sharp_moves = sum(1 for m in group_moves if m.book_name in sharp_books)
            
            confidence = min(
                (books_moved / 5) * 0.4 +  # More books = higher confidence
                (max_movement / 50) * 0.3 +  # Bigger moves = higher confidence
                (sharp_moves / max(1, books_moved)) * 0.3,  # Sharp books = higher confidence
                1.0
            )
            
            if confidence > 0.5:
                steam_moves.append(SteamMove(
                    event_id=event_id,
                    market=market,
                    side=side,
                    movements=group_moves,
                    consensus_direction=1 if consensus > 0 else -1,
                    books_moved=books_moved,
                    max_movement=max_movement,
                    steam_confidence=confidence
                ))
                
        return steam_moves
    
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
            return "home" if event.home_team.name in line.name else "away"
        else:
            return line.name.lower().replace(" ", "_")
    
    def get_recent_steam(self, minutes: int = 30) -> List[SteamMove]:
        """Get recent steam moves.
        
        Args:
            minutes: How far back to look
            
        Returns:
            List of recent steam moves
        """
        cutoff = dt.datetime.utcnow() - dt.timedelta(minutes=minutes)
        return [
            steam for steam in self._steam_alerts
            if steam.movements[0].timestamp > cutoff
        ]
    
    def should_follow_steam(self, steam: SteamMove) -> bool:
        """Determine if we should follow a steam move.
        
        Args:
            steam: Steam move to evaluate
            
        Returns:
            True if we should bet following the steam
        """
        # High confidence steam from multiple books including sharps
        if steam.steam_confidence > 0.7 and steam.books_moved >= 3:
            return True
            
        # Very large movement even with fewer books
        if steam.max_movement >= 100 and steam.steam_confidence > 0.6:
            return True
            
        # Sharp book initiated
        sharp_initiated = any(
            m.book_name in {"Pinnacle", "Circa"} 
            for m in steam.movements[:2]  # First movers
        )
        if sharp_initiated and steam.books_moved >= 2:
            return True
            
        return False