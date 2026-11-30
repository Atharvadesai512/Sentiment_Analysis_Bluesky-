"""One-hour-ahead walk-forward forecasting of existing hourly sentiment outputs."""
from pathlib import Path
import hashlib
import json
import platform

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'research/temporal/sentiment_h.csv'
OUT = ROOT / 'research/forecast'
INITIAL_TRAIN = 192
VALID_END = 264
LAGS = (1, 2, 3, 6, 12, 24)
ALPHAS = (0.001, 0.01, 0.1, 1.0, 10.0)


def features(values, index):
    """Construct predictors strictly from observations before index."""
    return np.array([values[index - lag] for lag in LAGS] +
                    [np.mean(values[index - 3:index]), np.mean(values[index - 6:index])], dtype=float)


def ridge_forecast(values, index, alpha):
    """Refit standardized ridge using examples with known targets before index."""
    indices = np.arange(max(LAGS), index)
    x = np.vstack([features(values, i) for i in indices])
    y = values[indices]
    mean = x.mean(axis=0)
    std = x.std(axis=0)
    std[std < 1e-12] = 1
    z = (x - mean) / std
    design = np.column_stack([np.ones(len(z)), z])
    penalty = np.eye(design.shape[1]) * alpha
    penalty[0, 0] = 0
    weights = np.linalg.solve(design.T @ design + penalty, design.T @ y)
    current = np.r_[1.0, (features(values, index) - mean) / std]
    return float(np.clip(current @ weights, -1, 1))


def metrics(rows):
    errors = rows.prediction.to_numpy() - rows.actual.to_numpy()
    return {'n': int(len(errors)), 'mae': float(np.abs(errors).mean()),
            'rmse': float(np.sqrt(np.mean(errors ** 2))),
            'bias': float(errors.mean())}


def run():
    source = pd.read_csv(SOURCE)
    records, choices, next_forecasts = [], {}, []
    for model in ('RoBERTa', 'VADER', 'BiLSTM'):
        frame = source[source.model == model].copy()
        frame['time'] = pd.to_datetime(frame.period_start_utc, utc=True)
        frame = frame.sort_values('time').reset_index(drop=True)
        if len(frame) != 336 or not (frame.time.diff().dropna() == pd.Timedelta(hours=1)).all():
            raise ValueError(f'{model} must have 336 consecutive hourly observations')
        values = frame.net_sentiment.to_numpy(dtype=float)
        if not np.isfinite(values).all() or (np.abs(values) > 1).any():
            raise ValueError(f'{model} has missing or invalid sentiment values')
        validation = {}
        for alpha in ALPHAS:
            errors = [abs(ridge_forecast(values, i, alpha) - values[i])
                      for i in range(INITIAL_TRAIN, VALID_END)]
            validation[str(alpha)] = float(np.mean(errors))
        best = min(ALPHAS, key=lambda a: validation[str(a)])
        choices[model] = {'selected_alpha': best, 'validation_mae_by_alpha': validation}
        next_forecasts.append({'series': model,
                               'forecast_timestamp_utc': (frame.time.iloc[-1] + pd.Timedelta(hours=1)).isoformat(),
                               'forecast_net_sentiment': ridge_forecast(values, len(values), best),
                               'model': 'ridge_lagged', 'last_observation_utc': frame.time.iloc[-1].isoformat()})
        for i in range(INITIAL_TRAIN, len(values)):
            predictions = {'last_value': values[i-1], 'previous_day': values[i-24],
                           'trailing_mean_3': float(values[i-3:i].mean()),
                           'ridge_lagged': ridge_forecast(values, i, best)}
            for name, prediction in predictions.items():
                records.append({'series': model, 'timestamp_utc': frame.time.iloc[i].isoformat(),
                                'split': 'validation' if i < VALID_END else 'test',
                                'method': name, 'actual': values[i], 'prediction': prediction,
                                'target_uncapped': bool(frame.fully_observed_uncapped.iloc[i])})
    results = pd.DataFrame(records)
    summary = []
    for key, part in results.groupby(['series', 'split', 'method']):
        for subset, sample in [('all', part), ('uncapped_target_hours', part[part.target_uncapped])]:
            if len(sample):
                summary.append(dict(zip(['series','split','method'], key)) | {'subset': subset} | metrics(sample))
    OUT.mkdir(parents=True, exist_ok=True)
    results.to_csv(OUT / 'predictions.csv', index=False)
    pd.DataFrame(next_forecasts).to_csv(OUT / 'next_hour_forecasts.csv', index=False)
    pd.DataFrame(summary).to_csv(OUT / 'metrics.csv', index=False)
    protocol = {'task':'one-hour-ahead forecast of model-assigned hourly net sentiment',
                'source':str(SOURCE.relative_to(ROOT)), 'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                'series_hours':336, 'initial_training_hours':192, 'validation_hours':72, 'test_hours':72,
                'evaluation':'expanding-window one-step-ahead; refit after each newly observed hour; actual preceding test hours are available at subsequent origins; not a 72-hour fixed-origin forecast',
                'lag_hours':list(LAGS), 'rolling_means':[3,6], 'candidate_alphas':list(ALPHAS),
                'selection':'alpha selected using validation MAE separately for each series; no test tuning',
                'models':choices, 'python':platform.python_version(), 'numpy':np.__version__, 'pandas':pd.__version__,
                'limitations':['short, 14-day corpus and 72-hour test', 'forecasts model outputs, not verified public sentiment',
                               'target-hour uncapped subset is retrospective, not known at prediction time',
                               'cap hits and search sampling bias remain; excluded target hours may still influence model history',
                               'no external forecast intervals or long-term generalization established']}
    (OUT / 'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n',encoding='utf-8')
    print(pd.DataFrame(summary).query("split == 'test' and subset == 'all'").to_string(index=False))


if __name__ == '__main__':
    run()
