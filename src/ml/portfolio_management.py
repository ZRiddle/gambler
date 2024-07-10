import pandas as pd
import numpy as np

# american odds, ugh
def american_to_decimal(american_odds: pd.Series):
    # vectorized, should be equiv to src.utils.odds.american_to_perc
    fav_mask = american_odds < 0
    fav_odds = 1 + (100 / abs(american_odds))
    dog_mask = ~fav_mask
    dog_odds = 1 + (american_odds / 100)
    return fav_odds * fav_mask + dog_odds * dog_mask

def kelly_bet_fraction(bet_odds_american, no_vig_odds_american=None, p_win=None):
    # https://en.wikipedia.org/wiki/Kelly_criterion#Gambling_formula
    assert (no_vig_odds_american is not None) or (p_win is not None), "Must provide either no_vig_odds or p_win"
    assert (no_vig_odds_american is None) or (p_win is None), "Provide only one of no_vig_odds or p_win"

    if p_win is None:
        p_win = 1 / american_to_decimal(no_vig_odds_american) # probability of winning
    # b is proportion of bet gained with a win. Betting $10 on a 2:1 bet would yield $20
    b = american_to_decimal(bet_odds_american) - 1
    f_star = p_win - (1 - p_win) / b
    return np.maximum(f_star, 0)

def multi_kelly_bet(upcoming_df: pd.DataFrame, max_bet_fraction: float = 0.1):
    """
    Calculate bet allocations for multiple upcoming bets, placed at the same time.
    Use a sloppy approximation to the Kelly criterion for concurrent bets.

    upcoming_df: DataFrame with columns 'bet_odds', 'p_win'
    max_bet_fraction: Max fraction of bankroll to spend at once
    
    
    """
    if "p_win" in upcoming_df.columns:
        pure_kelly_bet = kelly_bet_fraction(upcoming_df['bet_odds'], p_win=upcoming_df['p_win'])
    else:
        pure_kelly_bet = kelly_bet_fraction(upcoming_df['bet_odds'], no_vig_odds_american=upcoming_df['no_vig_price'])
    n_bets = (pure_kelly_bet > 0).sum()
    if n_bets == 0:
        return pd.Series(0, index=upcoming_df.index)
    bet_amounts = pure_kelly_bet / n_bets
    # total amount to spend today must be <= max_bet_fraction
    if bet_amounts.sum() > max_bet_fraction:
        bet_amounts = bet_amounts * max_bet_fraction / bet_amounts.sum()
    
    return bet_amounts