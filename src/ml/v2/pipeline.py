"""Main orchestration for ML v2 pipeline.

Public API:
    - train_all(n_trials=50) -> dict: Train all sport models with Optuna tuning
    - predict(alert_data: dict) -> dict: Score a single alert
    - get_model_metrics() -> dict: Return performance metrics for all models
"""

import logging
import time

import numpy as np
import pandas as pd

from src.ml.v2.features import (
    load_all_data, build_features, get_target, split_by_sport,
    get_sport_category, FEATURE_COLS, _american_to_perc,
    compute_sample_weights, SPORT_MAP,
)
from src.ml.v2.validation import walk_forward_cv, compute_fold_metrics
from src.ml.v2.models import (
    BetQualityModel, save_model, load_model, DEFAULT_PARAMS,
)
from src.ml.v2.tuning import tune_model
from src.ml.v2.explain import explain_model, explain_prediction, get_feature_importance

logger = logging.getLogger(__name__)

# Cache for loaded models
_MODEL_CACHE: dict[str, BetQualityModel] = {}
_METRICS_CACHE: dict = {}


def train_all(n_trials: int = 50, n_folds: int = 4) -> dict:
    """Train all sport-specific models with Optuna tuning.

    Args:
        n_trials: Number of Optuna trials per sport model
        n_folds: Number of walk-forward CV folds

    Returns:
        Training summary dict with per-model results
    """
    global _MODEL_CACHE, _METRICS_CACHE

    start_time = time.time()
    logger.info("Starting ML v2 pipeline training...")

    # 1. Load data (including historical if available)
    raw_df = load_all_data(include_historical=True)
    logger.info(f"Loaded {len(raw_df)} total records")

    # Log source breakdown
    source_counts = raw_df["source"].value_counts().to_dict()
    logger.info(f"Data sources: {source_counts}")
    sport_counts = raw_df["sport_id"].map(SPORT_MAP).fillna("Other").value_counts().head(5).to_dict()
    logger.info(f"Top sports: {sport_counts}")

    # 2. Build features
    features = build_features(raw_df)
    target = get_target(raw_df)
    sample_weights = compute_sample_weights(raw_df)
    logger.info(f"Built {len(FEATURE_COLS)} features, weight range: "
                f"{sample_weights.min():.3f} - {sample_weights.max():.3f}")

    # Store encoding maps for prediction
    encoding_maps = {
        "league_roi_map": features.attrs.get("league_roi_map", {}),
        "sport_enc_map": features.attrs.get("sport_enc_map", {}),
        "league_enc_map": features.attrs.get("league_enc_map", {}),
    }

    # 3. Split by sport
    sport_splits = split_by_sport(raw_df, features, target)
    logger.info(f"Sport splits: {', '.join(f'{k}={len(v[0])}' for k, v in sport_splits.items())}")

    summary = {"models_trained": [], "summary": {}}

    for sport_key, (feat_df, tgt, sport_raw) in sport_splits.items():
        logger.info(f"\n{'='*40}\nTraining {sport_key} model ({len(feat_df)} samples)\n{'='*40}")

        X = feat_df[FEATURE_COLS]
        y = tgt
        bp = feat_df["bet_probability"].values
        # Extract sample weights for this sport split
        sw = sample_weights[feat_df.index]

        # 4. Optuna tuning
        best_params = DEFAULT_PARAMS.get(sport_key, DEFAULT_PARAMS["general"]).copy()
        tuning_result = {"best_roi": 0, "n_trials": 0}

        if n_trials > 0 and len(X) >= 50:
            try:
                tuning_result = tune_model(
                    sport_key, feat_df, tgt, sport_raw,
                    n_trials=n_trials, n_folds=n_folds,
                )
                if "best_params" in tuning_result:
                    best_params.update(tuning_result["best_params"])
                    logger.info(f"{sport_key} best params: {tuning_result['best_params']}")
            except Exception as e:
                logger.error(f"Tuning failed for {sport_key}: {e}, using defaults")

        # 5. Train final model on all data with best params
        model = BetQualityModel(sport_key, best_params)
        model.fit(X, y, bp, use_custom_objective=True, sample_weight=sw)
        model.encoding_maps = encoding_maps

        # 6. Walk-forward validation for metrics
        folds = walk_forward_cv(feat_df, tgt, sport_raw, n_folds=n_folds)
        fold_metrics = []
        for fold in folds:
            train_idx = fold["train_idx"]
            test_idx = fold["test_idx"]

            X_tr = feat_df.loc[train_idx][FEATURE_COLS]
            y_tr = tgt.loc[train_idx]
            bp_tr = feat_df.loc[train_idx, "bet_probability"].values
            sw_tr = sample_weights[train_idx]

            X_te = feat_df.loc[test_idx][FEATURE_COLS]
            y_te = tgt.loc[test_idx]
            bp_te = feat_df.loc[test_idx, "bet_probability"].values

            if len(X_tr) < 20 or len(X_te) < 5:
                continue

            fold_model = BetQualityModel(sport_key, best_params)
            fold_model.fit(X_tr, y_tr, bp_tr, use_custom_objective=True, sample_weight=sw_tr)
            preds = fold_model.predict(X_te, bp_te)

            bet_amounts = sport_raw.loc[test_idx, "bet_amount"].astype(float).values
            win_amounts = sport_raw.loc[test_idx, "win_amount"].astype(float).values

            metrics = compute_fold_metrics(
                y_te.values, preds, bp_te,
                bet_amounts=bet_amounts, win_amounts=win_amounts,
            )
            metrics["fold"] = fold["fold"]
            fold_metrics.append(metrics)

        # 7. SHAP explainability
        feat_importance = []
        try:
            shap_result = explain_model(model, X, sport_key)
            feat_importance = shap_result.get("feature_importance", [])
        except Exception as e:
            logger.warning(f"SHAP failed for {sport_key}: {e}")
            feat_importance = model.get_feature_importance().to_dict("records")

        # 8. Compute summary metrics
        mean_roi = float(np.mean([f["roi"] for f in fold_metrics])) if fold_metrics else 0.0
        mean_wr = float(np.mean([f["win_rate"] for f in fold_metrics])) if fold_metrics else 0.0

        wf_metrics = {
            "folds": fold_metrics,
            "mean_roi": round(mean_roi, 4),
            "mean_win_rate": round(mean_wr, 4),
        }

        # 9. Store walk-forward metrics on the model for persistence
        model.training_metadata["walk_forward_metrics"] = wf_metrics

        # 10. Save model
        save_model(model, sport_key)
        _MODEL_CACHE[sport_key] = model

        # 11. Record metrics for API
        model_summary = {
            "status": "trained",
            "last_trained": model.training_metadata.get("last_trained", ""),
            "n_training_samples": len(X),
            "walk_forward_metrics": wf_metrics,
            "feature_importance": feat_importance[:15],
            "params": {k: v for k, v in best_params.items() if not callable(v)},
            "tuning": {
                "best_roi": tuning_result.get("best_roi", 0),
                "n_trials": tuning_result.get("n_trials", 0),
            },
        }

        summary["models_trained"].append(sport_key)
        summary["summary"][sport_key] = model_summary

        # Update metrics cache
        _METRICS_CACHE[sport_key] = model_summary

    duration = time.time() - start_time
    summary["status"] = "completed"
    summary["duration_seconds"] = round(duration, 1)
    summary["encoding_maps"] = encoding_maps
    summary["data_sources"] = source_counts
    summary["total_records"] = len(raw_df)

    logger.info(f"\nTraining complete in {duration:.1f}s. Models: {summary['models_trained']}")
    return summary


