"""End-to-end synthetic checks without any post download or real private key."""
from datetime import timedelta
from io import BytesIO
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from research.cloud import worker,restore
from research.common import CONFIG,sha
from research.sampling import grid


class ThreeDay(TestCase):
    def test_calendar(self):
        cfg=json.loads(CONFIG.read_text())
        self.assertEqual(worker.DIGEST,sha(CONFIG))
        self.assertEqual(worker.TOPICS,cfg["topics"])
        self.assertEqual(grid(cfg)[0],worker.START)
        self.assertEqual(grid(cfg)[-1]+timedelta(hours=1),worker.END)
        self.assertEqual(len(grid(cfg))-24-1,47)
        self.assertLess(47,cfg["min_inference_windows"])
        self.assertEqual(worker.due(worker.START+timedelta(minutes=4),0),[])
        self.assertEqual(worker.due(worker.START+timedelta(minutes=5),7),[3,4,5])
        self.assertEqual(len(worker.due(worker.END,0)),432)
        self.assertEqual(worker.due(worker.END,(1<<432)-1),[])

    def test_roundtrip_tampering_and_immutable_import(self):
        priv=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        pub=priv.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
        meta=dict(config_sha256=worker.DIGEST,git_commit="a"*40,run="21-1")
        with patch.object(worker,"now",return_value=worker.START+timedelta(minutes=10)),patch.object(
            worker,"urlopen",return_value=BytesIO(b'{"posts":[{"uri":"test","record":{"text":"secret-fixture"}}]}')):
            records=worker.fetch(0,meta)
        payload=worker.seal(records,pub)
        self.assertNotIn(b"secret-fixture",payload)
        self.assertEqual(restore.unseal(payload,priv),records)
        with self.assertRaises(InvalidTag):
            restore.unseal(payload[:-1]+bytes([payload[-1]^1]),priv)
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            dest=folder/"data/processed/private/cloud"
            dest.mkdir(parents=True)
            (dest/"recipient.pem").write_bytes(priv.private_bytes(serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
            archive=folder/"fake.zip"
            with ZipFile(archive,"w") as z:
                z.writestr("21-1.bin",payload)
            with patch.object(restore,"R",folder),patch.object(restore,"D",folder/"D.json"),patch(
                    "research.sampling.RAW",folder/"raw"),patch.object(restore,"coverage"),patch.object(
                    restore,"verify",return_value=(json.loads(CONFIG.read_text()),"fixture")):
                restore.restore([archive])
                file=next((folder/"raw").rglob("*.json"))
                before=file.stat().st_mtime_ns
                restore.restore([archive])
                self.assertEqual(before,file.stat().st_mtime_ns)
                self.assertEqual(json.loads(file.read_text()),records[0])
                with ZipFile(archive,"w") as z:
                    z.writestr("../21-1.bin",payload)
                with self.assertRaises(ValueError):
                    restore.restore([archive])

    def test_inventory_ignores_other_runs(self):
        tag=worker.PREFIX+format(31,"0108x")+"-98-1"
        item=dict(name=tag,id=5,expired=False,workflow_run=dict(head_branch="main"))
        with patch.object(worker,"get_artifact",return_value=json.dumps(dict(artifacts=[
                item,dict(item,expired=True),dict(item,name="other"),dict(item,workflow_run=dict(head_branch="test"))]))):
            self.assertEqual(worker.inventory(),[(5,31)])
