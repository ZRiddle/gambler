
from typing import Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelBinarizer
from sklearn.base import BaseEstimator, TransformerMixin
import xgboost as xgb

from src.utils import odds

TRAIN_PERC = 0.70
TARGET_COL = "y"


class DataPreprocessor(BaseEstimator, TransformerMixin):
    def __init__(self, num_leagues=20, num_countries=20, drop_cols=None):
        self.num_leagues = num_leagues
        self.num_countries = num_countries
        self.drop_cols = drop_cols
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

        if self.drop_cols:
            return X.drop(self.drop_cols, axis=1, errors='ignore')
        return X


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


def pseudo_r2(y_true, y_pred, y_base=None):
    if y_base is None:
        y_base = y_true.mean()
    return 1 - np.sum((y_true - y_pred)**2) / np.sum((y_true - y_base)**2)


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
