"""Verify Workers ciphertext with the frozen Python reader and a temporary test key."""
from base64 import b64decode,b64encode
from datetime import timedelta
import json
from pathlib import Path
import subprocess
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from research.cloud.restore import unseal,check
from research.cloud.worker import DIGEST,START


class ImportTest(unittest.TestCase):
    def test_cross_runtime(self):
        private=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        key=private.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
        script="""
          import {collect,START} from './collector.mjs';
          const db={prepare(){return {bind(...args){return args}}},async batch(statements) {
            if(Array.isArray(statements[0])) { console.log(statements[0][6]); return; }
            return [{results:[]},{results:[]}];
          }};
          const config=JSON.parse(process.argv[1]);
          await collect({...config,DB:db},START+360000,
             async()=>Response.json({posts:[{uri:"fixture",record:{text:"synthetic 🐦",createdAt:"2026-12-18T00:00:07Z"}}]}),
             ()=>START+361000);
        """
        args=dict(RECIPIENT=b64encode(key).decode(),REVISION="a"*40,DIGEST=DIGEST)
        data=subprocess.check_output(["node","--input-type=module","-e",script,json.dumps(args)],
            cwd=Path(__file__).parent,text=True,encoding="utf-8").splitlines()[0]
        record,=unseal(b64decode(data),private)
        self.assertEqual(check(record,record["provenance"]["run"]),START)
        self.assertEqual(record["posts"][0]["text"],"synthetic 🐦")


if __name__=="__main__":
    unittest.main()
