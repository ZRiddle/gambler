
import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelBinarizer
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline
from joblib import dump
import xgboost as xgb

from tools.db import *
from tools.utils import odds


TRAIN_PERC = 0.70
TARGET_COL = "y"
DROP_COLS = [
    "event_id",
    "outcome_id",
    "sport",
    "league",
    "country",
    "period",
    "market",
    "win_amount",
    "bet_amount",
    "no_vig_price",
    "bet_odds",
]


def get_data() -> pd.DataFrame:
    """Get data."""
    with get_session() as session:
        bets = (
            session.query(Bet)
            .join(PodAlert, PodAlert.id == Bet.alert_id)
            .filter(
                Bet.event_id,
                Bet.is_winner.is_not(None),
                Bet.to_win > 0,
                Bet.odds <= 500,
                Bet.alert_id.is_not(None),
                Bet.alert_id > 0,
                PodAlert.bet_limit > 0,
            )
            .all()
        )
        data = []
        for bet in bets:
            data.append({
                "event_id": bet.event_id,
                "outcome_id": bet.line.outcome_id,
                "sport": bet.event.sport.name,
                "league": bet.event.league,
                "time_to_game": bet.alert.time_to_game_seconds/60/60,
                # "perc_change": bet.alert.perc_change,
                "period": bet.line.period,
                "market": bet.line.market,
                "bet_odds": bet.line.last_odds,
                "no_vig_price": bet.alert.no_vig_price,
                "book_id": bet.book_id,
                "bet_limit": bet.alert.bet_limit,
                "bet_amount": bet.bet_amount,
                "win_amount": bet.win_amount,
            })
    return pd.DataFrame(data)


def pseudo_r2(y_true, y_pred, y_base=None):
    if y_base is None:
        y_base = y_true.mean()
    return 1 - np.sum((y_true - y_pred)**2) / np.sum((y_true - y_base)**2)


def get_target_col(df: pd.DataFrame) -> pd.DataFrame:
    """Set target column."""
    # Basically, if we didn't lose money, then it's a win, so partial win, push, or win.
    return (df["win_amount"] >= df["bet_amount"] * 0.97).astype(int)


def prep_data(
    df: pd.DataFrame,
    num_leagues: int = 20,
    num_countries: int = 20,
) -> pd.DataFrame:
    """Prepare data."""
    df = _dedup_data(df)

    # Get country from league (usually the first word)
    df["country"] = df["league"].apply(
        lambda x: x.replace("1 ", "").replace("1st ", "").replace("A ", "").replace("2 ", "").strip().split(" ")[0]
    )
    top_countries = df["country"].value_counts().head(num_countries).index
    df["country"] = df["country"].apply(lambda x: x if x in top_countries else "Other")
    # Get the top N leagues, Set other leagues to "Other"
    top_leagues = df["league"].value_counts().head(num_leagues).index
    df["league"] = df["league"].apply(lambda x: x if x in top_leagues else "Other")

    # One hot encode the categorical columns
    lb = [LabelBinarizer() for _ in range(3)]
    df = pd.concat([
        df,
        pd.DataFrame(
            lb[0].fit_transform(df["sport"]),
            columns=[f"sport_{m}" for m in lb[0].classes_],
            index=df.index,
        ),
        pd.DataFrame(
            lb[1].fit_transform(df["league"]),
            columns=[f"league_{m}".replace(" ", "_") for m in lb[1].classes_],
            index=df.index,
        ),
        pd.DataFrame(
            lb[2].fit_transform(df["country"]),
            columns=[f"country_{m}".replace(" ", "_") for m in lb[2].classes_],
            index=df.index,
        ),
    ], axis=1)
    df["market_spread"] = df["market"].apply(lambda x: 1 if x in ["Spread", "Set Spread"] else 0)
    df["market_ml"] = df["market"].apply(lambda x: 1 if x == "MoneyLine" else 0)
    df["market_total"] = df["market"].apply(lambda x: 1 if x == "Total" else 0)
    df["period_game"] = df["period"].apply(lambda x: 1 if x in ["Reg", "Game"] else 0)
    df["period_1h"] = df["period"].apply(lambda x: 1 if x == "1H" else 0)
    df["implied_proba"] = df["no_vig_price"].apply(lambda x: odds.american_to_perc(x))
    # df["log_implied_proba"] = df["no_vig_price"].apply(lambda x: np.log(odds.american_to_perc(x)))
    df["bet_proba"] = df["bet_odds"].apply(lambda x: odds.american_to_perc(x))
    # df["log_bet_proba"] = df["bet_odds"].apply(lambda x: np.log(odds.american_to_perc(x)))
    df["prob_lift"] = (df["bet_proba"] - df["implied_proba"]) / df["implied_proba"]

    # Map SBetting to BetOnline
    df["book_id"] = df["book_id"].apply(lambda x: 3 if x == 7 else x)
    # Map Nitro to BetWhale
    df["book_id"] = df["book_id"].apply(lambda x: 6 if x == 5 else x)
    # df.drop(["sport", "league", "period", "market", "no_vig_price"], axis=1, inplace=True)
    # Drop columns for convergence
    # df.drop(["market_MoneyLine", "sport_Soccer"], axis=1, inplace=True)
    return df


