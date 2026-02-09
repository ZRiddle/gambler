"""Walk-forward expanding window cross-validation for time-series betting data."""

import numpy as np
import pandas as pd
from sklearn.metrics import log_loss


def walk_forward_cv(features: pd.DataFrame, target: pd.Series, raw_df: pd.DataFrame,
                    n_folds: int = 5, min_train_frac: float = 0.4,
                    gap_aware: bool = True) -> list[dict]:
    """Time-based expanding window cross-validation.

    Splits by event_start_date (or game_start_timestamp for shadow bets).
    Training window expands with each fold.

    When gap_aware=True, detects large time gaps (>60 days) in the data and
    ensures test folds always fall within contiguous time segments. This
    prevents the model from being evaluated on data that immediately follows
    a gap where conditions may have changed.

    Args:
        features: Feature DataFrame (output of build_features)
        target: Target Series
        raw_df: Raw DataFrame with date columns for sorting
        n_folds: Number of CV folds
        min_train_frac: Minimum fraction of data for first training set
        gap_aware: If True, split folds at time gaps (>60 days)

    Returns:
        List of fold dicts with train/test indices
    """
    # Build sort key: prefer event_start_date, fall back to game_start_timestamp
    sort_key = pd.to_datetime(raw_df["event_start_date"], errors="coerce")
    # game_start_timestamp may be ms or s -- normalize to seconds
    gst = raw_df["game_start_timestamp"].astype(float)
    gst_seconds = np.where(gst > 1e12, gst / 1000.0, gst)
    fallback = pd.to_datetime(pd.Series(gst_seconds, index=raw_df.index), unit="s", errors="coerce")
    sort_key = sort_key.fillna(fallback)

    # Sort indices by date
    sorted_dates = sort_key.sort_values()
    sorted_indices = sorted_dates.index.tolist()
    n = len(sorted_indices)

    if not gap_aware or n < 50:
        return _simple_walk_forward(sorted_indices, n, n_folds, min_train_frac)

    # Detect time gaps > 60 days
    dates_array = sorted_dates.values
    gap_threshold = np.timedelta64(60, 'D')
    segments = []
    seg_start = 0

    for i in range(1, n):
        if pd.isna(dates_array[i]) or pd.isna(dates_array[i - 1]):
            continue
        delta = dates_array[i] - dates_array[i - 1]
        if delta > gap_threshold:
            segments.append((seg_start, i))
            seg_start = i
    segments.append((seg_start, n))

    # If no gaps found, use simple approach
    if len(segments) <= 1:
        return _simple_walk_forward(sorted_indices, n, n_folds, min_train_frac)

    # Gap-aware folding: create folds within each segment, using all prior
    # segments as additional training data
    folds = []
    fold_num = 0
    cumulative_train = []

    for seg_idx, (seg_start, seg_end) in enumerate(segments):
        seg_indices = sorted_indices[seg_start:seg_end]
        seg_len = len(seg_indices)

        if seg_len < 20:
            cumulative_train.extend(seg_indices)
            continue

        # Allocate folds proportional to segment size
        seg_folds = max(1, round(n_folds * seg_len / n))

        # Within this segment, create expanding window folds
        seg_test_size = max(10, seg_len // (seg_folds + 1))
        seg_min_train = max(20, int(seg_len * 0.4))

        for i in range(seg_folds):
            train_end_in_seg = seg_min_train + i * seg_test_size
            test_start_in_seg = train_end_in_seg
            test_end_in_seg = min(test_start_in_seg + seg_test_size, seg_len)

            if test_start_in_seg >= seg_len or test_end_in_seg <= test_start_in_seg:
                break

            # Training: all prior segments + this segment up to train_end
            train_idx = cumulative_train + seg_indices[:train_end_in_seg]
            test_idx = seg_indices[test_start_in_seg:test_end_in_seg]

            if len(test_idx) < 5 or len(train_idx) < 20:
                continue

            fold_num += 1
            folds.append({
                "fold": fold_num,
                "train_idx": train_idx,
                "test_idx": test_idx,
                "train_size": len(train_idx),
                "test_size": len(test_idx),
            })

            if fold_num >= n_folds:
                break

        cumulative_train.extend(seg_indices)

        if fold_num >= n_folds:
            break

    return folds


def _simple_walk_forward(sorted_indices: list, n: int, n_folds: int,
                         min_train_frac: float) -> list[dict]:
    """Original simple expanding window walk-forward CV."""
    test_size = int(n * (1.0 - min_train_frac) / n_folds)
    if test_size < 10:
        test_size = max(10, n // (n_folds + 1))

    folds = []
    for i in range(n_folds):
        train_end = int(n * min_train_frac) + i * test_size
        test_start = train_end
        test_end = min(test_start + test_size, n)

        if test_start >= n or train_end < 20:
            break

        train_idx = sorted_indices[:train_end]
        test_idx = sorted_indices[test_start:test_end]

        if len(test_idx) < 5:
            break

        folds.append({
            "fold": i + 1,
            "train_idx": train_idx,
            "test_idx": test_idx,
            "train_size": len(train_idx),
            "test_size": len(test_idx),
        })

    return folds


def compute_fold_metrics(y_true: np.ndarray, y_pred_proba: np.ndarray,
                         bet_proba: np.ndarray, bet_amounts: np.ndarray = None,
                         win_amounts: np.ndarray = None) -> dict:
    """Compute metrics for a single CV fold.

    Args:
        y_true: True binary labels
        y_pred_proba: Predicted probabilities
        bet_proba: Implied probability from bet odds (used as baseline)
        bet_amounts: Actual bet amounts (optional, for real ROI)
        win_amounts: Actual win amounts (optional, for real ROI)

    Returns:
        Dict with roi, win_rate, log_loss, profit, n_bets
    """
    n = len(y_true)
    if n == 0:
        return {"roi": 0, "win_rate": 0, "log_loss": 1.0, "profit": 0, "n_bets": 0}

    win_rate = float(y_true.mean())

    # ROI: wins/expected - 1 (using implied probabilities as bet sizing proxy)
    bp = np.clip(bet_proba, 0.01, 0.99)
    roi = float((y_true.sum() / bp.sum()) - 1) if bp.sum() > 0 else 0

    # Log loss
    pred_clipped = np.clip(y_pred_proba, 1e-7, 1 - 1e-7)
    try:
        ll = float(log_loss(y_true, pred_clipped))
    except ValueError:
        ll = 1.0

    # Real profit if amounts available
    profit = 0.0
    if win_amounts is not None and bet_amounts is not None:
        profit = float(np.sum(win_amounts) - np.sum(bet_amounts))

    return {
        "roi": round(roi, 4),
        "win_rate": round(win_rate, 4),
        "log_loss": round(ll, 4),
        "profit": round(profit, 2),
        "n_bets": int(n),
    }


def compute_model_roi(y_true: np.ndarray, y_pred_proba: np.ndarray,
                      bet_proba: np.ndarray, threshold: float = 0.0) -> float:
    """Compute ROI for bets above a model threshold.

    This is the primary optimization metric for Optuna tuning.

    Args:
        y_true: True labels
        y_pred_proba: Model predicted probabilities
        bet_proba: Baseline implied probabilities
        threshold: Minimum prediction - bet_proba margin to bet

    Returns:
        ROI as float (e.g., 0.05 = 5% ROI)
    """
    margin = y_pred_proba - bet_proba
    mask = margin > threshold
    if mask.sum() == 0:
        return -1.0

    bp = np.clip(bet_proba[mask], 0.01, 0.99)
    roi = float(y_true[mask].sum() / bp.sum()) - 1
    return roi
