"""One-hour samples, nested arms and a single target per classifier."""
import numpy as np
import pandas as pd


def ranked(posts: list[dict]) -> list[dict]:
    uris = [p["uri"] for p in posts]
    if len(uris) != len(set(uris)):
        raise ValueError("Deduplicate before ranking")
    def order(p):
        stamp=pd.Timestamp(p["created_at"])
        if stamp.tzinfo is None or pd.isna(stamp):
            raise ValueError("A valid timezone-aware creation timestamp is required")
        return stamp.tz_convert("UTC"),p["uri"]
    return sorted(posts,key=order)


def scores(ordered_labels, target_n: int = 12) -> dict:
    """Compute both inputs and one shared outcome from the same ranked list."""
    y = np.asarray(ordered_labels, dtype=float)[:max(12,target_n)]
    if len(y) < max(12,target_n) or not np.isin(y, [-1,0,1]).all():
        return dict(six=np.nan, twelve=np.nan, actual=np.nan)
    return dict(six=y[:6].mean(), twelve=y[:12].mean(), actual=y[:target_n].mean())


def eligible(hours, masks, history=24) -> np.ndarray:
    """Intersect before rolling. Missing calendar hours must be explicitly represented."""
    index = pd.DatetimeIndex(hours)
    if not len(index) or not index.equals(pd.date_range(index[0], periods=len(index), freq="h")):
        raise ValueError("Expected sorted complete hourly grid")
    valid = np.asarray(masks)
    if valid.dtype != bool or valid.ndim != 2 or valid.shape[1] != len(index) or not valid.shape[0]:
        raise ValueError("One boolean mask per series required")
    joint = valid.all(axis=0)
    return np.flatnonzero(pd.Series(joint).rolling(history+1).sum().eq(history+1))


def history_matrix(values, origins) -> np.ndarray:
    if any(i<24 or i>=len(values) for i in origins):
        raise ValueError("Incomplete history or missing target")
    return np.stack([values[i-24:i] for i in origins]).astype("float32")[:,None,:]


def ridge_at(y, actual, valid_origins, i):
    from sentiment.forecast_sampled_28days import ridge, feat
    earlier = [j for j in valid_origins if j < i]
    if not earlier:
        raise ValueError("No earlier outcomes")
    return ridge(np.stack([feat(y,j) for j in earlier]), np.asarray(actual)[earlier], feat(y,i), 10)
