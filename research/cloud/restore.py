"""Restore sealed batches safely. Never writes outside the study's private snapshot folder."""
import gzip
import json
from pathlib import Path
import re
import sys
from datetime import datetime,timedelta
from zipfile import ZipFile
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from research.cloud.worker import START,END,TOPICS,MAGIC,DIGEST
from research.common import R,CONFIG,sha
from research.guard import verify,D
from research.sampling import key,write_once,coverage


def unseal(data,private):
    width=private.key_size//8
    if not data.startswith(MAGIC) or len(data)>15000000:
        raise ValueError("Unknown or oversized envelope")
    data=data[len(MAGIC):]
    session=private.decrypt(data[:width],padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),
                            algorithm=hashes.SHA256(),label=MAGIC))
    raw=AESGCM(session).decrypt(data[width:width+12],data[width+12:],MAGIC)
    return json.loads(gzip.decompress(raw))


def check(item,run):
    h=datetime.fromisoformat(item["hour"])
    t=item["topic"]
    stamp=datetime.fromisoformat(item["fetched"])
    if t not in TOPICS or not START<=h<END or h.minute or h.second or h.microsecond or h.utcoffset()!=timedelta(0):
        raise ValueError("Invalid topic-hour")
    if stamp<h+timedelta(minutes=5) or stamp>=END+timedelta(hours=13):
        raise ValueError("Invalid retrieval time")
    meta=item["provenance"]
    if meta["config_sha256"]!=DIGEST or meta["run"]!=run or not re.fullmatch("[a-f0-9]{40}",meta["git_commit"]):
        raise ValueError("Invalid provenance")
    if "error" in item:
        if item["attempt"] not in range(1,5):
            raise ValueError("Unexpected attempt")
    else:
        expected=dict(q=t,lang="en",limit=100,sort="latest",since=h.isoformat(),
                      until=(h+timedelta(minutes=1)).isoformat())
        if item["query"]!=expected or not isinstance(item["posts"],list) or len(item["posts"])>100:
            raise ValueError("Query mismatch")
        delayed=stamp>=h+timedelta(hours=1)
        if item["backfilled"]!=delayed or any(p["backfilled"]!=delayed for p in item["posts"]):
            raise ValueError("Backfill mismatch")
    return h


def restore(paths):
    cfg,_=verify()
    if D.exists() or sha(CONFIG)!=DIGEST:
        raise RuntimeError("Snapshot imports locked")
    private=serialization.load_pem_private_key((R/"data/processed/private/cloud/recipient.pem").read_bytes(),None)
    all_rows=[]
    for path in paths:
        with ZipFile(path) as z:
            if len(z.infolist())>250:
                raise ValueError("Unexpected archive size")
            for e in z.infolist():
                if not re.fullmatch(r"[0-9]+-[0-9]+\.bin",e.filename) or e.file_size>15000000:
                    raise ValueError("Expected only encrypted batches")
                run=e.filename[:-4]
                for item in unseal(z.read(e),private):
                    h=check(item,run)
                    dest=key(cfg,item["topic"],h)
                    if "error" in item:
                        dest=dest.with_suffix(f".{run}-{item['attempt']}.error.json")
                    all_rows.append((dest,item))
    if not all_rows:
        raise ValueError("No encrypted snapshots")
    for dest,item in sorted(all_rows,key=lambda pair:pair[1]["fetched"]):
        write_once(dest,item)
    coverage(CONFIG)


if __name__=="__main__":
    restore([Path(arg) for arg in sys.argv[1:]])
