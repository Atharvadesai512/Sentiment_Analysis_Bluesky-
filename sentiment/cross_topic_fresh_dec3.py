"""Evaluate the first completed hours after the prior cross-topic test.

Hyperparameter selection is deliberately left at the previous experiment's
November 29 cutoff. The 12-hour result is preliminary, not a multi-day test.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import cross_topic_forecast as forecast

root = Path(__file__).resolve().parents[1]
out = root / 'research/cross_topic_fresh_dec3'
fresh_start = pd.Timestamp('2026-12-03T00:00:00Z')
forecast.END = pd.Timestamp('2026-12-03T12:00:00Z')
forecast.OUT = out
# Keep the original selection cutoff and validation interval unchanged.
forecast.main()

pred = pd.read_csv(out / 'predictions.csv')
origin = pd.to_datetime(pred.origin_utc, utc=True)
target = pd.to_datetime(pred.target_utc, utc=True)
pred = pred[(origin >= fresh_start) & (target < forecast.END)].copy()
pred.to_csv(out / 'predictions.csv', index=False)
records = []
for (topic, horizon, method), group in pred.groupby(['topic', 'horizon_hours', 'method']):
    errors = group.prediction - group.actual
    records.append(dict(topic=topic, horizon_hours=horizon, method=method, n=len(group),
                        mae=float(errors.abs().mean()), rmse=float(np.sqrt((errors**2).mean())),
                        bias=float(errors.mean())))
pd.DataFrame(records, columns=['topic','horizon_hours','method','n','mae','rmse','bias']).to_csv(out / 'metrics.csv', index=False)
hourly = pd.read_csv(out / 'hourly_series.csv')
fresh = hourly[pd.to_datetime(hourly.hour_utc, utc=True) >= fresh_start]
coverage = fresh.groupby('topic').agg(hours_requested=('success','sum'),
                                       usable_hours=('usable','sum'),
                                       cleaned_posts=('size','sum')).reset_index()
coverage.to_csv(out / 'fresh_coverage.csv', index=False)
protocol = json.loads((out / 'protocol.json').read_text(encoding='utf-8'))
protocol.update(fresh_start_utc=fresh_start.isoformat(), fresh_end_exclusive_utc=forecast.END.isoformat(),
                prior_validation_cutoff_utc=forecast.TEST.isoformat(),
                limitations=['only 12 fresh hours, not a multi-day test',
                             'one-minute sample does not represent a full hour',
                             'successful search with no cursor does not guarantee complete coverage',
                             'VADER labels are a proxy, not verified Bluesky sentiment',
                             '24-hour forecasts cannot yet be scored'])
(out / 'protocol.json').write_text(json.dumps(protocol, indent=2), encoding='utf-8')
print('Fresh coverage:'); print(coverage.to_string(index=False))
print('Fresh forecast metrics:'); print(pd.DataFrame(records).query('horizon_hours == 1').to_string(index=False))
