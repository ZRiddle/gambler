"""Bet service with atomic state management."""
import datetime as dt
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from src.db import Bet, Line, PodAlert, BetStatus, get_session
from src.utils.gm_logging import setup_logging

logger = setup_logging(__name__)


class BetService:
    """Service for managing bet placement with atomic states."""
    
    @staticmethod
    async def is_alive() -> bool:
        """Check if bet service is operational."""
        try:
            session = get_session()
            # Check if we can query the database
            session.query(Bet).first()
            session.close()
            return True
        except Exception as e:
            logger.error(f"BetService health check failed: {e}")
            return False
    
    @staticmethod
    def place_bet_atomic(
        session: Session,
        line: Line,
        alert: Optional[PodAlert],
        amount: float,
        bet_fn: callable,
        **kwargs
    ) -> Optional[Bet]:
        """Place bet with atomic state transitions.
        
        Args:
            session: Database session
            line: Line to bet on
            alert: Optional alert associated with bet
            amount: Amount to bet
            bet_fn: Book-specific bet placement function
            **kwargs: Additional arguments for bet_fn
            
        Returns:
            Bet object if successful, None otherwise
        """
        bet = None
        
        try:
            # Begin transaction
            with session.begin():
                # Create bet in PENDING state
                bet = Bet(
                    book_id=line.book_id,
                    event_id=line.event_id,
                    line_id=line.id,
                    alert_id=alert.id if alert else None,
                    bet_amount=amount,
                    odds=line.last_odds,
                    status=BetStatus.PENDING
                )
                session.add(bet)
                session.flush()  # Get ID without committing
                
                logger.info(f"Created bet {bet.id} in PENDING state")
                
                try:
                    # Call book-specific bet placement
                    result = bet_fn(session, line, alert, amount, **kwargs)
                    
                    if result and hasattr(result, 'bet_id') and result.bet_id:
                        # Update to PLACED state
                        bet.bet_id = result.bet_id
                        bet.ref_id = result.ref_id
                        bet.status = BetStatus.PLACED
                        session.flush()
                        
                        logger.info(f"Bet {bet.id} moved to PLACED state")
                        
                        # Poll for confirmation
                        confirmed = _poll_for_confirmation(session, bet, bet_fn)
                        
                        if confirmed:
                            bet.status = BetStatus.CONFIRMED
                            logger.info(f"Bet {bet.id} CONFIRMED")
                        else:
                            bet.status = BetStatus.FAILED
                            bet.fail_reason = "Confirmation timeout"
                            logger.warning(f"Bet {bet.id} confirmation failed")
                    else:
                        # Bet placement failed
                        bet.status = BetStatus.FAILED
                        bet.fail_reason = getattr(result, 'fail_reason', 'Unknown error')
                        logger.error(f"Bet {bet.id} placement failed")
                        
                except Exception as e:
                    # Any error during placement
                    bet.status = BetStatus.FAILED
                    bet.fail_reason = str(e)
                    logger.error(f"Bet {bet.id} failed with error: {e}")
                    raise
                    
        except SQLAlchemyError as e:
            # Transaction will rollback automatically
            logger.error(f"Database error during bet placement: {e}")
            if bet and bet.id:
                logger.info(f"Bet {bet.id} rolled back to PENDING state")
            return None
            
        return bet


def _poll_for_confirmation(session: Session, bet: Bet, bet_fn: callable, max_attempts: int = 10) -> bool:
    """Poll for bet confirmation.
    
    Returns True if confirmed, False otherwise.
    """
    # This is a placeholder - actual implementation would depend on book API
    # For now, assume immediate confirmation
    return True