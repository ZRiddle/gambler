from typing import Union, List

from tools.utils import odds

import pytest


@pytest.mark.parametrize(
    "amount, odds_american, expected",
    [
        (10, 100, 10),
        (10, 150, 15),
        (10, 200, 20),
        (10, -200, 5),
        (10, -150, 6.67),
        (10, -172, 5.81),
        (0.1, 183, 0.18),
    ],
)
def test_to_win(amount, odds_american, expected):
    assert odds.compute_win_amount(amount, odds_american) == expected


@pytest.mark.parametrize("input_odds, expected", [
    ([2.0, 2.0], [100, 100]),  # Even odds in decimal format
    ([150, -150], [150, -150]),  # Mixed American odds
    ([1.5, 3.0], [-200, 200]),  # Decimal odds converting to American
    ([-110, -115], [102, -102]),  # American odds
])
def test_compute_no_vig_odds(input_odds: List[Union[float, int]], expected: List[int]):
    assert odds.compute_no_vig_odds(input_odds) == expected


@pytest.mark.parametrize("input_odds", [
    ([2.0, -150]),  # Mixing decimal and American odds should raise an error
    ([0, 100]),  # Invalid decimal odds
    ([-50, 200]),  # Invalid American odds
])
def test_compute_no_vig_odds_errors(input_odds: List[Union[float, int]]):
    with pytest.raises(ValueError):
        odds.compute_no_vig_odds(input_odds)


@pytest.mark.parametrize("input_odds, expected", [
    ([2.0, 3.0, 6.0], [100, 200, 500]),  # Decimal odds for three events
    ([-154, 380, 295], [-131, 413, 322]),  # American odds for three events
])
def test_compute_no_vig_odds_three_inputs(input_odds: List[Union[float, int]], expected: List[int]):
    assert odds.compute_no_vig_odds(input_odds) == expected
