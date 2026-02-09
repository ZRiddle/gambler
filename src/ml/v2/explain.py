"""SHAP explainability for ML v2 models."""

import os
import logging

import numpy as np
import pandas as pd

try:
    import shap
except ImportError:
    shap = None

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    plt = None

from src.ml.v2.features import FEATURE_COLS

logger = logging.getLogger(__name__)

_PLOTS_DIR = os.path.join(os.path.dirname(__file__), "plots")


def _check_shap():
    if shap is None:
        raise ImportError("shap is required for explainability. Install with: pip install shap")


def explain_model(model, X: pd.DataFrame, sport_key: str, max_samples: int = 500) -> dict:
    """Generate SHAP explanations for a trained model.

    Args:
        model: BetQualityModel instance
        X: Feature DataFrame used for explanation (typically test set)
        sport_key: Model category name
        max_samples: Max samples for SHAP computation (for speed)

    Returns:
        Dict with feature_importance list and shap_values array
    """
    _check_shap()

    if model.model is None:
        return {"feature_importance": [], "error": "Model not trained"}

    X_explain = X[model.feature_names].copy()
    if len(X_explain) > max_samples:
        X_explain = X_explain.sample(max_samples, random_state=42)

    explainer = shap.TreeExplainer(model.model)
    shap_values = explainer.shap_values(X_explain, check_additivity=False)

    # Feature importance from mean absolute SHAP values
    mean_abs_shap = np.abs(shap_values).mean(axis=0)
    importance_df = pd.DataFrame({
        "feature": model.feature_names,
        "importance": mean_abs_shap,
    }).sort_values("importance", ascending=False)

    # Save summary plot
    _save_summary_plot(shap_values, X_explain, sport_key)

    return {
        "feature_importance": importance_df.to_dict("records"),
        "shap_values": shap_values,
        "explainer": explainer,
    }


def explain_prediction(model, x_single: pd.DataFrame, bet_proba: float) -> dict:
    """Get SHAP values for a single prediction.

    Args:
        model: BetQualityModel instance
        x_single: Single-row DataFrame with features
        bet_proba: Implied probability for this bet

    Returns:
        Dict mapping feature name -> SHAP value
    """
    _check_shap()

    if model.model is None:
        return {}

    X = x_single[model.feature_names].copy()
    explainer = shap.TreeExplainer(model.model)
    sv = explainer.shap_values(X, check_additivity=False)

    if len(sv.shape) > 1:
        sv = sv[0]

    return {
        feat: round(float(val), 6)
        for feat, val in zip(model.feature_names, sv)
    }


def get_feature_importance(model, X: pd.DataFrame = None) -> list[dict]:
    """Get feature importance ranking.

    Uses SHAP if X is provided, otherwise falls back to XGBoost built-in importance.
    """
    if X is not None and shap is not None:
        try:
            result = explain_model(model, X, model.sport_key, max_samples=300)
            return result["feature_importance"]
        except Exception as e:
            logger.warning(f"SHAP failed, falling back to built-in importance: {e}")

    if model.model is None:
        return []

    imp = model.get_feature_importance()
    return imp.to_dict("records")


def _save_summary_plot(shap_values: np.ndarray, X: pd.DataFrame, sport_key: str):
    """Save SHAP summary plot as PNG."""
    if plt is None:
        logger.warning("matplotlib not available, skipping plot")
        return

    os.makedirs(_PLOTS_DIR, exist_ok=True)
    path = os.path.join(_PLOTS_DIR, f"shap_summary_{sport_key}.png")

    try:
        plt.figure(figsize=(10, 8))
        shap.summary_plot(shap_values, X, show=False, max_display=15)
        plt.tight_layout()
        plt.savefig(path, dpi=150, bbox_inches="tight")
        plt.close()
        logger.info(f"SHAP plot saved: {path}")
    except Exception as e:
        logger.warning(f"Failed to save SHAP plot: {e}")
        plt.close("all")
