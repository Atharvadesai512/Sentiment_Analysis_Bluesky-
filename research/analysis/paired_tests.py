"""Signed-rank, gap-aware HAC and multiplicity correction."""
import numpy as np
import pandas as pd
from scipy.stats import norm,wilcoxon


def signed(daily):
    x=np.round(np.asarray(daily),12)
    if len(x)<7 or not np.any(x):
        return np.nan
    return float(wilcoxon(x[x!=0],alternative="two-sided",method="approx").pvalue)


def dm(hours,delta,lag=24):
    """Unobserved gaps contribute no lag pairs and do not collapse distance."""
    idx=pd.DatetimeIndex(hours)
    if idx.has_duplicates or not idx.is_monotonic_increasing:
        raise ValueError("Unordered or duplicate hours")
    if len(idx.normalize().unique())<10:
        return np.nan,np.nan
    d=np.asarray(delta,dtype=float)
    centered=pd.Series(d-d.mean(),index=idx).asfreq("h",fill_value=0.).to_numpy()
    var=centered@centered
    for k in range(1,min(lag+1,len(centered))):
        var+=2*(1-k/(lag+1))*(centered[k:]@centered[:-k])
    if var<=1e-20:
        return np.nan,np.nan
    z=d.sum()/np.sqrt(var)
    return z,2*norm.sf(abs(z))


def holm(p,planned):
    a=np.asarray(p,dtype=float)
    order=np.argsort(a)
    if planned<len(a):
        raise ValueError("Invalid test family")
    adjusted=np.full(len(a),np.nan)
    prev=0.
    for rank,i in enumerate(order):
        if np.isfinite(a[i]):
            prev=max(prev,min(1.,a[i]*(planned-rank)))
            adjusted[i]=prev
    return adjusted
