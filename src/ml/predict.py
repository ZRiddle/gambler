import os

import numpy as np
import pandas as pd
from joblib import load

from src.db import Line, PodAlert, ALL_SPORTS
from src.utils import odds
from src.ml.core import logger
from src import global_config as conf

_MODEL_FILENAME = "src/ml/model_{}.joblib"
_BOOK_MODEL_FILENAMES = {
    5: 6,  # Map Nitro to BetWhale
    7: 3,  # Map SBetting to BetOnline
}
_MODEL_OBJECTS = {}


def get_model(book_id: int):
    global _MODEL_OBJECTS
    filename_id = _BOOK_MODEL_FILENAMES.get(book_id, book_id)

    if _MODEL_OBJECTS.get(filename_id) is None:
        filename = _MODEL_FILENAME.format(filename_id)
        logger.info(f"Loading model from {filename}")
        # If file is not found, return None
        if not os.path.exists(filename):
            logger.warning(f"Model file not found: {filename}, book_id: {book_id}")
            return None
        _MODEL_OBJECTS[filename_id] = load(filename)
        logger.info(f"Model Loaded.")
    return _MODEL_OBJECTS[filename_id]


def get_threshold(model=None, book_id: int = None):
    if not model:
        model = get_model(book_id)
    return model.steps[1][1].kwargs["threshold"]


def predict(line: Line, alert: PodAlert) -> tuple[float, float, bool]:
    """Predict the outcome of the alert."""
    model = get_model(line.book_id)
    if model is None:
        return 1, line.last_odds, True
    data = {
        "event_id": 0,
        "outcome_id": 0,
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
    bet_proba = odds.american_to_perc(line.last_odds)
    proba = model.predict(
        df, output_margin=True, base_margin=np.array([bet_proba])
    )[0]
    is_good_bet = proba - bet_proba > get_threshold(model)
    return proba, odds.perc_to_american(proba), is_good_bet


def predict_v2(line: Line, alert: PodAlert) -> tuple[float, float, bool]:
    """Predict using ML v2 pipeline.

    Only gates bets for sports in ML_V2_LIVE_SPORTS.
    For all other sports, returns pass-through (is_good_bet=True).

    Returns:
        (proba, pred_odds, is_good_bet) matching v1 signature.
    """
    sport_name = ALL_SPORTS[line.event.sport_id - 1] if line.event.sport_id <= len(ALL_SPORTS) else "Unknown"

    # Only gate bets for configured live sports
    if sport_name not in conf.ML_V2_LIVE_SPORTS:
        return 1.0, line.last_odds, True

    from src.ml.v2.pipeline import predict as v2_predict

    alert_data = {
        "sport_id": alert.sport_id,
        "league": alert.league or "",
        "time_to_game_seconds": alert.time_to_game_seconds or 0,
        "perc_change": alert.perc_change or 0.0,
        "game_start_timestamp": alert.game_start_timestamp or 0,
        "timestamp": int(alert.created_at.timestamp() * 1000) if alert.created_at else 0,
        "no_vig_price": alert.no_vig_price or 0,
        "bet_odds": line.last_odds,
        "bet_limit": alert.bet_limit or 0,
        "market": alert.market or "",
        "period": line.period or "",
        "outcome": alert.outcome or "",
        "points": alert.points or "0",
        "book_id": line.book_id,
        "event_name": alert.event_name or "",
    }

    try:
        result = v2_predict(alert_data)
        proba = result["prediction"]
        pred_odds = result["predicted_odds"]
        is_good = result["is_good_bet"]
        margin = result.get("margin", 0)
        logger.info(
            f"ML v2: {result['sport_model']} is_good={is_good} "
            f"margin={margin:.4f} pred_odds={pred_odds}"
        )
        return proba, pred_odds, is_good
    except Exception as e:
        logger.error(f"ML v2 prediction failed: {e}")
        return 1.0, line.last_odds, True


if __name__ == "__main__":
    from src.db import Event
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
