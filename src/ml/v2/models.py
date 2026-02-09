"""Sport-specific XGBoost models for bet quality prediction.

Includes custom ROI-aware objective function and evaluation metric,
adapted from the existing src/ml/processors.py implementation.
"""

import os
import logging
from typing import Optional

import numpy as np
import pandas as pd
import xgboost as xgb
from joblib import dump, load

from src.ml.v2.features import FEATURE_COLS

logger = logging.getLogger(__name__)

_MODELS_DIR = os.path.join(os.path.dirname(__file__), "saved_models")

# Default hyperparameters per sport model
DEFAULT_PARAMS = {
    "nba": {
        "n_estimators": 50,
        "max_depth": 3,
        "learning_rate": 0.08,
        "reg_lambda": 200,
        "reg_alpha": 50,
        "colsample_bytree": 0.6,
        "min_split_loss": 0.1,
        "subsample": 0.8,
    },
    "mlb": {
        "n_estimators": 40,
        "max_depth": 3,
        "learning_rate": 0.06,
        "reg_lambda": 250,
        "reg_alpha": 70,
        "colsample_bytree": 0.5,
        "min_split_loss": 0.15,
        "subsample": 0.85,
    },
    "general": {
        "n_estimators": 60,
        "max_depth": 4,
        "learning_rate": 0.07,
        "reg_lambda": 200,
        "reg_alpha": 60,
        "colsample_bytree": 0.55,
        "min_split_loss": 0.1,
        "subsample": 0.8,
    },
}


def custom_roi_objective(y_true: np.ndarray, predt: np.ndarray,
                         bet_proba: np.ndarray, top_perc: float = 0.80,
                         grad_mults: tuple = (1.3, 1.0)):
    """Custom ROI-aware gradient for XGBoost.

    Penalizes predictions that are on the wrong side of the bet threshold:
    - False positives above threshold get amplified gradient (waste money on losers)
    - False negatives below threshold get amplified gradient (miss winning bets)

    Args:
        y_true: True labels
        predt: Predicted values (probability space with base_margin)
        bet_proba: Baseline implied probabilities
        top_perc: Fraction of bets to target (top X%)
        grad_mults: (amplified_mult, normal_mult) for gradient weighting
    """
    preds = predt
    grad = preds - y_true
    hess = preds * (1.0 - preds)
    hess = np.maximum(hess, 1e-7)

    # Compute threshold for top_perc of bets
    diff = preds - bet_proba
    sorted_diff = np.sort(diff)[::-1]
    idx = min(int(len(sorted_diff) * top_perc), len(sorted_diff) - 1)
    threshold = sorted_diff[idx]

    above = (preds - bet_proba) >= threshold
    # Amplify gradients for misclassified bets near the threshold
    # Winners below threshold (missed opportunities) - amplify
    grad = np.where((y_true == 1) & ~above, grad * grad_mults[0], grad)
    # Losers above threshold (wasted money) - amplify
    grad = np.where((y_true == 0) & above, grad * grad_mults[0], grad)
    # Correctly classified - normal gradient
    grad = np.where((y_true == 1) & above, grad * grad_mults[1], grad)
    grad = np.where((y_true == 0) & ~above, grad * grad_mults[1], grad)

    return grad, hess


def roi_eval_metric(predt: np.ndarray, dtrain: xgb.DMatrix) -> tuple:
    """Custom XGBoost evaluation metric: ROI lift vs baseline.

    Returns (metric_name, metric_value) where higher is better.
    """
    y = dtrain.get_label()
    preds = predt
    bp_idx = list(dtrain.feature_names).index("bet_probability")
    bp = dtrain.get_data().toarray()[:, bp_idx]

    bp_sum = np.clip(bp, 0.01, 0.99).sum()
    base_roi = (y.sum() / bp_sum) - 1 if bp_sum > 0 else 0

    mask = preds >= bp
    if mask.sum() == 0:
        return "ROI_lift", 0.0

    bp_masked = np.clip(bp[mask], 0.01, 0.99)
    pred_roi = (y[mask].sum() / bp_masked.sum()) - 1 if bp_masked.sum() > 0 else 0

    lift = (pred_roi / base_roi - 1) if base_roi != 0 else pred_roi
    return "ROI_lift", float(lift)


