
import pandas as pd
from joblib import load

from tools.db import Line, PodAlert, ALL_SPORTS
from tools.utils import odds
from tools.ml.core import logger

_MODEL_FILENAME = 'tools/ml/model.joblib'
_MODEL_OBJECT = None


def get_model():
    global _MODEL_OBJECT
    if _MODEL_OBJECT is None:
        logger.info(f"Loading model from {_MODEL_FILENAME}")
        _MODEL_OBJECT = load(_MODEL_FILENAME)
        logger.info(f"Model Loaded.")
    return _MODEL_OBJECT


def predict(line: Line, alert: PodAlert) -> tuple[float, float]:
    """Predict the outcome of the alert."""
    model = get_model()
    data = {
        "sport": [ALL_SPORTS[line.event.sport_id-1]],
        "league": [line.event.league],
        "time_to_game": [alert.time_to_game_seconds/60/60],
        "period": [line.period],
        "market": [line.market],
        "bet_odds": [line.last_odds],
        "no_vig_price": [alert.no_vig_price],
        "book_id": [line.book_id],
        "bet_limit": [alert.bet_limit],
    }
    # Create a DataFrame
    df = pd.DataFrame(data)
    proba = model.predict_proba(df)[0, 1]
    return proba, odds.perc_to_american(proba)


if __name__ == "__main__":
    from tools.db import Event
    event = Event(
        sport_id=1,
        league="NHL",
    )
    # Test the predict function
    line = Line(
        event_id=1,
        period="Game",
        market='spread',
        last_odds=100,
        book_id=1,
    )
    alert = PodAlert(
        time_to_game_seconds=60*60,
        no_vig_price=105,
        bet_limit=1000,
    )
    line.event = event
    logger.info(predict(line, alert))
