"""Nested sample-size and simple exponential-smoothing forecast experiment."""
from pathlib import Path
import hashlib
import json
import sqlite3
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data/forecast_extension/hourly_sample.sqlite'
OUT = ROOT / 'research/sample_size_smoothing'
sys.path.append(str(ROOT / 'venv/Lib/site-packages'))
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

SIZES = (2, 4, 6, 12, 'all')
SEEDS = (11, 23, 37, 41, 53)
HORIZONS = (1, 3, 6, 24)
SMOOTHING = (.01, .03, .05, .10, .20, .40, .60, .80, 1.0)


def exponential_levels(y, valid, alpha):
    """At position i return level after data through i-1; reset at gaps."""
    result = np.full(len(y), np.nan)
    level = np.nan
    for i in range(len(y)):
        result[i] = level
        if valid[i]:
            level = y[i] if np.isnan(level) else alpha * y[i] + (1-alpha) * level
        else:
            level = np.nan
    return result


def eligible(valid, origins, horizon):
    return [i for i in origins if i+horizon-1 < len(valid)
            and valid[i-24:i].all() and valid[i+horizon-1]]


def main():
    with sqlite3.connect(DB) as connection:
        requests = pd.read_sql_query('SELECT * FROM hours', connection)
        posts = pd.read_sql_query('SELECT uri,created_at,text FROM posts', connection)
    index = pd.date_range('2026-11-01', '2026-11-29', inclusive='left', freq='h', tz='UTC')
    requests['hour'] = pd.to_datetime(requests.start, utc=True)
    requests = requests.set_index('hour').reindex(index)
    posts['time'] = pd.to_datetime(posts.created_at, format='ISO8601', utc=True, errors='coerce')
    posts = posts.dropna(subset=['time', 'text'])
    posts = posts[posts.text.str.strip().str.len() >= 10].copy()
    posts['hour'] = posts.time.dt.floor('h')
    sentiment = SentimentIntensityAnalyzer()
    score = posts.text.map(lambda x: sentiment.polarity_scores(x)['compound'])
    posts['score'] = np.select([score <= -.05, score >= .05], [-1, 1], 0)
    full = posts.groupby('hour').score.agg(['mean','size']).reindex(index)
    # All sizes use the same observations and forecast origins. At least six
    # available posts are required; 12 means up to 12 when fewer are available.
    valid = (requests.success.eq(1) & requests.partial.eq(0) & full['size'].ge(6)).to_numpy()
    validation_start, test_start = 14*24, 22*24
    traces, predictions, choices = [], [], {}
    for seed in SEEDS:
        posts['order'] = posts.uri.map(lambda u: hashlib.sha256(f'{seed}:{u}'.encode()).hexdigest())
        ordered = posts.sort_values(['hour','order']).copy()
        for size in SIZES:
            chosen = ordered if size == 'all' else ordered.groupby('hour', sort=False).head(size)
            aggregate = chosen.groupby('hour').score.agg(['mean','size']).reindex(index)
            values = aggregate['mean'].to_numpy()
            for i in np.flatnonzero(valid):
                traces.append({'seed': seed, 'sample_size': str(size), 'timestamp_utc': index[i].isoformat(),
                               'sample_posts': int(aggregate['size'].iloc[i]), 'available_posts': int(full['size'].iloc[i]),
                               'sample_score': values[i], 'full_minute_score': full['mean'].iloc[i],
                               'is_test': bool(i >= test_start)})
            for horizon in HORIZONS:
                val = eligible(valid, range(validation_start, test_start-horizon+1), horizon)
                test = eligible(valid, range(test_start, len(index)-horizon+1), horizon)
                if not val or not test:
                    raise ValueError('No eligible validation or test origins')
                levels = {alpha: exponential_levels(values, valid, alpha) for alpha in SMOOTHING}
                scores = {alpha: float(np.mean([abs(levels[alpha][i]-values[i+horizon-1]) for i in val]))
                          for alpha in SMOOTHING}
                selected = min(SMOOTHING, key=lambda a: scores[a])
                choices[f'{seed}/{size}/{horizon}'] = {'alpha': selected,
                    'validation_mae': {str(k): v for k,v in scores.items()}}
                for i in test:
                    target = i+horizon-1
                    available_prior = values[:i][valid[:i]]
                    estimates = {'simple_exponential_smoothing': levels[selected][i],
                                 'last_value': values[i-1], 'previous_day': values[target-24],
                                 'trailing_mean_24': float(values[i-24:i].mean()),
                                 'historical_mean': float(available_prior.mean())}
                    for method, estimate in estimates.items():
                        predictions.append({'seed': seed, 'sample_size': str(size), 'horizon_hours': horizon,
                            'origin_utc': index[i].isoformat(), 'target_utc': index[target].isoformat(),
                            'actual': values[target], 'method': method, 'prediction': estimate})
    traces = pd.DataFrame(traces)
    predictions = pd.DataFrame(predictions)
    OUT.mkdir(parents=True, exist_ok=True)
    traces.to_csv(OUT/'sampled_series.csv', index=False)
    predictions.to_csv(OUT/'predictions.csv', index=False)
    measurement = []
    for (size,seed), g in traces[traces.is_test].groupby(['sample_size','seed']):
        delta = g.sample_score-g.full_minute_score
        measurement.append({'sample_size':size,'seed':seed,'test_hours':len(g),
                            'mean_posts':float(g.sample_posts.mean()),
                            'reference_mae':float(delta.abs().mean()),
                            'reference_rmse':float(np.sqrt(np.mean(delta**2))),
                            'reference_bias':float(delta.mean())})
    measurement = pd.DataFrame(measurement)
    measurement.to_csv(OUT/'sample_error_by_seed.csv', index=False)
    performance = []
    for (size,seed,horizon,method), g in predictions.groupby(['sample_size','seed','horizon_hours','method']):
        e=g.prediction-g.actual
        performance.append({'sample_size':size,'seed':seed,'horizon_hours':horizon,'method':method,
                            'n':len(g),'mae':float(e.abs().mean()),'rmse':float(np.sqrt(np.mean(e**2)))})
    performance = pd.DataFrame(performance)
    performance.to_csv(OUT/'forecast_metrics_by_seed.csv', index=False)
    performance.groupby(['sample_size','horizon_hours','method']).agg(
        n=('n','first'), mean_mae=('mae','mean'), min_mae=('mae','min'), max_mae=('mae','max'),
        mean_rmse=('rmse','mean')).reset_index().to_csv(OUT/'forecast_metrics_summary.csv',index=False)
    measurement.groupby('sample_size').agg(test_hours=('test_hours','first'),mean_posts=('mean_posts','mean'),
        mean_reference_mae=('reference_mae','mean'),min_reference_mae=('reference_mae','min'),
        max_reference_mae=('reference_mae','max')).reset_index().to_csv(OUT/'sample_error_summary.csv',index=False)
    metadata = {'period_utc':'2026-11-01 through 2026-11-28',
        'scope':'VADER scores for the first minute of each UTC hour only; the all-post score is a reference within this collected minute, not ground truth or full-hour coverage.',
        'sizes':'Nested deterministic hash samples of 2, 4, 6, up to 12, and all posts; five seed-specific orderings. The five replicates share posts and hours and are not independent datasets.',
        'seeds':list(SEEDS),'smoothing_grid':list(SMOOTHING),'horizons_hours':list(HORIZONS),
        'split':{'train':'Nov 1–14','validation':'Nov 15–22','test':'Nov 23–28'},
        'forecast_protocol':'Simple exponential smoothing level resets after missing hours. Smoothing parameter selected by validation MAE per seed, size and horizon, then fixed. Rolling test origins use only past observations. Baselines use identical origins.',
        'common_mask':'Every size uses hours with >=6 eligible posts and successful requests without a cursor; at most 12 means fewer when 6–11 are available. The 24 prior hours and target must be eligible; no imputation.',
        'warnings':['The test was already inspected in prior experiments: this analysis is exploratory, not a fresh holdout.',
                    'Sampling-error reference is the collected minute, not true sentiment or all posts in an hour.',
                    'All sizes share the same hours and many posts; seed ranges are sensitivity, not confidence intervals.',
                    'Classifier labels are not human ground truth; search recall is unknown.',
                    'No inference from errors across different sample sizes alone: they forecast different noisy targets.'],
        'eligible_hours':int(valid.sum()),'posts_after_cleaning':len(posts),'selection':choices}
    (OUT/'protocol.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Sample approximation to all posts in the collected minute:')
    print(measurement.groupby('sample_size').reference_mae.agg(['mean','min','max']).to_string())
    print('\nOne-hour forecast MAE (mean across five dependent samples):')
    print(performance[performance.horizon_hours.eq(1)].groupby(['sample_size','method']).mae.mean().unstack().round(4).to_string())

if __name__ == '__main__':
    main()