class BetQualityModel:
    """Wraps XGBoost with betting-specific training and prediction logic."""

    def __init__(self, sport_key: str, params: dict = None):
        self.sport_key = sport_key
        self.params = params or DEFAULT_PARAMS.get(sport_key, DEFAULT_PARAMS["general"]).copy()
        self.model: Optional[xgb.XGBClassifier] = None
        self.threshold: float = 0.0
        self.feature_names: list = FEATURE_COLS.copy()
        self.training_metadata: dict = {}

    def fit(self, X: pd.DataFrame, y: pd.Series, bet_proba: np.ndarray,
            eval_X: pd.DataFrame = None, eval_y: pd.Series = None,
            eval_bet_proba: np.ndarray = None, use_custom_objective: bool = True,
            top_perc: float = 0.80, sample_weight: np.ndarray = None):
        """Train the model.

        Args:
            X: Training features
            y: Training target
            bet_proba: Implied probabilities for training set
            eval_X/eval_y/eval_bet_proba: Validation set (optional)
            use_custom_objective: Whether to use custom ROI objective
            top_perc: Target percentage of bets for custom objective
            sample_weight: Per-sample weights (source/time/sport weighting)
        """
        import functools

        train_bp = bet_proba.copy()
        test_bp = eval_bet_proba if eval_bet_proba is not None else bet_proba.copy()

        params = self.params.copy()
        if use_custom_objective:
            params["objective"] = functools.partial(
                custom_roi_objective,
                bet_proba=train_bp,
                top_perc=top_perc,
            )
        params["base_score"] = float(y.mean())

        self.model = xgb.XGBClassifier(**params)

        fit_kwargs = {
            "base_margin": train_bp,
            "verbose": False,
        }

        if sample_weight is not None:
            fit_kwargs["sample_weight"] = sample_weight

        if eval_X is not None and eval_y is not None:
            eval_set = [(X, y), (eval_X, eval_y)]
            base_margin_eval_set = [train_bp, test_bp]
            fit_kwargs["eval_set"] = eval_set
            fit_kwargs["eval_metric"] = roi_eval_metric
            fit_kwargs["base_margin_eval_set"] = base_margin_eval_set

        self.model.fit(X, y, **fit_kwargs)
        self.feature_names = list(X.columns)

        # Compute threshold
        preds = self.model.predict(X, output_margin=True, base_margin=train_bp)
        self.threshold = self._compute_threshold(preds, train_bp, top_perc)

        from datetime import datetime, timezone
        self.training_metadata = {
            "n_samples": len(X),
            "win_rate": float(y.mean()),
            "threshold": self.threshold,
            "top_perc": top_perc,
            "last_trained": datetime.now(timezone.utc).isoformat(),
        }

        return self

    def predict(self, X: pd.DataFrame, bet_proba: np.ndarray) -> np.ndarray:
        """Predict probability for each bet."""
        if self.model is None:
            raise ValueError("Model not trained yet")
        return self.model.predict(X[self.feature_names], output_margin=True, base_margin=bet_proba)

    def predict_is_good(self, X: pd.DataFrame, bet_proba: np.ndarray) -> np.ndarray:
        """Predict whether each bet passes the quality threshold."""
        preds = self.predict(X, bet_proba)
        return (preds - bet_proba) > self.threshold

    def _compute_threshold(self, preds: np.ndarray, bet_proba: np.ndarray, top_perc: float) -> float:
        """Compute threshold to select top X% of bets."""
        diff = preds - bet_proba
        sorted_diff = np.sort(diff)[::-1]
        idx = min(int(len(sorted_diff) * top_perc), len(sorted_diff) - 1)
        return float(sorted_diff[idx])

    def get_feature_importance(self) -> pd.DataFrame:
        """Get feature importance ranking."""
        if self.model is None:
            return pd.DataFrame()
        imp = pd.DataFrame({
            "feature": self.model.feature_names_in_,
            "importance": self.model.feature_importances_,
        })
        return imp.sort_values("importance", ascending=False)


def save_model(model: BetQualityModel, sport_key: str):
    """Save trained model to disk."""
    os.makedirs(_MODELS_DIR, exist_ok=True)
    path = os.path.join(_MODELS_DIR, f"model_{sport_key}.joblib")
    dump(model, path)
    logger.info(f"Model saved: {path}")


def load_model(sport_key: str) -> Optional[BetQualityModel]:
    """Load trained model from disk."""
    path = os.path.join(_MODELS_DIR, f"model_{sport_key}.joblib")
    if not os.path.exists(path):
        logger.warning(f"Model not found: {path}")
        return None
    model = load(path)
    logger.info(f"Model loaded: {path}")
    return model
