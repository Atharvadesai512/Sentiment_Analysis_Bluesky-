"""Pre-freeze negative controls. No new study forecasts are run here."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import pandas as pd
from research import guard
from research.common import sha
from research.checkpoints import check_calendar,check_files


class GateChecks(unittest.TestCase):
    def test_incomplete_study_cannot_collect(self):
        with TemporaryDirectory() as td:
            cfg=Path(td)/"protocol.json"
            cfg.write_text('{"status":"draft","start":null,"end":null}')
            with patch.object(guard,"CONFIG",cfg):
                with self.assertRaisesRegex(RuntimeError,"locked"):
                    guard.verify()

    def test_snapshot_tampering(self):
        with TemporaryDirectory() as td:
            folder=Path(td)
            result=folder/"file.csv"
            result.write_text("n,value\n1,1\n")
            cfg=folder/"config.json"
            cfg.write_text("{}")
            meta=dict(config_sha256=sha(cfg),sha256={result.name:sha(result)})
            (folder/"manifest.json").write_text(json.dumps(meta))
            check_files(folder,[result.name],cfg)
            result.write_text("n,value\n1,2\n")
            with self.assertRaises(ValueError):
                check_files(folder,[result.name],cfg)

    def test_same_length_shifted_calendar_is_rejected(self):
        dates=pd.date_range("2027-01-01",periods=25,freq="h",tz="UTC")
        cfg=dict(start=dates[0].isoformat(),end=dates[-1].isoformat(),topics=["test"])
        df=pd.DataFrame(dict(topic="test",hour=dates[:-1]))
        check_calendar(df,cfg)
        df.hour=dates[1:]
        with self.assertRaises(ValueError):
            check_calendar(df,cfg)

    def test_report_required(self):
        from datetime import datetime,timezone
        from unittest.mock import Mock
        future=Mock()
        future.fromisoformat=datetime.fromisoformat
        future.now.return_value=datetime(2027,1,10,tzinfo=timezone.utc)
        with TemporaryDirectory() as td,patch.object(guard,"D",Path(td)/"receipt.json"),patch.object(guard,"datetime",future):
            guard.D.write_text("{}")
            with self.assertRaisesRegex(RuntimeError,"reported"):
                guard.verify(True)
