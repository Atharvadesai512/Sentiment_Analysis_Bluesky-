import unittest
import numpy as np
import pandas as pd
from research.windows import eligible, history_matrix, scores, ranked, ridge_at
from research.analysis.metrics import errors, ratio


class TestWindows(unittest.TestCase):
    def setUp(self):
        self.t = pd.date_range("2026-01-01", periods=55, freq="h", tz="UTC")
        self.ok = np.ones(len(self.t), dtype=bool)

    def test_past_only(self):
        y = np.arange(len(self.t),dtype=float)
        np.testing.assert_array_equal(history_matrix(y,[27])[0,0],np.arange(3,27))
        ix = eligible(self.t,[self.ok])
        y = np.sin(y)
        pred = ridge_at(y,y.copy(),ix,35)
        y[35:] = 999
        self.assertAlmostEqual(pred, ridge_at(y,y.copy(),ix,35))
        with self.assertRaises(ValueError):
            ridge_at(y,y,ix,24)

    def test_same_target(self):
        posts = [{"uri":f"{i:02}", "created_at":self.t[0]+pd.Timedelta(seconds=(16-i)//2)} for i in range(17)]
        twelve=ranked(posts[::-1])[:12]
        self.assertEqual([p["uri"] for p in twelve[:6]],["15","16","13","14","11","12"])
        self.assertEqual(ranked(posts)[:6],twelve[:6])
        observed=[(int(p["uri"])%3)-1 for p in twelve]
        self.assertEqual(scores(observed)["actual"],np.mean(observed))
        self.assertEqual(scores(observed)["six"],np.mean(observed[:6]))
        self.assertEqual(ranked(posts),ranked(posts[::-1]))
        labels = [-1]*6+[1]*6+[0]*5
        data = scores(labels)
        self.assertEqual(data,dict(six=-1,twelve=0,actual=0))
        self.assertEqual(scores(labels,8)["actual"],-0.5)
        self.assertTrue(np.isnan(scores(labels[:11])["actual"]))
        with self.assertRaises(ValueError):
            ranked(posts*2)

    def test_intersection(self):
        a,b = self.ok.copy(),self.ok.copy()
        a[1]=False
        b[28]=False
        np.testing.assert_array_equal(eligible(self.t,[a,b]), [26,27,53,54])
        with self.assertRaises(ValueError):
            eligible(self.t.delete(3),[a[:-1]])

    def test_metrics(self):
        result = errors([1,2],[2,0])
        self.assertEqual(result["mae"],1.5)
        self.assertAlmostEqual(result["rmse"],np.sqrt(2.5))
        self.assertTrue(np.isnan(ratio(1,0)))
        with self.assertRaises(ValueError):
            errors([1,2],[3])
