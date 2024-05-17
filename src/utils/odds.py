"""Utils for odds."""
from typing import Union, List


def guess_odds_type_to_american(odds: Union[str, int, float]) -> int:
    """Guess the type of odds and convert to american."""
    if isinstance(odds, str) and odds.lower() in ["even", "evens", "pk", "pick'em"]:
        return 100
    if isinstance(odds, int):
        return odds
    if isinstance(odds, float) or "." in odds:
        return decimal_to_american(float(odds))
    if "/" in odds:
        return fractional_to_american(odds)
    if -99 < int(odds) < 99:
        return decimal_to_american(float(odds))
    return int(odds)


def fractional_to_american(odds: str) -> int:
    num, dem = [int(x) for x in odds.split("/")]
    if num == 0 or dem == 0:
        return 0
    if num >= dem:
        return int(num * 100 / dem)
    return int(dem * -100 / num)


def american_to_perc(american_odds: int) -> float:
    """Convert american odds to a percentage"""
    if american_odds < 0:
        return american_odds / (american_odds - 100)
    return 100 / (100 + american_odds)


def perc_to_american(perc: float) -> int:
    """Convert a percentage to american odds."""
    if perc > 0.50123:
        return int(100 / (1 - 1/perc) - 0.5)  # -.5 for rounding
    return int(100 / perc - 100 + 0.5)


def decimal_to_american(decimal_odds: float) -> int:
    if decimal_odds <= 1:
        return 0
    if decimal_odds < 2:
        return int(-100 / (decimal_odds - 1))
    return int((decimal_odds - 1) * 100)


def compute_match_bet(odds1: int, odds2: int) -> float:
    perc1 = american_to_perc(odds1)
    perc2 = american_to_perc(odds2)
    return 1 / (perc1 + perc2) - 1


def compute_ev_profit(current_odds: int, expected_odds: int) -> float:
    """Compute the expected value of a bet."""
    perc1 = american_to_perc(current_odds)
    perc2 = american_to_perc(expected_odds)
    return perc2 / perc1 - 1


def compute_win_amount(amount: float, odds: int) -> float:
    """Compute the win amount."""
    if odds < 0:
        return round(amount / abs(odds) * 100, 2)
    return int(amount * odds) / 100


def compute_bet_amount(win_amount: float, odds: int) -> float:
    """Compute bet amount given a desired win amount."""
    if odds < 0:
        return round(win_amount * abs(odds) / 100, 2)
    return int(win_amount * 100 * 100 / odds) / 100 + 0.01


def compute_no_vig_odds(odds_list: List[Union[float, int]]) -> List[int]:
    """Compute the no-vig odds.

    Convert inputs to probabilities and add them up.
    Then divide each probability by the sum and convert back to american odds.
    """
    if all(1 < x < 100 for x in odds_list):
        # Odds are decimal
        probs = [1 / x for x in odds_list]
    elif all(x <= -100 or x>= 100 for x in odds_list):
        # Odds are american
        probs = [american_to_perc(x) for x in odds_list]
    else:
        raise ValueError(f"Odds must be either all decimal or all american, got {odds_list}")

    probs_sum = sum(probs)
    no_vig_probs = [prob / probs_sum for prob in probs]
    return [perc_to_american(prob) for prob in no_vig_probs]


def compute_no_vig_odds_additive(odds_list: List[Union[float, int]]) -> List[int]:
    """Compute the no-vig odds with additive method.

    Divide vig equally among all odds.
    p_i = r_i - ((sum(r) - 1) / n)
    """
    if all(1 < x < 100 for x in odds_list):
        # Odds are decimal
        probs = [1 / x for x in odds_list]
    elif all(x <= -100 or x>= 100 for x in odds_list):
        # Odds are american
        probs = [american_to_perc(x) for x in odds_list]
    else:
        raise ValueError(f"Odds must be either all decimal or all american, got {odds_list}")

    delta = (sum(probs) - 1) / len(probs)
    no_vig_probs = [prob - delta for prob in probs]
    return [perc_to_american(prob) for prob in no_vig_probs]