def _dedup_data(df: pd.DataFrame) -> pd.DataFrame:
    """Dedup data on event_id, book_id, outcome_id, market, period, last_odds."""
    df_len = len(df)
    df = df.sort_values("bet_amount", ascending=False)
    df = df.drop_duplicates(
        subset=["event_id", "book_id", "outcome_id", "market", "period", "last_odds"],
        keep="first",
    )
    print(f"Deduped {df_len - len(df)} of {df_len} rows.")
    return df


class DataPreprocessor(BaseEstimator, TransformerMixin):
    def __init__(self, num_leagues=20, num_countries=20):
        self.num_leagues = num_leagues
        self.num_countries = num_countries
        self.lb = [LabelBinarizer() for _ in range(3)]

    def fit(self, X, y=None):
        # Fit the LabelBinarizer objects
        X = self._clean_country(X)
        X = self._clean_league(X)
        self.lb[0].fit(X["sport"])
        self.lb[1].fit(X["league"])
        self.lb[2].fit(X["country"])
        return self

    def _clean_country(self, X):
        X["country"] = X["league"].apply(
            lambda x: x.replace("1 ", "").replace("1st ", "").replace("A ", "").replace("2 ", "").strip().split(" ")[0]
        )
        top_countries = X["country"].value_counts().head(self.num_countries).index
        X["country"] = X["country"].apply(lambda x: x if x in top_countries else "Other")
        return X

    def _clean_league(self, X):
        # Get the top N leagues, Set other leagues to "Other"
        top_leagues = X["league"].value_counts().head(self.num_leagues).index
        X["league"] = X["league"].apply(lambda x: x if x in top_leagues else "Other")
        return X

    def transform(self, X):
        # The body of your prep_data function goes here
        # Make sure to replace df with X
        # Return the transformed DataFrame
        X = self._clean_country(X)
        X = self._clean_league(X)

        # One hot encode the categorical columns
        X = pd.concat(
            [
                X,
                pd.DataFrame(
                    self.lb[0].transform(X["sport"]),
                    columns=[f"sport_{m}" for m in self.lb[0].classes_],
                    index=X.index,
                ),
                pd.DataFrame(
                    self.lb[1].transform(X["league"]),
                    columns=[f"league_{m}".replace(" ", "_") for m in self.lb[1].classes_],
                    index=X.index,
                ),
                pd.DataFrame(
                    self.lb[2].transform(X["country"]),
                    columns=[f"country_{m}".replace(" ", "_") for m in self.lb[2].classes_],
                    index=X.index,
                ),
            ], axis=1
        )
        X["market_spread"] = X["market"].apply(lambda x: 1 if x in ["Spread", "Set Spread"] else 0)
        X["market_ml"] = X["market"].apply(lambda x: 1 if x == "MoneyLine" else 0)
        X["market_total"] = X["market"].apply(lambda x: 1 if x == "Total" else 0)
        X["period_game"] = X["period"].apply(lambda x: 1 if x in ["Reg", "Game"] else 0)
        X["period_1h"] = X["period"].apply(lambda x: 1 if x == "1H" else 0)
        X["implied_proba"] = X["no_vig_price"].apply(lambda x: odds.american_to_perc(x))
        # X["log_implied_proba"] = X["no_vig_price"].apply(lambda x: np.log(odds.american_to_perc(x)))
        X["bet_proba"] = X["bet_odds"].apply(lambda x: odds.american_to_perc(x))
        # X["log_bet_proba"] = X["bet_odds"].apply(lambda x: np.log(odds.american_to_perc(x)))
        X["prob_lift"] = (X["bet_proba"] - X["implied_proba"]) / X["implied_proba"]

        # Map SBetting to BetOnline
        X["book_id"] = X["book_id"].apply(lambda x: 3 if x == 7 else x)
        # Map Nitro to BetWhale
        X["book_id"] = X["book_id"].apply(lambda x: 6 if x == 5 else x)

        return X.drop(DROP_COLS, axis=1, errors='ignore')


