"""Best line tracking for line shopping."""
import datetime as dt
from typing import List, Optional

from sqlalchemy import Column, DateTime, Integer, Float, ForeignKey, String, Boolean, Index
from sqlalchemy.orm import relationship, backref, Session

from src.db import Base, BaseMixin


class BestLine(Base, BaseMixin):
    """Track best available lines across all books for each market."""
    __tablename__ = "best_line"
    
    id = Column(Integer, primary_key=True)
    event_id = Column(Integer, ForeignKey("event.id"), nullable=False)
    event = relationship("Event", backref=backref("best_lines", uselist=True))
    
    # Market identifiers
    period = Column(String, nullable=False)  # game, 1H, Q1, etc.
    market = Column(String, nullable=False)  # Spread, Total, MoneyLine
    side = Column(String, nullable=False)    # home/away, over/under
    value = Column(String, nullable=True)    # spread/total value
    
    # Best line info
    best_odds = Column(Integer, nullable=False)
    best_book_id = Column(Integer, ForeignKey("book.id"), nullable=False)
    best_book = relationship("Book", foreign_keys=[best_book_id])
    best_line_id = Column(Integer, ForeignKey("line.id"), nullable=False)
    best_line = relationship("Line", foreign_keys=[best_line_id])
    
    # Second best for comparison
    second_odds = Column(Integer, nullable=True)
    second_book_id = Column(Integer, ForeignKey("book.id"), nullable=True)
    second_book = relationship("Book", foreign_keys=[second_book_id])
    
    # Metadata
    edge_bps = Column(Integer, default=0)  # basis points vs second best
    books_available = Column(Integer, default=1)  # number of books offering
    last_movement = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=dt.datetime.utcnow)
    updated_at = Column(DateTime, default=dt.datetime.utcnow, onupdate=dt.datetime.utcnow)
    
    # Indexes for fast lookups
    __table_args__ = (
        Index('idx_best_line_lookup', 'event_id', 'period', 'market', 'side'),
        Index('idx_best_line_updated', 'updated_at'),
    )
    
    @classmethod
    def update_best_line(cls, session: Session, event_id: int, period: str, 
                        market: str, side: str, lines: List['Line']) -> Optional['BestLine']:
        """Update or create best line entry for a market.
        
        Args:
            session: DB session
            event_id: Event ID
            period: Game period
            market: Market type
            side: Side of bet
            lines: List of lines to compare
            
        Returns:
            BestLine object if lines exist, None otherwise
        """
        if not lines:
            return None
            
        # Sort by odds (descending for positive odds)
        sorted_lines = sorted(lines, key=lambda x: x.last_odds, reverse=True)
        best = sorted_lines[0]
        
        # Calculate edge if multiple books
        edge_bps = 0
        second_odds = None
        second_book_id = None
        
        if len(sorted_lines) > 1:
            second = sorted_lines[1]
            second_odds = second.last_odds
            second_book_id = second.book_id
            
            # Calculate edge in basis points
            # For American odds, convert to implied probability
            from src.utils.odds import american_to_prob
            best_prob = american_to_prob(best.last_odds)
            second_prob = american_to_prob(second.last_odds)
            edge_bps = int((second_prob - best_prob) * 10000)
        
        # Get or create best line record
        best_line = session.query(cls).filter_by(
            event_id=event_id,
            period=period,
            market=market,
            side=side
        ).first()
        
        if not best_line:
            best_line = cls(
                event_id=event_id,
                period=period,
                market=market,
                side=side,
                value=best.value
            )
            session.add(best_line)
        
        # Check if line moved
        if best_line.best_odds != best.last_odds or best_line.best_book_id != best.book_id:
            best_line.last_movement = dt.datetime.utcnow()
        
        # Update fields
        best_line.best_odds = best.last_odds
        best_line.best_book_id = best.book_id
        best_line.best_line_id = best.id
        best_line.second_odds = second_odds
        best_line.second_book_id = second_book_id
        best_line.edge_bps = edge_bps
        best_line.books_available = len(lines)
        best_line.updated_at = dt.datetime.utcnow()
        
        return best_line
    
    @classmethod
    def get_best_lines_for_event(cls, session: Session, event_id: int,
                                 min_edge_bps: int = 0) -> List['BestLine']:
        """Get all best lines for an event, optionally filtered by edge.
        
        Args:
            session: DB session
            event_id: Event ID
            min_edge_bps: Minimum edge in basis points
            
        Returns:
            List of BestLine objects
        """
        query = session.query(cls).filter_by(event_id=event_id)
        
        if min_edge_bps > 0:
            query = query.filter(cls.edge_bps >= min_edge_bps)
            
        return query.order_by(cls.edge_bps.desc()).all()
    
    def __repr__(self):
        return (
            f"<BestLine({self.event_id}|{self.market}|{self.side}|"
            f"{self.best_odds}@{self.best_book.name if self.best_book else 'Unknown'}|"
            f"edge={self.edge_bps}bps)>"
        )