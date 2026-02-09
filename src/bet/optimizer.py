"""
Kelly Criterion Bet Sizing Optimizer

Implements fractional Kelly betting for optimal bankroll growth while managing risk.
"""

import numpy as np
from typing import Optional, Tuple
from dataclasses import dataclass

from src.utils import odds as odds_utils
from src.utils.gm_logging import setup_logging
from src.global_config import config

logger = setup_logging(__name__)


@dataclass
class KellyBet:
    """Result of Kelly Criterion calculation."""
    recommended_bet: float
    kelly_fraction: float
    edge: float
    win_probability: float
    confidence: float
    
    @property
    def has_edge(self) -> bool:
        """Check if bet has positive expected value."""
        return self.edge > 0 and self.kelly_fraction > 0


class BetAmountOptimizer:
    """Optimizes bet amounts using Kelly Criterion and other constraints."""
    
    def __init__(self, 
                 bankroll: float,
                 kelly_fraction: float = 0.10,  # Very conservative 1/10th Kelly for small bankroll
                 min_edge: float = 0.03,  # 3% minimum edge - be more selective
                 max_bet_pct: float = 0.03):  # Max 3% of bankroll ($30 on $1000)
        """
        Initialize optimizer.
        
        Args:
            bankroll: Total bankroll available
            kelly_fraction: Fraction of Kelly to use (0.25 = quarter Kelly)
            min_edge: Minimum edge required to bet
            max_bet_pct: Maximum percentage of bankroll to bet
        """
        self.bankroll = bankroll
        self.kelly_fraction = kelly_fraction
        self.min_edge = min_edge
        self.max_bet_pct = max_bet_pct
        
        # Load config limits
        self.global_max_bet = config.get("bet_config.global_max_bet", 100)
        self.default_bet = config.get("bet_config.default_bet_amount", 5)
    
    def calculate_kelly_bet(self,
                          win_prob: float,
                          odds: int,
                          confidence: float = 1.0,
                          sport: Optional[str] = None,
                          book_limit: Optional[float] = None) -> KellyBet:
        """
        Calculate optimal bet size using Kelly Criterion.
        
        Args:
            win_prob: Model's win probability (0-1)
            odds: American odds offered
            confidence: Confidence in the model's prediction (0-1)
            sport: Sport name for multipliers
            book_limit: Book's maximum bet limit
            
        Returns:
            KellyBet object with recommendation
        """
        # Convert American odds to decimal
        if odds > 0:
            decimal_odds = (odds / 100) + 1
        else:
            decimal_odds = (100 / abs(odds)) + 1
        
        # Calculate edge
        implied_prob = odds_utils.american_to_perc(odds) / 100
        edge = win_prob - implied_prob
        
        # No bet if no edge or below minimum
        if edge <= self.min_edge:
            return KellyBet(
                recommended_bet=0,
                kelly_fraction=0,
                edge=edge,
                win_probability=win_prob,
                confidence=confidence
            )
        
        # Kelly formula: f = (p * b - q) / b
        # where p = win_prob, q = 1-p, b = decimal_odds - 1
        b = decimal_odds - 1
        q = 1 - win_prob
        
        kelly_full = (win_prob * b - q) / b
        
        # Apply fractional Kelly and confidence adjustment
        kelly_adjusted = kelly_full * self.kelly_fraction * confidence
        
        # Calculate base bet amount
        base_bet = self.bankroll * kelly_adjusted
        
        # Apply constraints
        recommended_bet = self._apply_constraints(
            base_bet, sport, book_limit
        )
        
        return KellyBet(
            recommended_bet=recommended_bet,
            kelly_fraction=kelly_adjusted,
            edge=edge,
            win_probability=win_prob,
            confidence=confidence
        )
    
    def _apply_constraints(self,
                         base_bet: float,
                         sport: Optional[str] = None,
                         book_limit: Optional[float] = None) -> float:
        """Apply various constraints to the bet amount."""
        bet = base_bet
        
        # Maximum percentage of bankroll
        max_bankroll_bet = self.bankroll * self.max_bet_pct
        bet = min(bet, max_bankroll_bet)
        
        # Global maximum bet
        bet = min(bet, self.global_max_bet)
        
        # Book limit
        if book_limit:
            bet = min(bet, book_limit)
        
        # Sport multiplier
        if sport:
            sport_config = config.get(f"sports.{sport.lower()}", {})
            multiplier = sport_config.get("multiplier", 1.0)
            bet *= multiplier
        
        # Minimum bet (can't bet less than minimum)
        if bet < self.default_bet:
            bet = 0  # Don't bet if below minimum
        
        # Round to nearest dollar
        bet = round(bet)
        
        return bet
    
    def get_bet_size_for_alert(self,
                             line,
                             alert,
                             model_prob: float,
                             model_confidence: float = 1.0) -> Tuple[float, KellyBet]:
        """
        Get bet size for a specific alert using all available information.
        
        Args:
            line: Line object with odds and limits
            alert: PodAlert with additional info
            model_prob: Model's win probability
            model_confidence: Confidence in model prediction
            
        Returns:
            Tuple of (bet_amount, KellyBet object)
        """
        # Get sport info
        sport = None
        if hasattr(line, 'event') and hasattr(line.event, 'sport'):
            sport = line.event.sport.name
        
        # Get book limit
        book_limit = None
        if hasattr(alert, 'bet_limit'):
            book_limit = alert.bet_limit
        elif hasattr(line, 'book') and hasattr(line.book, 'bet_limit'):
            book_limit = line.book.bet_limit
        
        # Calculate Kelly bet
        kelly_bet = self.calculate_kelly_bet(
            win_prob=model_prob,
            odds=line.last_odds,
            confidence=model_confidence,
            sport=sport,
            book_limit=book_limit
        )
        
        # Apply good league multiplier if applicable
        if sport and kelly_bet.recommended_bet > 0:
            sport_config = config.get(f"sports.{sport.lower()}", {})
            good_leagues = sport_config.get("good_leagues", [])
            
            if hasattr(line.event, 'league') and line.event.league in good_leagues:
                good_league_mult = config.get("bet_config.good_league_multiplier", 1.0)
                kelly_bet.recommended_bet *= good_league_mult
                kelly_bet.recommended_bet = round(kelly_bet.recommended_bet)
        
        return kelly_bet.recommended_bet, kelly_bet
    
    def update_bankroll(self, new_bankroll: float):
        """Update the bankroll after wins/losses."""
        self.bankroll = new_bankroll
        logger.info(f"Updated bankroll to ${new_bankroll:,.2f}")
    
    def get_current_parameters(self) -> dict:
        """Get current optimizer parameters."""
        return {
            "bankroll": self.bankroll,
            "kelly_fraction": self.kelly_fraction,
            "min_edge": self.min_edge,
            "max_bet_pct": self.max_bet_pct,
            "global_max_bet": self.global_max_bet
        }


