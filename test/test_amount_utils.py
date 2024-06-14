
import pytest
from src.utils import amounts


@pytest.mark.parametrize(
    "amount,result",
    [
        (1.0, 1.0),
        (3.3, 3.3),
        (7.1, 5.0),
        (10.0, 10.0),
        (11.1, 10.0),
        (54, 50.0),
        (77.7, 75.0),
        (101.0, 100.0),
        (124.99, 100.0),
        (125.0, 125.0),
        (200.0, 200.0),
        (225.0, 200.0),
        (277.0, 250.0),
        (888.0, 850.0),
        (1888.0, 1800.0),

    ]
)
def test_get_bet_amount(amount, result):
    assert amounts.round_amount(amount) == result

