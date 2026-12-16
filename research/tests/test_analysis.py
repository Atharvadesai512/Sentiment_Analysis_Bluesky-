import unittest
import numpy as np
import pandas as pd
from research.analysis.make_tables import aligned,calculate,OLD
from research.analysis.bootstrap import clusters,estimate
from research.analysis.paired_tests import holm,dm
from research.benchmark_study import evaluate
from research.guard import verify
from research.sampling import clean,write_once
import tempfile,json
from pathlib import Path


class Integrity(unittest.TestCase):
    def test_calendar_and_pairing(self):
        f=pd.read_csv(OLD/"predictions.csv")
        labels=["vader","roberta"]
        t=calculate(f,["weather","music"],labels)
        self.assertEqual(len(t["table4"]),8)
        self.assertTrue(t["table4"].p.isna().all())
        self.assertEqual(len(t["daily"]),64)
        with self.assertRaises(ValueError):
            aligned(f.iloc[1:],labels)
        f.loc[0,"actual"]+=1
        with self.assertRaises(ValueError):
            aligned(f,labels)

    def test_finite_clusters(self):
        labels=np.repeat(np.arange(10),[1,2]*5)
        plan=clusters(labels)
        self.assertEqual(estimate(np.ones(len(labels)),plan)[:2],(1,1))
        self.assertTrue(np.isnan(estimate(np.ones(len(labels)),plan)[2]))
        np.testing.assert_allclose(holm([.02,.04,.001,np.nan],4),[.06,.08,.004,np.nan],equal_nan=True)
        hours=pd.date_range("2026-01-01",periods=10,freq="2D",tz="UTC")
        d=np.arange(10,dtype=float)
        z,_=dm(hours,d)
        self.assertAlmostEqual(z,d.sum()/np.linalg.norm(d-d.mean()))

    def test_invalid_answer(self):
        metrics=evaluate([0,1,2],[0,1,3])
        self.assertEqual(metrics["invalid"],1)
        self.assertAlmostEqual(metrics["macro_f1"],2/3)

    def test_sampling(self):
        h=pd.Timestamp("2026-12-01T14:00Z")
        rec=dict(uri="abc",text="a clean test post",created_at=h.isoformat(),repost=False,langs=["en"])
        rows,diag=clean([rec,rec,dict(rec,uri="b"),dict(rec,langs=["de"]),dict(rec,repost=True),
                         dict(rec,created_at=(h+pd.Timedelta(minutes=1)).isoformat())],h)
        self.assertEqual(len(rows),1)
        self.assertEqual(len(clean([dict(rec,langs=["EN-gb"])],h)[0]),1)
        self.assertEqual(len(clean([dict(rec,langs=["eng"])],h)[0]),0)
        for k in ["duplicate_text","duplicate_uri","wrong_lang","wrong_time","repost"]:
            self.assertEqual(diag[k],1)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"r.json"
            write_once(p,{"val":1})
            write_once(p,{"val":2})
            self.assertEqual(json.loads(p.read_text())["val"],1)
