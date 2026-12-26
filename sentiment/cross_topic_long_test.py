"""Run an exploratory longer historical test using the cross-topic models.

Some test dates were previously inspected during the four-day analysis, so
this is a robustness analysis, not a new independent held-out experiment.
"""
from pathlib import Path
import pandas as pd
import cross_topic_forecast as forecast
import cross_topic_summary as summary

forecast.TEST = pd.Timestamp('2026-11-22', tz='UTC')
forecast.VALID = pd.Timestamp('2026-11-08', tz='UTC')
forecast.OUT = Path(__file__).resolve().parents[1] / 'research/cross_topic_long_test'
forecast.main()
summary.OUT = forecast.OUT
summary.main()