def predict(alert_data: dict) -> dict:
    """Score a single alert/bet opportunity.

    Args:
        alert_data: Dict with keys matching pod_alert + line fields:
            - sport_id (int)
            - league (str)
            - time_to_game_seconds (int)
            - perc_change (float)
            - game_start_timestamp (int)
            - timestamp (int) - alert timestamp
            - no_vig_price (int) - American odds
            - bet_odds (int) - American odds from book
            - bet_limit (int)
            - market (str)
            - period (str)
            - outcome (str)
            - points (str or float)
            - book_id (int)

    Returns:
        Prediction dict with prediction, confidence, is_good_bet, shap_values, etc.
    """
    sport_id = alert_data.get("sport_id", 0)
    sport_key = get_sport_category(sport_id)

    # Load model
    model = _MODEL_CACHE.get(sport_key) or load_model(sport_key)
    if model is None:
        # Fall back to general model
        model = _MODEL_CACHE.get("general") or load_model("general")
    if model is None:
        return {
            "prediction": 0.5,
            "confidence": 0.0,
            "is_good_bet": True,
            "sport_model": sport_key,
            "error": "No trained model available",
        }

    _MODEL_CACHE[sport_key] = model

    # Build single-row DataFrame
    raw_row = pd.DataFrame([alert_data])
    raw_row["source"] = "live"
    raw_row["is_winner"] = None
    raw_row["bet_amount"] = 0
    raw_row["win_amount"] = 0
    raw_row["event_start_date"] = None
    raw_row["alert_timestamp"] = alert_data.get("timestamp", 0)
    raw_row["bet_odds_raw"] = alert_data.get("bet_odds", 0)
    raw_row["line_odds"] = alert_data.get("bet_odds", 0)
    raw_row["event_id"] = 0
    raw_row["event_name"] = alert_data.get("event_name", "")
    raw_row["line_name"] = ""
    raw_row["change_from"] = alert_data.get("change_from", 0)
    raw_row["change_to"] = alert_data.get("change_to", 0)

    enc_maps = getattr(model, "encoding_maps", {})
    features = build_features(
        raw_row,
        league_roi_map=enc_maps.get("league_roi_map"),
        sport_enc_map=enc_maps.get("sport_enc_map"),
        league_enc_map=enc_maps.get("league_enc_map"),
    )
    X = features[FEATURE_COLS]
    bp = features["bet_probability"].values

    raw_pred = model.predict(X, bp)[0]
    # Clamp to valid probability range (model outputs in probability space via base_margin)
    pred = float(np.clip(raw_pred, 0.01, 0.99))
    margin = pred - float(bp[0])
    is_good = bool(margin > model.threshold)

    # Convert prediction probability to American odds
    if pred >= 0.5:
        pred_odds = int(round(-100 * pred / (1 - pred)))
    else:
        pred_odds = int(round(100 * (1 - pred) / pred))

    result = {
        "prediction": round(pred, 4),
        "confidence": round(min(abs(margin) / 0.1, 1.0), 4),
        "is_good_bet": is_good,
        "predicted_odds": pred_odds,
        "threshold": round(model.threshold, 6),
        "margin": round(margin, 6),
        "sport_model": sport_key,
    }

    # SHAP values for this prediction
    try:
        shap_vals = explain_prediction(model, X, bp[0])
        result["shap_values"] = shap_vals
    except Exception:
        result["shap_values"] = {}

    return result


def get_model_metrics() -> dict:
    """Return performance metrics for all trained models.

    Returns:
        Dict matching the ML performance API schema.
    """
    if _METRICS_CACHE:
        return {"models": _METRICS_CACHE}

    # Try loading from disk
    metrics = {}
    for sport_key in ["nba", "mlb", "general"]:
        model = load_model(sport_key)
        if model is not None:
            _MODEL_CACHE[sport_key] = model
            metrics[sport_key] = {
                "status": "trained",
                "last_trained": model.training_metadata.get("last_trained"),
                "n_training_samples": model.training_metadata.get("n_samples", 0),
                "walk_forward_metrics": model.training_metadata.get("walk_forward_metrics", {}),
                "feature_importance": get_feature_importance(model),
                "params": {k: v for k, v in model.params.items() if not callable(v)},
            }
        else:
            metrics[sport_key] = {"status": "not_trained"}

    return {"models": metrics}
