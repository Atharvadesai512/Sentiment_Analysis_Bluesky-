"""Exercise the actual recovery job offline. No network access or real post data."""
from contextlib import chdir, redirect_stdout
from datetime import timedelta
from io import BytesIO, StringIO
import json
from types import SimpleNamespace
from pathlib import Path
import tempfile
from textwrap import dedent
from types import ModuleType
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from research.cloud import worker

WORKFLOWS=Path(__file__).resolve().parents[2]/".github/workflows"


class Recovery(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.job=ModuleType("recovery")
        src=(WORKFLOWS/"bluesky-recovery.yml").read_text(encoding="utf-8")
        original=(WORKFLOWS/"bluesky-72h.yml").read_text(encoding="utf-8")
        for text in (src,original):
            self.assertIn("group: bluesky-72h-20261218",text)
            self.assertIn("cancel-in-progress: false",text)
            self.assertIn("permissions:\n  actions: read\n", text)
        def key(text):
            return dedent(text.split("PUBLIC_PEM: |\n")[1].split("        shell:")[0])
        self.assertEqual(key(src),key(original))
        code=dedent(src.split("<<'PY'\n")[1].split("\n          PY\n")[0])
        exec(compile(code,"recovery","exec"),self.job.__dict__)
        for attr in ("START","END","TOPICS","DIGEST","PREFIX","MAGIC","HOST"):
            self.assertEqual(getattr(self.job,attr),getattr(worker,attr))
        self.job.urlopen=lambda *a,**kw: self.fail("Unexpected network request")
        self.env=dict(GITHUB_SHA="c"*40,PUBLIC_PEM=key(src),GITHUB_RUN_ID="200",
                      GITHUB_RUN_ATTEMPT="1",GITHUB_OUTPUT="out",GITHUB_STEP_SUMMARY="summary")
        self.fetched=[]
        def fetch(i,meta):
            self.fetched.append(i)
            return [{"posts":[],"provenance":meta}]
        self.job.fetch=fetch

    def run_pass(self,stamp,mask):
        self.job.now=lambda:stamp
        self.job.inventory=lambda:[(1,mask)]
        with chdir(self.temp.name), patch.object(self.job,"os",SimpleNamespace(environ=self.env,urandom=self.job.os.urandom)), redirect_stdout(StringIO()):
            self.job.main()
            return Path("out").read_text() if Path("out").exists() else ""

    def test_recover_and_idle(self):
        stamp=worker.START+timedelta(hours=7,minutes=51)
        out=self.run_pass(stamp,(1<<36)-1)
        self.assertEqual(sorted(self.fetched),list(range(36,48)))
        self.assertIn(worker.PREFIX+format(((1<<12)-1)<<36,"0108x"),out)
        self.fetched.clear()
        self.run_pass(stamp,(1<<48)-1)
        self.assertFalse(self.fetched)

    def test_final_bundle_and_transient_failure(self):
        archive=BytesIO()
        with ZipFile(archive,"w") as stream:
            stream.writestr("100-1.bin",b"fixture ciphertext")
        with patch.object(self.job,"read_artifact",side_effect=[TimeoutError(),archive.getvalue()]),patch("time.sleep"):
            out=self.run_pass(worker.END-timedelta(minutes=9),(1<<431)-1)
        self.assertEqual(self.fetched,[431])
        self.assertIn("bundle=bsky72-final-432-200-1",out)
        self.assertEqual(len(list(Path(self.temp.name,"bundle").glob("*.bin"))),2)

    def test_recovery_deadline_and_skip_existing_bundle(self):
        self.job.get_artifact=lambda _:json.dumps(dict(artifacts=[dict(name="bsky72-final-432-100-1",
                                               expired=False,workflow_run=dict(head_branch="main"))]))
        self.assertNotIn("bundle=",self.run_pass(worker.END,(1<<432)-1))
        self.run_pass(worker.END+timedelta(hours=12),0)
        self.assertFalse(self.fetched)

    def test_full_calendar_after_dropped_triggers(self):
        mask=0
        for minutes in (313,501,710,961,1384,2001,2543,2855,3371,3519,4210,4264,4311):
            slots=self.job.due(worker.START+timedelta(minutes=minutes),mask)
            self.assertTrue(all(0<=i<432 and i//6*60+5<=minutes for i in slots))
            for slot in slots:
                self.assertFalse((1<<slot)&mask)
                mask|=1<<slot
        self.assertEqual(mask.bit_count(),432)
