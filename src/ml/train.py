import functools
import itertools
from typing import Tuple, Optional

import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelBinarizer
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline
from joblib import dump
import xgboost as xgb

from src.db import *
from src.utils import odds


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
            .join(Line, Line.id == Bet.line_id)
            .filter(
                Bet.event_id,
                Bet.is_winner.is_not(None),
                Bet.to_win > 0,
                Bet.odds <= 350,
                Bet.alert_id.is_not(None),
                Bet.alert_id > 0,
                PodAlert.bet_limit >= 1,
                Line.id.is_not(None),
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
    df["prob_lift"] = (df["implied_proba"] - df["bet_proba"]) / df["implied_proba"]

    # Map SBetting to BetOnline
    df["book_id"] = df["book_id"].apply(lambda x: 3 if x == 7 else x)
    # Map Nitro to BetWhale
    df["book_id"] = df["book_id"].apply(lambda x: 6 if x == 5 else x)
    # df.drop(["sport", "league", "period", "market", "no_vig_price"], axis=1, inplace=True)
    return df


def _dedup_data(df: pd.DataFrame) -> pd.DataFrame:
    """Dedup data on event_id, book_id, outcome_id, market, period, last_odds."""
    df_len = len(df)
    df = df.drop_duplicates(
        subset=["event_id", "book_id", "outcome_id", "market", "period", "bet_odds"],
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
        X["prob_lift"] = (X["implied_proba"] - X["bet_proba"]) / X["implied_proba"]

        # Map SBetting to BetOnline
        X["book_id"] = X["book_id"].apply(lambda x: 3 if x == 7 else x)
        # Map Nitro to BetWhale
        X["book_id"] = X["book_id"].apply(lambda x: 6 if x == 5 else x)

        return X.drop(DROP_COLS, axis=1, errors='ignore')


def split_data_by_date(df, train_perc: float = TRAIN_PERC):
    """Split data by event id sorted."""
    df_temp = df.sort_values("event_id").copy()
    split_idx = int(len(df_temp) * train_perc)
    return df_temp.iloc[:split_idx].copy(), df_temp.iloc[split_idx:].copy()


def get_balanced_datasets(df, n_sets: int = 2):
    event_ids = df.event_id.unique()
    datasets = []
    for j in range(n_sets):
        is_balanced = False
        i = 0
        while not is_balanced:
            i += 1
            print(f"Attempt {i}")
            # split train test by event_id
            np.random.shuffle(event_ids)
            train_event_ids = event_ids[:int(len(event_ids) * TRAIN_PERC)]
            test_event_ids = event_ids[int(len(event_ids) * TRAIN_PERC):]
            train_df = df[df.event_id.isin(train_event_ids)]
            test_df = df[df.event_id.isin(test_event_ids)]
            train_roi = ((train_df.y.sum() / train_df.bet_proba.sum()) - 1) * 100
            test_roi = ((test_df.y.sum() / test_df.bet_proba.sum()) - 1) * 100
            print(
                f"Train: {len(train_df)}, {train_df.y.mean():.4f}, {train_roi:.2f}%, {train_df.bet_amount.mean():.0f}"
            )
            print(f"Test : {len(test_df)}, {test_df.y.mean():.4f}, {test_roi:.2f}%, {test_df.bet_amount.mean():.0f}")
            if train_roi > 0 and test_roi > 0 and max(train_roi, test_roi) / min(train_roi, test_roi) - 1 <= 0.15:
                is_balanced = True
        datasets.append((train_df.copy(), test_df.copy()))
    return datasets


def print_stats(preds_train, preds_test, train_df, test_df, true_roi=False, threshold: float = 0.0):
    num = "y"
    dem = "bet_proba"
    if true_roi:
        num = "win_amount"
        dem = "bet_amount"
    train_mask_bet = preds_train - train_df.bet_proba > threshold
    train_roi = (train_df[num].sum() / train_df[dem].sum()) - 1
    train_roi_delta = (train_df[train_mask_bet][num].sum() / train_df[train_mask_bet][dem].sum()) - 1
    train_roi_neg_delta = (train_df[~train_mask_bet][num].sum() / train_df[~train_mask_bet][dem].sum()) - 1
    train_roi_lift = train_roi_delta / train_roi * 100 - 100
    #
    test_mask_bet = preds_test - test_df.bet_proba > threshold
    test_roi = (test_df[num].sum() / test_df[dem].sum()) - 1
    test_roi_delta = (test_df[test_mask_bet][num].sum() / test_df[test_mask_bet][dem].sum()) - 1
    test_roi_neg_delta = (test_df[~test_mask_bet][num].sum() / test_df[~test_mask_bet][dem].sum()) - 1
    test_roi_lift = test_roi_delta / test_roi * 100 - 100
    #
    # print(f"Threshold = {threshold:.8f}")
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
    return train_roi_lift, test_roi_lift


def get_grp_stats(df, preds, col, top_n_grps: int = 5, threshold: float = 0.0):
    df_temp = df.copy()
    df_temp["pred"] = preds - df["bet_proba"] > threshold
    df_temp["num_bets"] = 1
    grp = df_temp.groupby([col, "pred"])[["num_bets", "bet_amount", "win_amount", "y", "bet_proba"]].sum()
    grp["Profit"] = grp["win_amount"] - grp["bet_amount"]
    grp["ROI"] = ((grp["win_amount"] / grp["bet_amount"]) - 1) * 100
    top_grps = grp.groupby(col).num_bets.sum().sort_values(ascending=False).head(top_n_grps).index
    grp["y"] = grp["y"] / grp["num_bets"]
    grp["bet_proba"] = grp["bet_proba"] / grp["num_bets"]
    grp["Lift"] = (grp["y"] / grp["bet_proba"] - 1) * 100
    return grp.sort_values("pred", ascending=False).loc[top_grps]


def print_bin_stats(df, preds, n_bins:int = 5, title: str = "", threshold: float = 0.0):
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
            f"{(dft.iloc[lower:upper].delta >= threshold).mean()*100:.2f}%\t"
        )


def flattened_log_loss(preds: np.ndarray, dtrain: xgb.DMatrix) -> Tuple[str, float]:
    """Custom loss fcn for XGB.
    #
    Flattened log-loss:
        - If the prediction is on the wrong side of the bet_odds, then the loss is 1.
    #
    Example:
        y_true  y_pred  bet_odds  loss
        0       0.6     0.5       1.0
        1       0.6     0.5       log_loss(1, 0.6)
    """
    predt = 1.0 / (1.0 + np.exp(-preds))
    EPS = 1e-7
    y = dtrain.get_label()
    bet_proba_index = dtrain.feature_names.index("bet_proba")
    bet_proba = dtrain.get_data().toarray()[:, bet_proba_index]
    mask_pred_1 = predt >= bet_proba
    # First compute log-loss for all bets
    loss = -y * np.log(predt + EPS) - (1 - y) * np.log(1 - predt + EPS)
    # Then set the loss to 1 for all bets where the prediction is on the wrong side of the bet_odds
    loss[mask_pred_1 & (y == 0)] = 1
    loss[~mask_pred_1 & (y == 1)] = 1
    return 'f-logloss', loss.mean()


def roi_lift_xgb(predt: np.ndarray, dtrain: xgb.DMatrix) -> Tuple[str, float]:
    """Custom XGB callback metric."""
    # preds = 1.0 / (1.0 + np.exp(-predt))
    # print(predt.min(), predt.max())
    preds = predt
    y = dtrain.get_label()
    bet_proba_index = dtrain.feature_names.index("bet_proba")
    bet_proba = dtrain.get_data().toarray()[:, bet_proba_index]
    base_roi = (y.sum() / bet_proba.sum()) - 1
    mask = preds >= bet_proba
    # print(mask.shape, mask.mean())
    pred_roi = (y[mask].sum() / bet_proba[mask].sum()) - 1
    return 'ROI', pred_roi / base_roi - 1


def get_threshold(preds_test, test_df, perc_bets: float = 0.90):
    """Get threshold for x% of bets."""
    diff = preds_test - test_df.bet_proba
    diff = diff.sort_values(ascending=False)
    threshold = diff.iloc[int(len(diff) * perc_bets)]
    return threshold


def custom_objective_top_perc_bets(
    y_true: np.ndarray,
    predt: np.ndarray,
    bet_proba_train: np.ndarray,
    bet_proba_test: np.ndarray,
    top_perc_bets: float = 0.80,
    grad_mults: Tuple[float, float, float, float] = (1.5, 0.8, 1.5, 0.8),
) -> Tuple[np.ndarray, np.ndarray]:
    preds = predt
    # preds = 1.0 / (1.0 + np.exp(-predt))
    if len(y_true) == len(bet_proba_train):
        bet_proba = bet_proba_train
    else:
        bet_proba = bet_proba_test
    #
    # Compute gradient and hessian for binary logistic loss
    grad = preds - y_true
    hess = preds * (1.0 - preds)
    #
    # Add large gradient if prediction is on the wrong side of the top 80% cutoff.
    # Assume we will bet on the top 80% of bets.
    # Get the threshold for the top 80% of bets.
    diff = preds - bet_proba
    # Sort np array
    diff = np.sort(diff)[::-1]
    threshold = diff[int(len(diff) * top_perc_bets)]
    #
    grad = np.where((y_true == 1) & (preds - bet_proba < threshold), grad*grad_mults[0], grad)
    grad = np.where((y_true == 1) & (preds - bet_proba >= threshold), grad*grad_mults[1], grad)
    grad = np.where((y_true == 0) & (preds - bet_proba >= threshold), grad*grad_mults[0], grad)
    grad = np.where((y_true == 0) & (preds - bet_proba < threshold), grad*grad_mults[1], grad)
    # print((preds > bet_proba).mean())
    #
    return grad, hess


def custom_objective(
    y_true: np.ndarray,
    predt: np.ndarray,
    bet_proba_train: np.ndarray,
    bet_proba_test: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray]:
    preds = predt
    # preds = 1.0 / (1.0 + np.exp(-predt))
    if len(y_true) == len(bet_proba_train):
        bet_proba = bet_proba_train
    else:
        bet_proba = bet_proba_test
    #
    # Compute gradient and hessian for binary logistic loss
    grad = preds - y_true
    hess = preds * (1.0 - preds)
    #
    # Add large gradient if prediction is on the wrong side of bet_proba
    # print(grad.mean())
    grad = np.where((y_true == 1) & (preds < bet_proba), grad*1.5, grad)
    grad = np.where((y_true == 0) & (preds > bet_proba), grad*1.3, grad)
    # print((preds > bet_proba).mean())
    #
    return grad, hess


# save_model = False
# book_ids = [3, 7]
# top_perc_bets = 0.80
def main(save_model: bool = False, top_perc_bets: float = 0.80, book_ids: Optional[list] = None):
    df_raw = get_data()
    df_raw[TARGET_COL] = get_target_col(df_raw)
    # Sort by bet amount to dedup.
    df_raw = df_raw.sort_values("bet_amount", ascending=False)
    df_raw = _dedup_data(df_raw)
    df = prep_data(df_raw)
    assert (df_raw.index == df.index).all(), "Indicies don't match."

    if book_ids:
        df = df[df.book_id.isin(book_ids)]
        df_raw = df_raw[df_raw.book_id.isin(book_ids)]

    print(df.book_id.value_counts())

    # datasets = get_balanced_datasets(df, n_sets=1)
    # train_df = datasets[0][0]
    # test_df = datasets[0][1]
    train_df, test_df = split_data_by_date(df)

    #############################
    eval_set = [
        (train_df.drop(DROP_COLS+[TARGET_COL], axis=1), train_df[TARGET_COL]),
        (test_df.drop(DROP_COLS+[TARGET_COL], axis=1), test_df[TARGET_COL]),
    ]
    base_margin_eval_set = [
        train_df.bet_proba.values,
        test_df.bet_proba.values
    ]

    # early_stop = xgb.callback.EarlyStopping(
    #     rounds=30,
    #     min_delta=1e-3,
    #     save_best=True,
    #     maximize=True,
    #     data_name="validation_0",
    #     metric_name="ROI",
    # )

    for reg_lambda, reg_alpha in itertools.product([1000], [66]):
        params = {
            "n_estimators": 8,
            "objective": functools.partial(
                custom_objective_top_perc_bets,
                bet_proba_train=train_df.bet_proba.values,
                bet_proba_test=test_df.bet_proba.values,
                top_perc_bets=top_perc_bets,
                grad_mults=(1.3, 1, 1.3, 1),
            ),
            "max_depth": 3,
            # "early_stopping_rounds": 15,
            "base_score": train_df[TARGET_COL].mean(),
            "colsample_bytree": 0.5,
            "learning_rate": 0.031,
            "reg_lambda": reg_lambda,
            "reg_alpha": reg_alpha,
            "min_split_loss": .1,
            # "random_state": 12345,
        }
        #
        model = xgb.XGBClassifier(**params)
        # print(model.objective)
        model = model.fit(
            train_df.drop(DROP_COLS+[TARGET_COL], axis=1),
            train_df[TARGET_COL],
            eval_metric=roi_lift_xgb,
            eval_set=eval_set,
            base_margin_eval_set=base_margin_eval_set,
            base_margin=train_df.bet_proba.values,
            # callbacks=[early_stop],
            verbose=True,
        )
        preds_train = model.predict(train_df.drop(DROP_COLS+[TARGET_COL], axis=1), output_margin=True, base_margin=train_df.bet_proba.values)
        preds_test = model.predict(test_df.drop(DROP_COLS+[TARGET_COL], axis=1), output_margin=True, base_margin=test_df.bet_proba.values)
        #
        thresholds = [0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95]
        # thresholds = [0.75]
        print(f"Reg Alpha = {reg_alpha}, Reg Lambda = {reg_lambda}")
        for thresh in thresholds:
            thr = get_threshold(preds_train, train_df, perc_bets=thresh)
            print(f"Threshold @{thresh:.0%} = {thr:.8f}")
            _ = print_stats(preds_train, preds_test, train_df, test_df, threshold=thr)
        #
        print()
        # Estimated savings from model
        for thresh in thresholds:
            name = f"{thresh:.0%}"
            threshold = get_threshold(preds_train, train_df, perc_bets=thresh)
            mask = preds_test - test_df["bet_proba"] > threshold
            base_win = (test_df["win_amount"] - test_df["bet_amount"]).sum()
            loss = (test_df[~mask]["win_amount"] - test_df[~mask]["bet_amount"]).sum()
            loss_norm = loss / (1-TRAIN_PERC)
            profit_lift = (base_win - loss) / base_win - 1
            print(f"Estimated Savings from model @{name} ({threshold:.8f}) = ${-loss_norm:,.0f}  \t({profit_lift:.0%} Lift)")


    threshold = get_threshold(preds_train, train_df, perc_bets=top_perc_bets)

    # Group stats
    print()
    print(get_grp_stats(test_df, preds_test, "sport", threshold=threshold))
    print()
    print(get_grp_stats(test_df, preds_test, "league", 8, threshold=threshold))
    print()
    print(get_grp_stats(test_df, preds_test, "market", 4, threshold=threshold))
    print()
    print(get_grp_stats(test_df, preds_test, "period", threshold=threshold))

    print()
    print_bin_stats(train_df, preds_train, n_bins=10, title="Train", threshold=threshold)
    print()
    print_bin_stats(test_df, preds_test, n_bins=10, title="Test", threshold=threshold)

    # Feature importance
    print()
    print("Feature Importance:")
    feat_imp = pd.DataFrame({
        "feature": model.feature_names_in_,
        "importance": model.feature_importances_,
    })

    feat_imp = feat_imp.sort_values("importance", ascending=False)
    print(feat_imp[feat_imp.importance > 0].head(10))
    print()

    # best_params = model.get_params()
    # # best_params["n_estimators"] = model.best_iteration + 1
    # best_params["early_stopping_rounds"] = None

    # # Update the object with the new parameters
    # best_params["objective"] = functools.partial(
    #     custom_objective,
    #     bet_proba_train=df.bet_proba.values,
    #     bet_proba_test=df.bet_proba.values,
    # )

    final_preprocessor = DataPreprocessor()
    final_preprocessor.fit(df_raw.drop([TARGET_COL], axis=1))

    X = final_preprocessor.transform(df_raw.drop([TARGET_COL], axis=1))

    eval_set = [
        (X, df_raw[TARGET_COL]),
    ]

    base_margin_eval_set = [
        X.bet_proba.values,
    ]

    best_params = {k: v for k, v in params.items()}
    best_params["objective"] = functools.partial(
        custom_objective_top_perc_bets,
        bet_proba_train=X.bet_proba.values,
        bet_proba_test=X.bet_proba.values,
        top_perc_bets=top_perc_bets,
        grad_mults=(1.3, 1, 1.3, 1),
    )

    final_model = xgb.XGBClassifier(**best_params)
    final_model.fit(
        X,
        df_raw[TARGET_COL],
        eval_metric=roi_lift_xgb,
        eval_set=eval_set,
        base_margin_eval_set=base_margin_eval_set,
        base_margin=df.bet_proba.values,
        verbose=True,
    )

    # Set threshold
    preds_all = final_model.predict(X, output_margin=True, base_margin=X.bet_proba.values)
    final_model.kwargs["threshold"] = get_threshold(preds_all, df, perc_bets=top_perc_bets)

    X["event_id"] = df.event_id
    train_df, test_df = split_data_by_date(X)
    train_df = train_df.drop("event_id", axis=1)
    test_df = test_df.drop("event_id", axis=1)
    preds_train = final_model.predict(train_df, output_margin=True, base_margin=train_df.bet_proba.values)
    preds_test = final_model.predict(test_df, output_margin=True, base_margin=test_df.bet_proba.values)
    train_df["y"] = df_raw.loc[train_df.index, TARGET_COL]
    test_df["y"] = df_raw.loc[test_df.index, TARGET_COL]

    thresholds = [0.1, 0.2, 0.3, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95]
    for thresh in thresholds:
        thr = get_threshold(preds_all, X, perc_bets=thresh)
        print(f"Threshold @{thresh:.0%} = {thr:.8f}")
        _ = print_stats(preds_train, preds_test, train_df, test_df, threshold=thr)

    pipeline = Pipeline([
        ("preprocessor", final_preprocessor),
        ("classifier", final_model),
    ])

    if save_model:
        dump(pipeline, f'src/ml/model_{book_ids[0]}.joblib')
        print(f"Model saved to src/ml/model_{book_ids[0]}.joblib")


def plot_cml_profit(df, preds):
    import matplotlib.pyplot as plt
    df_temp = df.copy()
    df_temp["diff"] = preds - df_temp.bet_proba
    df_temp["profit"] = df_temp.win_amount - df_temp.bet_amount
    df_temp = df_temp.sort_values("diff", ascending=False)
    df_temp["profit_cml"] = df_temp.profit.cumsum()
    plt.plot([x / len(df_temp) for x in range(len(df_temp))], df_temp.profit_cml.values)
    # Add xticks every 10% as "10%", "20%", ..., "100%"
    plt.xticks([i / 10 for i in range(11)], [f"{i*10}%" for i in range(11)])
    for i in range(10):
        plt.axvline(x=i / 10, color="gray", linestyle="--")

    plt.xlim(0, 1)
    plt.title("Cumulative Profit by Threshold (Test Dataset)")
    plt.xlabel("Threshold")
    plt.ylabel("Cumulative Profit")
    plt.savefig("src/ml/profit_cml.png")


if __name__ == "__main__":
    import sys

    book_ids = [3, 7]
    top_perc_bets = 0.80

    try:
        save_model = bool(int(sys.argv[1]))
    except:
        save_model = False
    print()
    print(f"Save model: {save_model}")
    print(f"Books: {book_ids}")
    print(f"Top Perc Bets: {top_perc_bets:.0%}")
    print("---------------------")
    main(save_model, top_perc_bets=top_perc_bets, book_ids=book_ids)

