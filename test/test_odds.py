from src.utils import odds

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

