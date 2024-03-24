
import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelBinarizer
from sklearn.linear_model import LogisticRegression

from src.db import *
from src.utils import odds

TARGET_COL = "is_winner"


def get_data() -> pd.DataFrame:
    """Get data."""
    with get_session() as session:
        bets = (
            session.query(Bet)
            .filter(
                Bet.is_winner.is_not(None),
                Bet.to_win > 0,
                Bet.odds < 300,
                Bet.alert_id.is_not(None),
                Bet.alert_id > 0,
            )
            .all()
        )
        data = []
        for bet in bets:
            data.append({
                "is_winner": bet.is_winner,  # Target col
                "sport": bet.event.sport.name,
                "league": bet.event.league,
                "time_to_game": bet.alert.time_to_game_seconds/60/60,
                "perc_change": bet.alert.perc_change,
                "period": bet.alert.period,
                "market": bet.alert.market,
                "no_vig_price": bet.alert.no_vig_price,
            })
    return pd.DataFrame(data)


def prep_data(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare data."""
    # One hot encode the categorical columns
    lb = [LabelBinarizer() for _ in range(2)]
    df = pd.concat([
        df,
        pd.DataFrame(lb[0].fit_transform(
            df["sport"]),
            columns=[f"sport_{m}" for m in lb[0].classes_],
            index=df.index,
        ),
        pd.DataFrame(lb[1].fit_transform(
            df["market"]),
            columns=[f"market_{m}" for m in lb[1].classes_],
            index=df.index,
        ),
    ], axis=1)
    df["period_1H"] = df["period"].apply(lambda x: 1 if x == "1H" else 0)
    df["implied_proba"] = df["no_vig_price"].apply(lambda x: np.log(odds.american_to_perc(x)))
    df.drop(["sport", "league", "period", "market", "no_vig_price"], axis=1, inplace=True)
    # Drop columns for convergence
    # df.drop(["market_MoneyLine", "sport_Soccer"], axis=1, inplace=True)
    return df


if __name__ == "__main__":
    df = prep_data(get_data())
    model = LogisticRegression(max_iter=3000, C=0.05)
    model.fit(df.drop([TARGET_COL], axis=1), df[TARGET_COL])
    print("Coef\tFeature")
    print("========================")
    df = pd.DataFrame({
        "coef": model.coef_[0],
        "feature": df.drop([TARGET_COL], axis=1).columns,
    })
    df = df.sort_values("coef", ascending=False)
    for i in range(len(df)):
        row = df.iloc[i]
        print(f"{row.coef:.4f}\t{row.feature}")