def print_stats(preds_train, preds_test, train_df, test_df, true_roi=False):
    num = "y"
    dem = "bet_proba"
    if true_roi:
        num = "win_amount"
        dem = "bet_amount"
    train_mask_bet = preds_train > train_df.bet_proba
    train_roi = (train_df[num].sum() / train_df[dem].sum()) - 1
    train_roi_delta = (train_df[train_mask_bet][num].sum() / train_df[train_mask_bet][dem].sum()) - 1
    train_roi_neg_delta = (train_df[~train_mask_bet][num].sum() / train_df[~train_mask_bet][dem].sum()) - 1
    train_roi_lift = train_roi_delta / train_roi * 100 - 100

    test_mask_bet = preds_test > test_df.bet_proba
    test_roi = (test_df[num].sum() / test_df[dem].sum()) - 1
    test_roi_delta = (test_df[test_mask_bet][num].sum() / test_df[test_mask_bet][dem].sum()) - 1
    test_roi_neg_delta = (test_df[~test_mask_bet][num].sum() / test_df[~test_mask_bet][dem].sum()) - 1
    test_roi_lift = test_roi_delta / test_roi * 100 - 100

    print("y_true\tR2\t%Bets\t Lift\tROI\tModel\t~Model")
    print(
        f"{train_df[TARGET_COL].mean():.4f}\t"
        f"{pseudo_r2(train_df[TARGET_COL], preds_train, train_df['implied_proba'])*100:.2f}%\t"
        # f"{preds_train.mean():.6f}\t"
        # f"{train_df.implied_proba.mean():.6f}\t"
        # f"{train_df.bet_proba.mean():.6f}\t"
        f"{train_mask_bet.mean()*100:.2f}%\t"
        f"{train_roi_lift:5.1f}% \t"
        f"{train_roi*100:.2f}%\t"
        f"{train_roi_delta*100:.2f}%\t"
        f"{train_roi_neg_delta*100:.2f}%\t"
    )
    print(
        f"{test_df[TARGET_COL].mean():.4f}\t"
        f"{pseudo_r2(test_df[TARGET_COL], preds_test, test_df['implied_proba'])*100:.2f}%\t"
        # f"{preds_test.mean():.6f}\t"
        # f"{test_df.implied_proba.mean():.6f}\t"
        # f"{test_df.bet_proba.mean():.6f}\t"
        f"{test_mask_bet.mean()*100:.2f}%\t"
        f"{test_roi_lift:5.1f}% \t"
        f"{test_roi*100:.2f}%\t"
        f"{test_roi_delta*100:.2f}%\t"
        f"{test_roi_neg_delta*100:.2f}%\t"
    )


def print_bin_stats(df, preds, n_bins:int = 5, title: str = ""):
    dft = df.copy()
    dft["pred"] = preds
    dft["delta"] = dft["pred"] - dft["bet_proba"]
    dft = dft.sort_values("delta", ascending=False)
    decile_len = len(dft) // n_bins
    print(title)
    print("Decile\tBet\tY\t Lift\tReal ROI   Profit\t%Model")
    for i in range(n_bins):
        lower = i * decile_len
        upper = (i + 1) * decile_len
        roi = (dft.iloc[lower:upper].win_amount.sum() / dft.iloc[lower:upper].bet_amount.sum() - 1)
        profit = dft.iloc[lower:upper].win_amount.sum() - dft.iloc[lower:upper].bet_amount.sum()
        print(
            f"{i + 1}\t"
            f"{dft.iloc[lower:upper].bet_proba.mean():.4f}\t"
            f"{dft.iloc[lower:upper].y.mean():.4f}\t"
            f"{(dft.iloc[lower:upper].y.mean() / dft.iloc[lower:upper].bet_proba.mean() - 1) * 100:5.2f}%\t"
            f"{roi * 100:5.2f}%\t  "
            f"${profit:6,.0f}\t"
            f"{(dft.iloc[lower:upper].delta > 0).mean()*100:.2f}%\t"
        )


