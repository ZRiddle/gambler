"""Real-time line aggregation and best price tracking."""
import asyncio
import datetime as dt
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

from sqlalchemy.orm import Session

from src.db import get_session, Line, Event, BestLine
from src.utils.gm_logging import setup_logging
from src.pod import maps

logger = setup_logging(__name__)


class LineAggregator:
    """Aggregate lines across books to find best prices."""
    
    def __init__(self, session: Optional[Session] = None):
        self.session = session or get_session()
        self._line_cache: Dict[int, Dict[str, List[Line]]] = {}
        
    def aggregate_event_lines(self, event_id: int) -> Dict[str, BestLine]:
        """Aggregate all lines for an event and find best prices.
        
        Args:
            event_id: Event to aggregate lines for
            
        Returns:
            Dictionary of market keys to BestLine objects
        """
        # Get all active lines for event
        lines = self.session.query(Line).filter(
            Line.event_id == event_id,
            Line.is_active == True
        ).all()
        
        if not lines:
            logger.debug(f"No active lines found for event {event_id}")
            return {}
        
        # Group lines by market
        market_groups = self._group_lines_by_market(lines)
        
        # Find best line for each market
        best_lines = {}
        for market_key, market_lines in market_groups.items():
            best_line = BestLine.update_best_line(
                self.session,
                event_id=event_id,
                period=market_lines[0].period,
                market=market_lines[0].market,
                side=self._get_side_from_line(market_lines[0]),
                lines=market_lines
            )
            if best_line:
                best_lines[market_key] = best_line
                
        self.session.commit()
        return best_lines
    
    def _group_lines_by_market(self, lines: List[Line]) -> Dict[str, List[Line]]:
        """Group lines by market key (period, market, side, value).
        
        Args:
            lines: List of lines to group
            
        Returns:
            Dictionary mapping market keys to line lists
        """
        groups = defaultdict(list)
        
        for line in lines:
            # Create unique key for this market
            side = self._get_side_from_line(line)
            value = line.value if line.market in ["Spread", "Total"] else ""
            key = f"{line.period}|{line.market}|{side}|{value}"
            groups[key].append(line)
            
        return dict(groups)
    
    def _get_side_from_line(self, line: Line) -> str:
        """Extract side from line name.
        
        Args:
            line: Line object
            
        Returns:
            Side identifier (home/away, over/under, etc.)
        """
        if line.market == "Total":
            return "over" if "Over" in line.name else "under"
        elif line.market == "Spread":
            # Check if this is home or away team
            event = line.event
            if event.home_team_id and line.team_id == event.home_team_id:
                return "home"
            elif event.away_team_id and line.team_id == event.away_team_id:
                return "away"
            # Fallback to name matching
            return "home" if event.home_team.name in line.name else "away"
        elif line.market == "MoneyLine":
            event = line.event
            if event.home_team_id and line.team_id == event.home_team_id:
                return "home"
            elif event.away_team_id and line.team_id == event.away_team_id:
                return "away"
            return "home" if event.home_team.name in line.name else "away"
        else:
            # Props and other markets
            return line.name.lower().replace(" ", "_")
    
    async def aggregate_all_events_async(self, sport_id: Optional[int] = None) -> Dict[int, Dict[str, BestLine]]:
        """Aggregate lines for all active events asynchronously.
        
        Args:
            sport_id: Optional sport filter
            
        Returns:
            Dictionary mapping event IDs to their best lines
        """
        # Get active events
        query = self.session.query(Event).filter(
            Event.start_time > dt.datetime.utcnow()
        )
        
        if sport_id:
            query = query.filter(Event.sport_id == sport_id)
            
        events = query.all()
        logger.info(f"Aggregating lines for {len(events)} events")
        
        # Process events in batches
        results = {}
        batch_size = 10
        
        for i in range(0, len(events), batch_size):
            batch = events[i:i + batch_size]
            batch_results = await asyncio.gather(*[
                self._aggregate_event_async(event.id) 
                for event in batch
            ])
            
            for event, best_lines in zip(batch, batch_results):
                if best_lines:
                    results[event.id] = best_lines
                    
        return results
    
    async def _aggregate_event_async(self, event_id: int) -> Dict[str, BestLine]:
        """Async wrapper for event aggregation."""
        return await asyncio.to_thread(self.aggregate_event_lines, event_id)
    
    def find_line_shopping_opportunities(self, min_edge_bps: int = 50,
                                       min_books: int = 2) -> List[BestLine]:
        """Find profitable line shopping opportunities.
        
        Args:
            min_edge_bps: Minimum edge in basis points
            min_books: Minimum number of books offering line
            
        Returns:
            List of BestLine objects with good shopping value
        """
        opportunities = self.session.query(BestLine).filter(
            BestLine.edge_bps >= min_edge_bps,
            BestLine.books_available >= min_books,
            BestLine.updated_at > dt.datetime.utcnow() - dt.timedelta(minutes=5)
        ).order_by(
            BestLine.edge_bps.desc()
        ).all()
        
        logger.info(f"Found {len(opportunities)} line shopping opportunities")
        return opportunities
    
    def get_market_summary(self, event_id: int) -> str:
        """Get a summary of best lines for an event.
        
        Args:
            event_id: Event ID
            
        Returns:
            Formatted string summary
        """
        best_lines = BestLine.get_best_lines_for_event(self.session, event_id)
        
        if not best_lines:
            return "No lines available"
            
        summary = []
        for bl in best_lines:
            edge_str = f"+{bl.edge_bps}bps" if bl.edge_bps > 0 else ""
            summary.append(
                f"{bl.market} {bl.side} {bl.value or ''}: "
                f"{bl.best_odds:+d} @ {bl.best_book.name} "
                f"{edge_str}"
            )
            
        return "\n".join(summary)