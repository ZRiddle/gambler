
import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelBinarizer
from sklearn.linear_model import LogisticRegression

from src.db import *
from src import utils
from src.utils import odds

TARGET_COL = "y"


def get_data() -> pd.DataFrame:
    """Get data."""
    with get_session() as session:
        bets = (
            session.query(Bet)
            .join(PodAlert, PodAlert.id == Bet.alert_id)
            .filter(
                Bet.is_winner.is_not(None),
                Bet.to_win > 0,
                Bet.odds < 450,
                Bet.alert_id.is_not(None),
                Bet.alert_id > 0,
                PodAlert.bet_limit > 0,
            )
            .all()
        )
        data = []
        for bet in bets:
            data.append({
                "sport": bet.event.sport.name,
                "league": bet.event.league,
                "time_to_game": bet.alert.time_to_game_seconds/60/60,
                # "perc_change": bet.alert.perc_change,
                "period": bet.alert.period,
                "market": bet.alert.market,
                "bet_odds": bet.line.last_odds,
                "no_vig_price": bet.alert.no_vig_price,
                "book_id": bet.book_id,
                "bet_limit": bet.alert.bet_limit,
                "bet_amount": bet.bet_amount,
                "win_amount": bet.win_amount,
            })
    return pd.DataFrame(data)


def set_target_col(df: pd.DataFrame) -> pd.DataFrame:
    """Set target column."""
    df[TARGET_COL] = (df["win_amount"] >= df["bet_amount"] * 0.99).astype(int)
    return df.drop(["win_amount", "bet_amount"], axis=1)


def prep_data(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare data."""
    # One hot encode the categorical columns
    df["league"] = df["league"].apply(utils.clean_league_name)
    lb = [LabelBinarizer() for _ in range(2)]
    df = set_target_col(df)
    df = pd.concat([
        df,
        pd.DataFrame(lb[0].fit_transform(
            df["sport"]),
            columns=[f"sport_{m}" for m in lb[0].classes_],
            index=df.index,
        ),
    ], axis=1)
    df["market_spread"] = df["market"].apply(lambda x: 1 if x == "Spread" else 0)
    df["market_ml"] = df["market"].apply(lambda x: 1 if x == "MoneyLine" else 0)
    df["market_total"] = df["market"].apply(lambda x: 1 if x == "Total" else 0)
    df["period_game"] = df["period"].apply(lambda x: 1 if x in ["Reg", "Game"] else 0)
    df["period_1h"] = df["period"].apply(lambda x: 1 if x == "1H" else 0)
    df["implied_proba"] = df["no_vig_price"].apply(lambda x: odds.american_to_perc(x))
    df["log_implied_proba"] = df["no_vig_price"].apply(lambda x: np.log(odds.american_to_perc(x)))
    df["bet_proba"] = df["bet_odds"].apply(lambda x: odds.american_to_perc(x))
    df["log_bet_proba"] = df["bet_odds"].apply(lambda x: np.log(odds.american_to_perc(x)))
    # Map SBetting to BetOnline
    df["book_id"] = df["book_id"].apply(lambda x: 3 if x == 7 else x)
    # Map Nitro to BetWhale
    df["book_id"] = df["book_id"].apply(lambda x: 6 if x == 5 else x)
    # df.drop(["sport", "league", "period", "market", "no_vig_price"], axis=1, inplace=True)
    # Drop columns for convergence
    # df.drop(["market_MoneyLine", "sport_Soccer"], axis=1, inplace=True)
    return df


df = get_data()
df = prep_data(df)
df["bet_limit_grp"] = (df.bet_limit/500 + 0.5).astype(int)*500

grp = df.groupby("bet_limit_grp")[["y", "implied_proba", "bet_proba", "ct"]].sum()#.sort_values("ct", ascending=False).head(30)
grp["y"] = grp.y/grp.ct
grp["implied_proba"] = grp.implied_proba/grp.ct
grp["bet_proba"] = grp.bet_proba/grp.ct

grp["bet_lift"] = grp.y - grp.bet_proba
grp.loc[grp.ct > 5]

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
