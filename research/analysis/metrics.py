"""Metrics on aligned forecasts."""
import numpy as np


def errors(actual, prediction) -> dict:
    a, b = map(lambda x: np.asarray(x, dtype=float), (actual, prediction))
    if a.ndim != 1 or a.shape != b.shape or not a.size or not np.isfinite([a,b]).all():
        raise ValueError("Need finite, aligned vectors")
    delta = a-b
    return dict(n=len(a), mae=float(np.abs(delta).mean()), rmse=float(np.sqrt(np.mean(delta**2))))


def ratio(numerator: float, denominator: float) -> float:
    return float(numerator / denominator) if denominator else np.nan
