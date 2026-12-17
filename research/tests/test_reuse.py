import unittest
import pandas as pd
from research.sampling import clean
from research.reuse import Reuse

class ReuseChecks(unittest.TestCase):
    def test_distinct_hours_and_first_eligible(self):
        raw,kept=Reuse(),Reuse()
        seen=set()
        for i,hour in enumerate(pd.date_range("2026-03-01",periods=3,freq="h",tz="UTC")):
            p=dict(uri="same",created_at=hour.isoformat(),text="testing sample",langs=["en"],repost=False)
            self.assertEqual(raw.observe(hour,[p,p]),int(i==1))
            rows,_=clean([p,p],hour,seen=seen)
            self.assertEqual(len(rows),int(i==0))
            self.assertEqual(kept.observe(hour,rows),0)
        self.assertEqual(len(raw.repeated),1)
