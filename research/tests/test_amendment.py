"""Synthetic fixtures only. No network, live texts, model loads or live result writes."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import numpy as np
import pandas as pd
from research import monitor,sampling
from research.analysis.extension import diagnostics,noise,blocks,eligibility,joint
from research.analysis.make_tables import calculate
from research.common import CONFIG
from research.forecast import run_series
from research.validation import select,sheet,resolve,metrics
from test_pipeline import Synthetic


def setup_frame():
    hours=pd.date_range("2026-12-18",periods=300,tz="UTC",freq="h")
    g=pd.DataFrame(dict(topic="news",hour=hours,usable=20,backfilled=False))
    g.loc[40,"backfilled"]=True
    rng=np.random.default_rng(42)
    for c in ["vader","roberta"]:
        a=rng.integers(-1,2,size=(len(hours),20))
        g[c+"_labels"]=[json.dumps(row.tolist()) for row in a]
        for field,n in [("six",6),("twelve",12),("actual",12),("target16",16)]:
            g[c+"_"+field]=a[:,:n].mean(axis=1)
    return g


class Amended(unittest.TestCase):
    def setUp(self):
        self.cfg=json.loads(CONFIG.read_text())
        self.names=self.cfg["classifiers"]
        self.cfg["bootstrap"]["draws"]=200
        self.cfg["noise"]["draws"]=30

    def test_joint_blocks_noise(self):
        data=setup_frame()
        f,_,_=run_series(data,self.names,Synthetic())
        from research.windows import ridge_at
        row=f.query("classifier=='vader' and method=='ridge' and posts==6").iloc[12]
        self.assertAlmostEqual(row.prediction,ridge_at(data.vader_six.to_numpy(),data.vader_actual.to_numpy(),
                                np.arange(24,len(data)),37))
        self.assertEqual(f[f.backfilled].window_id.nunique(),25)
        self.cfg["start"]=data.hour.iloc[0].isoformat()
        self.cfg["end"]=(data.hour.iloc[0]+pd.Timedelta(days=21)).isoformat()
        result=diagnostics(f,self.cfg)
        self.assertEqual(len(result["primary"]),3)
        self.assertEqual(result["primary"].joint_p.nunique(),1)
        self.assertEqual(result["topic_status"].eligible.sum(),1)
        self.assertEqual(len(result["block_intervals"]),33)
        frames=noise(f,data,self.cfg)
        self.assertEqual(len(frames["split_half"]),2)
        self.assertEqual(len(frames["noise_comparison"]),8)
        other,_,_=run_series(data,self.names,Synthetic(),threshold=16,target=16)
        self.assertFalse(other.actual.equals(f.actual))
        self.assertTrue(other.groupby(["window_id","classifier"]).actual.nunique().eq(1).all())
        f.loc[f.classifier=="roberta","actual"]=0.
        self.assertFalse(eligibility(f,["news"],self.names).eligible.any())
        self.assertTrue(calculate(f,["news"],self.names)["table4"].p.isna().all())
        self.assertEqual(diagnostics(f,self.cfg)["primary"].decision[0],"unavailable")

    def test_degenerate_and_calendar(self):
        clock=pd.date_range("2026-12-18",periods=504,freq="h",tz="UTC")
        x=np.ones((12,3))
        t=clock[::42]
        self.assertTrue(joint(t,x,list("abc"),100).joint_p.isna().all())
        b=blocks(t[:1],x[:1],clock,12,200)
        self.assertTrue(0<len(b)<200)
        np.testing.assert_array_equal(b,1)
        with self.assertRaises(ValueError):
            blocks(t,x,clock[1:],24)

    def test_blinding_and_conflicts(self):
        rows=[dict(topic=t,uri=t+str(j),text="=untrusted"+str(j),vader="negative",
                   roberta="positive" if j<100 else "negative") for t in self.cfg["topics"] for j in range(150)]
        g=select(rows,self.cfg)
        self.assertEqual(len(g),480)
        self.assertEqual((g.stratum=="random").sum(),240)
        self.assertTrue(g.text.str.startswith("'").all())
        with TemporaryDirectory() as td:
            path=Path(td)/"copy.csv"
            sheet(g,path,42)
            annot=pd.read_csv(path)
            self.assertEqual(list(annot),["id","text","label"])
            annot["label"]="positive"
            annot.to_csv(path,index=False)
            g["a"]=sheet(g,path,42)
            g["b"]=g.a.copy()
            g.loc[0,"b"]="negative"
            adjud=Path(td)/"conflicts.csv"
            g["gold"],state=resolve(g,adjud)
            self.assertEqual(state,"pending adjudication")
            self.assertEqual(len(pd.read_csv(adjud)),1)
            scores=metrics(g,self.cfg["topics"])
            self.assertEqual(scores["agreement"].query("topic=='overall' and sample=='combined'").used.iloc[0],479)
            self.assertEqual(len(scores["confusion"]),84)

    def test_collector_retry_idempotent(self):
        cfg=self.cfg
        hour=pd.Timestamp("2020-01-01T01:00Z")
        mock=HTTPError("test",429,"",{"Retry-After":"8"},None)
        response=BytesIO(json.dumps(dict(posts=[dict(uri="test",record={})])).encode())
        with TemporaryDirectory() as td,patch.object(sampling,"RAW",Path(td)),patch.object(
            sampling,"urlopen",side_effect=[mock,response]) as request,patch.object(
            sampling,"wait_slot") as wait,patch.object(sampling.time,"sleep"):
            self.assertEqual(sampling.fetch(cfg,"news",hour,{}),"success")
            wait.assert_any_call(8)
            self.assertEqual(sampling.fetch(cfg,"news",hour,{}),"cached")
            self.assertEqual(request.call_count,2)
            snap=json.loads(sampling.key(cfg,"news",hour).read_text())
            self.assertTrue(snap["backfilled"] and snap["posts"][0]["backfilled"])

    def test_coverage_due_and_reuse(self):
        cfg=self.cfg
        meta=dict(git_commit="fixture",config_sha256="test",seed=42,limitation="fixture",utc="time",lock_sha256="test")
        with TemporaryDirectory() as td,patch.object(sampling,"RAW",Path(td)),patch.object(monitor,"alert") as alert:
            path=Path(td)
            frame=pd.DataFrame([r for r,_ in sampling.read_samples(cfg,"news")])
            now=frame.hour.iloc[27]
            frame.loc[:25,"usable"]=12
            frame.loc[:25,"status"]="complete"
            monitor.report(cfg,frame,now,path,meta)
            row=pd.read_csv(path/"coverage.csv").iloc[0]
            self.assertEqual((row.due,row.evaluated,row.missing),(27,1,1))
            alert.assert_called_once()
            self.assertEqual(len(pd.read_csv(path/"daily.csv")),2)

    def test_report_fixture(self):
        from research.analysis import make_figures,make_tables
        from research.common import sha,manifest
        data=setup_frame().iloc[:45].copy()
        f,c,e=run_series(data,self.names,Synthetic())
        with TemporaryDirectory() as td:
            root=Path(td)
            src=root/"forecasts/main"
            health=root/"data/coverage"
            proc=root/"data/processed"
            for path in (src,health,proc):
                path.mkdir(parents=True)
            data.to_csv(proc/"hourly.csv",index=False)
            for name,frame in dict(predictions=f,eligibility=c,inclusion=e).items():
                frame.to_csv(src/(name+".csv"),index=False)
            manifest(src,freeze="fixture",hourly_sha256=sha(proc/"hourly.csv"))
            pd.DataFrame(dict(topic=["news"])).to_csv(health/"coverage.csv",index=False)
            pd.DataFrame(dict(topic="news",hour_utc=range(24),share12=1.)).to_csv(health/"time_of_day.csv",index=False)
            manifest(health)
            with patch.object(make_tables,"R",root),patch.object(make_tables,"NEW",src.parent),patch.object(
                make_figures,"R",root),patch("research.guard.verify",return_value=(self.cfg,"fixture")):
                folder=make_tables.build()
                make_figures.build_figures(folder,"short_exploratory","main")
                self.assertEqual(len(list(root.rglob("*.png"))),4)
                self.assertIn("config_sha256",pd.read_csv(folder/"table4.csv"))
                self.assertIn("git_commit",pd.read_csv(folder/"primary.csv"))
                self.assertEqual(pd.read_csv(folder/"primary.csv").decision[0],"unavailable")
