import json
import os
import time
from pathlib import Path

from api.config import PROJECT_ROOT

MODELS_DIR = PROJECT_ROOT / "src" / "ml" / "v2" / "saved_models"


def get_ml_performance() -> dict:
    """Read model metrics from saved JSON files."""
    models = []
    overall_roi = []
    overall_wr = []

    for model_name in ["nba", "mlb", "general"]:
        metrics_path = MODELS_DIR / f"{model_name}_metrics.json"
        if metrics_path.exists():
            with open(metrics_path) as f:
                data = json.load(f)
            models.append({
                "model_name": model_name,
                "status": data.get("status", "trained"),
                "last_trained": data.get("last_trained"),
                "n_training_samples": data.get("n_training_samples", 0),
                "walk_forward_metrics": data.get("walk_forward_metrics"),
                "feature_importance": data.get("feature_importance", []),
                "params": data.get("params", {}),
            })
            wf = data.get("walk_forward_metrics", {})
            if wf:
                overall_roi.append(wf.get("mean_roi", 0))
                overall_wr.append(wf.get("mean_win_rate", 0))
        else:
            models.append({
                "model_name": model_name,
                "status": "not_trained",
                "last_trained": None,
                "n_training_samples": 0,
                "walk_forward_metrics": None,
                "feature_importance": [],
                "params": {},
            })

    return {
        "models": models,
        "overall_mean_roi": round(sum(overall_roi) / len(overall_roi), 4) if overall_roi else 0,
        "overall_mean_win_rate": round(sum(overall_wr) / len(overall_wr), 4) if overall_wr else 0,
    }


def trigger_retrain() -> dict:
    """Trigger model retraining by calling the ML pipeline."""
    start = time.time()
    try:
        from src.ml.v2 import train_all
        result = train_all(n_trials=50)
        duration = time.time() - start
        return {
            "status": "completed",
            "duration_seconds": round(duration, 1),
            "models_trained": result.get("models_trained", []),
            "summary": result.get("summary", {}),
            "message": "Retraining completed successfully",
        }
    except ImportError:
        return {
            "status": "error",
            "duration_seconds": 0,
            "models_trained": [],
            "summary": {},
            "message": "ML pipeline not available. Ensure src.ml.v2 is installed.",
        }
    except Exception as e:
        duration = time.time() - start
        return {
            "status": "error",
            "duration_seconds": round(duration, 1),
            "models_trained": [],
            "summary": {},
            "message": str(e),
        }
