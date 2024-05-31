
import pandas as pd

from src.db import *
from src.ml.predict import predict, get_threshold
from src.ml.train import DataPreprocessor, custom_objective_top_perc_bets
from src.ml.train import print_stats, print_bin_stats, get_target_col, TARGET_COL


def evaluate_model(last_n_days: int = 7):
    """Evaluate the model on recent data."""
    df = get_bet_and_preds(last_n_days)
    df[TARGET_COL] = get_target_col(df)
    print(f"Got {len(df)} bets.")
    print_stats(df.proba, df.proba, df, df, threshold=get_threshold(book_id=3))
    print_stats(df.proba, df.proba, df, df, True, threshold=get_threshold(book_id=3))
    print_bin_stats(df, df.proba)


def get_bet_and_preds(last_n_days: int = 7) -> pd.DataFrame:
    with get_session() as session:
        bets = (
            session.query(Bet)
            .join(PodAlert, PodAlert.id == Bet.alert_id)
            .filter(
                Bet.created_at > dt.datetime.utcnow() - dt.timedelta(days=last_n_days),
                Bet.is_winner.is_not(None),
                Bet.to_win > 0,
                Bet.alert_id.is_not(None),
                Bet.alert_id > 0,
                Bet.book_id.in_([3, 7]),
                PodAlert.bet_limit > 999,
            ).all()
        )
        data = []
        for bet in bets:
            proba, pred, is_good_bet = predict(bet.line, bet.alert)
            data.append({
                "event_id": bet.event_id,
                "outcome_id": bet.line.outcome_id,
                "sport": bet.event.sport.name,
                "league": bet.event.league,
                "time_to_game": bet.alert.time_to_game_seconds/60/60,
                "period": bet.line.period,
                "market": bet.line.market,
                "bet_odds": bet.line.last_odds,
                "no_vig_price": bet.alert.no_vig_price,
                "book_id": bet.book_id,
                "bet_limit": bet.alert.bet_limit,
                "bet_amount": bet.bet_amount,
                "win_amount": bet.win_amount,
                "proba": proba,
                "pred": pred,
                "is_good_bet": is_good_bet,
                "bet_proba": odds.american_to_perc(bet.line.last_odds),
                "implied_proba": odds.american_to_perc(bet.alert.no_vig_price),
            })
    return pd.DataFrame(data)


if __name__ == "__main__":
    import sys
    try:
        last_n_days = int(sys.argv[1])
    except IndexError:
        last_n_days = 7
    evaluate_model(last_n_days)