def main():
    df_raw = get_data()
    df_raw[TARGET_COL] = get_target_col(df_raw)
    df = prep_data(df_raw)

    event_ids = df.event_id.unique()

    is_balanced = False
    i = 0
    while not is_balanced:
        i+= 1
        print(f"Attempt {i}")
        # split train test by event_id
        np.random.shuffle(event_ids)
        train_event_ids = event_ids[:int(len(event_ids)*TRAIN_PERC)]
        test_event_ids = event_ids[int(len(event_ids)*TRAIN_PERC):]

        train_df = df[df.event_id.isin(train_event_ids)]
        test_df = df[df.event_id.isin(test_event_ids)]
        train_roi = ((train_df.y.sum() / train_df.bet_proba.sum()) - 1)*100
        test_roi = ((test_df.y.sum() / test_df.bet_proba.sum()) - 1)*100
        print(f"Train: {len(train_df)}, {train_df.y.mean():.4f}, {train_roi:.2f}%, {train_df.bet_amount.mean():.0f}")
        print(f"Test : {len(test_df)}, {test_df.y.mean():.4f}, {test_roi:.2f}%, {test_df.bet_amount.mean():.0f}")

        if train_roi > 0 and test_roi > 0 and max(train_roi, test_roi) / min(train_roi, test_roi) - 1 <= 0.15:
            is_balanced = True

    eval_set = [
        (train_df.drop(DROP_COLS+[TARGET_COL], axis=1), train_df[TARGET_COL]),
        (test_df.drop(DROP_COLS+[TARGET_COL], axis=1), test_df[TARGET_COL]),
    ]

    # TODO - implement some hyper-param tuning.
    model = xgb.XGBClassifier(
        n_estimators=200,
        max_depth=2,
        early_stopping_rounds=8,
        colsample_bytree=0.9,
        learning_rate=0.007,
        reg_lambda=33,
        reg_alpha=50,
        min_split_loss=.1,
    )
    model = model.fit(
        train_df.drop(DROP_COLS+[TARGET_COL], axis=1),
        train_df[TARGET_COL],
        eval_set=eval_set,
        verbose=False,
    )

    print(f"\n{model.best_iteration=}")

    preds_train = model.predict_proba(train_df.drop(DROP_COLS+[TARGET_COL], axis=1))[:, 1]
    preds_test = model.predict_proba(test_df.drop(DROP_COLS+[TARGET_COL], axis=1))[:, 1]

    print()
    print_stats(preds_train, preds_test, train_df, test_df)

    # print()
    # print_stats(preds_train, preds_test, train_df, test_df, true_roi=True)

    print()
    print_bin_stats(train_df, preds_train, n_bins=5, title="Train")
    print()
    print_bin_stats(test_df, preds_test, n_bins=5, title="Test")

    # Estimated savings from model
    mask = preds_test > test_df["bet_proba"]
    loss = (test_df[~mask]["win_amount"] - test_df[~mask]["bet_amount"]).sum()
    loss_norm = loss / (1-TRAIN_PERC)
    print(f"\nEstimated Savings from model ${-loss_norm:,.0f}")

    # Feature importance
    feat_imp = pd.DataFrame({
        "feature": model.feature_names_in_,
        "importance": model.feature_importances_,
    })
    feat_imp = feat_imp.sort_values("importance", ascending=False)
    feat_imp[feat_imp.importance > 0]

    best_params = model.get_params()
    best_params["n_estimators"] = model.best_iteration + 1
    best_params["early_stopping_rounds"] = None


    pipeline = Pipeline([
        ('preprocessor', DataPreprocessor()),
        ('classifier', xgb.XGBClassifier(**best_params))
    ])

    pipeline.fit(df_raw.drop([TARGET_COL], axis=1), df_raw[TARGET_COL])

    dump(pipeline, 'tools/ml/model.joblib')
    print(f"Model saved to model.joblib")


# Group analysis
# df["bet_limit_grp"] = (df.bet_limit/500 + 0.5).astype(int)*500
# df.loc[df.bet_limit_grp > 10000, "bet_limit_grp"] = 10000
#
# df["ct"] = 1
#
# GROUP_BY = "country" # "bet_limit_grp"
#
# grp = df.groupby(GROUP_BY)[["y", "implied_proba", "bet_proba", "ct"]].sum()#.sort_values("ct", ascending=False).head(30)
# grp["y"] = grp.y/grp.ct
# grp["implied_proba"] = grp.implied_proba/grp.ct
# grp["bet_proba"] = grp.bet_proba/grp.ct
#
# grp["bet_lift"] = grp.y - grp.bet_proba
# grp.sort_values("ct", ascending=False)


if __name__ == "__main__":
    main()
