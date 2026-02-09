"""Optuna hyperparameter tuning for sport-specific XGBoost models."""

import logging

import numpy as np
import pandas as pd

try:
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
except ImportError:
    optuna = None

from src.ml.v2.models import BetQualityModel
from src.ml.v2.validation import walk_forward_cv, compute_model_roi
from src.ml.v2.features import FEATURE_COLS

logger = logging.getLogger(__name__)


def _check_optuna():
    if optuna is None:
        raise ImportError("optuna is required for tuning. Install with: pip install optuna")


def create_objective(sport_key: str, features: pd.DataFrame, target: pd.Series,
                     raw_df: pd.DataFrame, n_folds: int = 4):
    """Create an Optuna objective function for a sport model.

    The objective maximizes the mean walk-forward ROI across CV folds.
    """
    _check_optuna()
    bet_proba = features["bet_probability"].values

    folds = walk_forward_cv(features, target, raw_df, n_folds=n_folds, min_train_frac=0.4)
    if not folds:
        raise ValueError(f"No valid folds for {sport_key} (insufficient data)")

    def objective(trial: "optuna.Trial") -> float:
        params = {
            "n_estimators": trial.suggest_int("n_estimators", 5, 100),
            "max_depth": trial.suggest_int("max_depth", 2, 5),
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.15, log=True),
            "reg_lambda": trial.suggest_float("reg_lambda", 50, 500, log=True),
            "reg_alpha": trial.suggest_float("reg_alpha", 10, 200, log=True),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.3, 0.8),
            "min_split_loss": trial.suggest_float("min_split_loss", 0.05, 1.0),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
        }

        fold_rois = []
        for fold in folds:
            train_idx = fold["train_idx"]
            test_idx = fold["test_idx"]

            X_train = features.loc[train_idx][FEATURE_COLS]
            y_train = target.loc[train_idx]
            bp_train = bet_proba[features.index.get_indexer(train_idx)]

            X_test = features.loc[test_idx][FEATURE_COLS]
            y_test = target.loc[test_idx]
            bp_test = bet_proba[features.index.get_indexer(test_idx)]

            if len(X_train) < 20 or len(X_test) < 5:
                continue

            model = BetQualityModel(sport_key, params)
            try:
                model.fit(X_train, y_train, bp_train, use_custom_objective=True)
                preds = model.predict(X_test, bp_test)
                roi = compute_model_roi(y_test.values, preds, bp_test, threshold=0.0)
                fold_rois.append(roi)
            except Exception as e:
                logger.debug(f"Fold failed in trial: {e}")
                fold_rois.append(-1.0)

        if not fold_rois:
            return -1.0

        return float(np.mean(fold_rois))

    return objective


def tune_model(sport_key: str, features: pd.DataFrame, target: pd.Series,
               raw_df: pd.DataFrame, n_trials: int = 50, n_folds: int = 4) -> dict:
    """Run Optuna hyperparameter tuning for a sport model.

    Args:
        sport_key: Model category ("nba", "mlb", "general")
        features: Feature DataFrame
        target: Target Series
        raw_df: Raw DataFrame for date-based splitting
        n_trials: Number of Optuna trials
        n_folds: Number of walk-forward CV folds

    Returns:
        Dict with best_params, best_roi, study summary
    """
    _check_optuna()
    logger.info(f"Tuning {sport_key} model with {n_trials} trials, {n_folds} folds...")

    objective = create_objective(sport_key, features, target, raw_df, n_folds)

    study = optuna.create_study(
        direction="maximize",
        study_name=f"bet_quality_{sport_key}",
    )
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)

    best = study.best_trial
    logger.info(f"{sport_key}: Best ROI = {best.value:.4f} (trial {best.number})")

    return {
        "best_params": best.params,
        "best_roi": best.value,
        "n_trials": len(study.trials),
        "best_trial_number": best.number,
    }


def tune_all(sport_splits: dict, n_trials: int = 50, n_folds: int = 4) -> dict:
    """Tune all sport models.

    Args:
        sport_splits: Dict from features.split_by_sport()
        n_trials: Trials per sport
        n_folds: CV folds

    Returns:
        Dict mapping sport_key -> tuning results
    """
    results = {}
    for sport_key, (features, target, raw_df) in sport_splits.items():
        if len(features) < 50:
            logger.warning(f"Skipping {sport_key}: only {len(features)} samples")
            continue
        try:
            results[sport_key] = tune_model(
                sport_key, features, target, raw_df,
                n_trials=n_trials, n_folds=n_folds,
            )
        except Exception as e:
            logger.error(f"Tuning failed for {sport_key}: {e}")
            results[sport_key] = {"error": str(e)}
    return results
