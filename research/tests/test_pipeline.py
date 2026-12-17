import unittest
import pandas as pd
import numpy as np
from research.forecast import run_series
from research.analysis.make_tables import calculate


class Synthetic:
    def predict(self,x,counts):
        assert counts.shape==x.shape and x.shape[1:]==(1,24)
        return dict(timestral=x[:,0,-1],chronos2=x[:,0,-1])


class Pipeline(unittest.TestCase):
    def test_joint_and_alternate(self):
        times=pd.date_range("2026-10-10",periods=48,freq="h",tz="UTC")
        df=pd.DataFrame(dict(topic="weather",hour=times,usable=17))
        for lab in ["vader","roberta"]:
            for col in ("six","twelve","actual","target8"):
                df[lab+"_"+col]=0.2 if col=="target8" else 0.5
        df.loc[35,"roberta_six"]=np.nan
        p,c,e=run_series(df,["vader","roberta"],Synthetic(),target=8)
        self.assertEqual(c.forecast_windows[0],10)
        self.assertTrue(p.actual.eq(.2).all())
        self.assertTrue(p.loc[p.method=="last_value","prediction"].eq(.5).all())
        self.assertEqual(len(e),len(times))
        empty,_,_=run_series(df,["vader","roberta"],Synthetic(),threshold=20)
        self.assertTrue(empty.empty)

    def test_numerical_inference(self):
        from research.analysis.make_tables import OLD
        data=pd.read_csv(OLD/"predictions.csv")
        second=data.copy()
        shifted=pd.to_datetime(second.hour,utc=True)+pd.Timedelta(days=5)
        second["hour"]=shifted.astype(str)
        second["day"]=shifted.dt.strftime("%Y-%m-%d")
        third=second.copy()
        third["hour"]=(shifted+pd.Timedelta(days=5)).astype(str)
        third["day"]=third.hour.str[:10]
        t=calculate(pd.concat([data,second,third]),["weather","music"],["vader","roberta"])
        self.assertTrue(t["table4"].p_holm.notna().all())
        self.assertTrue(t["table3"].low.notna().all())
        self.assertEqual(len(t["rank_tests"]),24)
        self.assertEqual(len(t["interactions"]),16)