# Global optimizer instance
_optimizer = None


def get_optimizer(bankroll: Optional[float] = None) -> BetAmountOptimizer:
    """Get or create the global optimizer instance."""
    global _optimizer
    
    if _optimizer is None or bankroll is not None:
        if bankroll is None:
            # Try to load bankroll from config or use default
            bankroll = config.get("bet_config.bankroll", 10000)
        
        _optimizer = BetAmountOptimizer(bankroll)
        logger.info(f"Initialized bet optimizer with bankroll ${bankroll:,.2f}")
    
    return _optimizer


def calculate_optimal_bet(win_prob: float,
                        odds: int,
                        bankroll: Optional[float] = None,
                        **kwargs) -> Tuple[float, KellyBet]:
    """
    Convenience function to calculate optimal bet.
    
    Args:
        win_prob: Model's win probability
        odds: American odds
        bankroll: Optional bankroll override
        **kwargs: Additional arguments for calculate_kelly_bet
        
    Returns:
        Tuple of (bet_amount, KellyBet object)
    """
    optimizer = get_optimizer(bankroll)
    kelly_bet = optimizer.calculate_kelly_bet(win_prob, odds, **kwargs)
    return kelly_bet.recommended_bet, kelly_bet


if __name__ == "__main__":
    # Test the optimizer
    optimizer = BetAmountOptimizer(bankroll=10000)
    
    # Test case 1: Good bet with edge
    print("\nTest 1: Good bet with 55% win prob at -110 odds")
    kelly = optimizer.calculate_kelly_bet(
        win_prob=0.55,
        odds=-110,
        confidence=0.9,
        sport="baseball"
    )
    print(f"Recommended bet: ${kelly.recommended_bet}")
    print(f"Edge: {kelly.edge:.2%}")
    print(f"Kelly fraction: {kelly.kelly_fraction:.3f}")
    
    # Test case 2: No edge
    print("\nTest 2: No edge - 50% win prob at -110 odds")
    kelly = optimizer.calculate_kelly_bet(
        win_prob=0.50,
        odds=-110
    )
    print(f"Recommended bet: ${kelly.recommended_bet}")
    print(f"Edge: {kelly.edge:.2%}")
    
    # Test case 3: High confidence play
    print("\nTest 3: High edge - 60% win prob at +100 odds")
    kelly = optimizer.calculate_kelly_bet(
        win_prob=0.60,
        odds=100,
        confidence=0.95,
        sport="mma"
    )
    print(f"Recommended bet: ${kelly.recommended_bet}")
    print(f"Edge: {kelly.edge:.2%}")
    print(f"Kelly fraction: {kelly.kelly_fraction:.3f}")