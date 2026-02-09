"""Account heat and limit tracking."""
import datetime as dt
import json
from typing import Dict, Optional

from sqlalchemy import Column, DateTime, Integer, Float, ForeignKey, String, Text, Boolean
from sqlalchemy.orm import relationship, backref, Session

from src.db import Base, BaseMixin, Book


class AccountStatus(Base, BaseMixin):
    """Track account status, limits, and heat level."""
    __tablename__ = "account_status"
    
    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey("book.id"), nullable=False)
    book = relationship("Book", backref=backref("account_status", uselist=False))
    account_id = Column(Integer, default=0)  # Support multiple accounts per book
    
    # Status
    is_active = Column(Boolean, default=True)
    is_limited = Column(Boolean, default=False)
    last_login = Column(DateTime, nullable=True)
    
    # Limits
    max_bet_default = Column(Float, default=1000.0)
    max_bet_nfl = Column(Float, nullable=True)
    max_bet_nba = Column(Float, nullable=True)
    max_bet_props = Column(Float, nullable=True)
    daily_limit = Column(Float, nullable=True)
    weekly_limit = Column(Float, nullable=True)
    
    # Heat tracking
    heat_level = Column(Float, default=0.0)  # 0-1 scale
    last_heat_update = Column(DateTime, default=dt.datetime.utcnow)
    limit_history = Column(Text, nullable=True)  # JSON array of limit changes
    
    # Metrics
    total_wagered = Column(Float, default=0.0)
    total_profit = Column(Float, default=0.0)
    win_rate = Column(Float, default=0.0)
    clv_rate = Column(Float, default=0.0)  # Closing line value rate
    
    created_at = Column(DateTime, default=dt.datetime.utcnow)
    updated_at = Column(DateTime, default=dt.datetime.utcnow, onupdate=dt.datetime.utcnow)
    
    @classmethod
    def update_heat_level(cls, session: Session, book_id: int, 
                         account_id: int = 0) -> float:
        """Update and return current heat level.
        
        Heat factors:
        - Recent bet volume
        - Win rate
        - CLV rate
        - Bet sizing patterns
        - Time of day patterns
        
        Returns:
            Heat level 0-1
        """
        from src.db import Bet
        
        status = cls.get_or_create(
            session, 
            book_id=book_id, 
            account_id=account_id
        )
        
        # Calculate heat from recent activity
        cutoff_7d = dt.datetime.utcnow() - dt.timedelta(days=7)
        cutoff_30d = dt.datetime.utcnow() - dt.timedelta(days=30)
        
        # Recent bets
        recent_bets = session.query(Bet).filter(
            Bet.book_id == book_id,
            Bet.account_id == account_id,
            Bet.created_at > cutoff_7d,
            Bet.status == "SUCCESS"
        ).all()
        
        # Volume heat
        volume_7d = sum(b.bet_amount for b in recent_bets)
        volume_heat = min(volume_7d / 10000, 1.0)  # $10k/week = max heat
        
        # Win rate heat
        wins = sum(1 for b in recent_bets if b.is_winner)
        win_rate = wins / max(len(recent_bets), 1)
        win_heat = max(0, (win_rate - 0.53) * 5)  # >53% adds heat quickly
        
        # Large bet heat
        large_bets = sum(1 for b in recent_bets if b.bet_amount > 500)
        large_heat = min(large_bets / 10, 0.5)  # 10 large bets = 0.5 heat
        
        # Time pattern heat (betting at odd hours)
        odd_hour_bets = sum(
            1 for b in recent_bets 
            if b.created_at.hour < 6 or b.created_at.hour > 23
        )
        time_heat = min(odd_hour_bets / max(len(recent_bets), 1), 0.3)
        
        # Combine factors
        heat = min(
            volume_heat * 0.3 +
            win_heat * 0.4 +
            large_heat * 0.2 +
            time_heat * 0.1,
            1.0
        )
        
        # Update status
        status.heat_level = heat
        status.last_heat_update = dt.datetime.utcnow()
        
        # Update metrics
        if recent_bets:
            status.total_wagered = sum(b.bet_amount for b in recent_bets)
            status.total_profit = sum(
                b.win_amount - b.bet_amount if b.is_winner else -b.bet_amount
                for b in recent_bets if b.is_winner is not None
            )
            status.win_rate = win_rate
        
        session.commit()
        return heat
    
    @classmethod
    def record_limit_change(cls, session: Session, book_id: int,
                          market: str, old_limit: float, new_limit: float,
                          account_id: int = 0):
        """Record when limits change."""
        status = cls.get_or_create(
            session,
            book_id=book_id,
            account_id=account_id
        )
        
        # Parse existing history
        history = []
        if status.limit_history:
            try:
                history = json.loads(status.limit_history)
            except:
                pass
        
        # Add new entry
        history.append({
            "timestamp": dt.datetime.utcnow().isoformat(),
            "market": market,
            "old_limit": old_limit,
            "new_limit": new_limit,
            "reduction_pct": round((1 - new_limit/old_limit) * 100, 1)
        })
        
        # Keep last 50 entries
        history = history[-50:]
        
        # Update record
        status.limit_history = json.dumps(history)
        status.is_limited = new_limit < old_limit * 0.5  # 50% reduction = limited
        
        # Update specific limits
        if market == "NFL":
            status.max_bet_nfl = new_limit
        elif market == "NBA":
            status.max_bet_nba = new_limit
        elif market == "PROPS":
            status.max_bet_props = new_limit
        else:
            status.max_bet_default = new_limit
            
        session.commit()
    
    @classmethod
    def get_safe_books(cls, session: Session, max_heat: float = 0.7) -> Dict[str, float]:
        """Get books that are safe to bet.
        
        Args:
            session: DB session
            max_heat: Maximum acceptable heat level
            
        Returns:
            Dict of book_name -> heat_level for safe books
        """
        statuses = session.query(cls).filter(
            cls.is_active == True,
            cls.heat_level <= max_heat
        ).all()
        
        return {
            status.book.name: status.heat_level 
            for status in statuses
        }
    
    def get_max_bet(self, market: str = "default") -> float:
        """Get maximum bet for a market."""
        if market == "NFL" and self.max_bet_nfl:
            return self.max_bet_nfl
        elif market == "NBA" and self.max_bet_nba:
            return self.max_bet_nba
        elif market == "PROPS" and self.max_bet_props:
            return self.max_bet_props
        else:
            return self.max_bet_default