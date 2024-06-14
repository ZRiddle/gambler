import pandas as pd
from src.ml.train import _dedup_data


def test_dedup_data():
    """Test _dedup_data fcn."""
    df = pd.DataFrame({
        "event_id": [1, 1, 1, 2, 2, 2, 3, 3, 3],
        "book_id": [1, 1, 2, 1, 2, 2, 1, 2, 2],
        "outcome_id": [1, 1, 1, 1, 1, 1, 1, 1, 1],
        "market": ["ML", "ML", "ML", "ML", "ML", "ML", "ML", "ML", "ML"],
        "period": ["Game", "Game", "Game", "Game", "Game", "Game", "Game", "Game", "Game"],
        "last_odds": [100, 100, 100, 100, 100, 100, 100, 100, 100],
        "bet_odds": [100, 100, 100, 100, 100, 100, 100, 100, 100],
        "bet_amount": [100, 200, 300, 400, 500, 600, 700, 800, 900],
    })
    df = _dedup_data(df)
    assert len(df) == 6
