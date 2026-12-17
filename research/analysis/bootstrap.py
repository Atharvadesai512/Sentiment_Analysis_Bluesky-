"""Day-cluster resampling of the hour-weighted estimand."""
import numpy as np


def clusters(days, draws=10000):
    labels,idx=np.unique(days,return_inverse=True)
    n=len(labels)
    rng=np.random.default_rng(42)
    weights=rng.multinomial(n,np.full(n,1/n),size=draws)
    return labels,idx,weights


def estimate(x, plan, side="two"):
    """Interval and centered bootstrap tail area, resampling full UTC days."""
    labels,idx,weights=plan
    x=np.asarray(x,dtype=float)
    if len(x)!=len(idx) or not np.isfinite(x).all():
        raise ValueError("Invalid resampling input")
    sums=np.bincount(idx,weights=x)
    counts=np.bincount(idx)
    obs=x.mean()
    if len(labels)<10:
        return np.nan,np.nan,np.nan
    draws=(weights@sums)/(weights@counts)
    lo,hi=np.quantile(draws,[.025,.975])
    if np.ptp(draws)<1e-14:
        return lo,hi,np.nan
    null=draws-obs
    extreme=null>=obs if side=="greater" else np.abs(null)>=abs(obs)
    return lo,hi,(1+np.count_nonzero(extreme))/(1+len(null))
