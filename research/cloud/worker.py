"""Runs embedded in a single GitHub workflow. No checkout, secrets or plaintext files."""
import gzip
import io
import json
import os
from pathlib import Path
import re
import time
from datetime import datetime,timedelta,timezone
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
import zipfile

import cryptography
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

START=datetime(2026,12,18,tzinfo=timezone.utc)
END=START+timedelta(hours=72)
TOPICS=["weather","news","game","work","life","art"]
DIGEST="107eae7edb9e27caf4eabe1461f49b3bfba22f6084ebb5fc1de8ccde24b93726"
PREFIX="bsky72-"+DIGEST[:8]+"-"
MAGIC=b"BSKY72-1"
HOST="https://api.bsky.app/xrpc/app.bsky.feed.searchPosts"


def now():
    return datetime.now(timezone.utc)


def seal(batch,public):
    key=AESGCM.generate_key(bit_length=256)
    nonce=os.urandom(12)
    rsa=serialization.load_pem_public_key(public)
    wrapped=rsa.encrypt(key,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=MAGIC))
    plain=gzip.compress(json.dumps(batch,ensure_ascii=False).encode())
    return MAGIC+wrapped+nonce+AESGCM(key).encrypt(nonce,plain,MAGIC)


def get_artifact(path):
    api="https://api.github.com/repos/"+os.environ["GITHUB_REPOSITORY"]+"/actions/artifacts"
    req=Request(api+path)
    req.add_unredirected_header("Authorization","Bearer "+os.environ["GH_TOKEN"])
    with urlopen(req,timeout=30) as response:
        return response.read(16000000)


def inventory():
    batches=[]
    for page in range(1,11):
        records=json.loads(get_artifact("?per_page=100&page="+str(page)))["artifacts"]
        for item in records:
            match=re.fullmatch(PREFIX+r"([0-9a-f]{108})-[0-9]+-[0-9]+",item["name"])
            if match and not item["expired"] and item["workflow_run"]["head_branch"]=="main":
                batches.append((item["id"],int(match[1],16)))
        if len(records)<100:
            break
    return sorted(batches)


def fetch(slot,meta):
    topic=TOPICS[slot%6]
    hour=START+timedelta(hours=slot//6)
    args=dict(q=topic,lang="en",sort="latest",limit=100,since=hour.isoformat(),
              until=(hour+timedelta(minutes=1)).isoformat())
    result=[]
    for attempt in range(4):
        time.sleep(.4)
        try:
            with urlopen(HOST+"?"+urlencode(args),timeout=20) as f:
                data=json.load(f)
            if not isinstance(data.get("posts"),list):
                raise ValueError()
            stamp=now()
            delayed=stamp>=hour+timedelta(hours=1)
            rows=[]
            for p in data["posts"]:
                record=p.get("record",{})
                rows.append(dict(uri=p.get("uri"),created_at=record.get("createdAt"),text=record.get("text"),
                    langs=record.get("langs"),repost=record.get("$type")=="app.bsky.feed.repost"
                    or p.get("reason",{}).get("$type","").endswith("reasonRepost"),backfilled=delayed))
            result.append(dict(topic=topic,hour=hour.isoformat(),query=args,fetched=stamp.isoformat(),
                         posts=rows,partial=bool(data.get("cursor")) or len(rows)>=100,
                         backfilled=delayed,provenance=meta))
            return result
        except (OSError,ValueError,TypeError,AttributeError) as exc:
            code=getattr(exc,"code",0)
            result.append(dict(topic=topic,hour=hour.isoformat(),attempt=attempt+1,fetched=now().isoformat(),
                        error=type(exc).__name__+str(code),provenance=meta))
            delay=2**(attempt+1)
            if isinstance(exc,HTTPError) and code==429:
                val=exc.headers.get("Retry-After","")
                delay=max(delay,int(val) if val.isdigit() else 60)
            if attempt<3 or code==429:
                time.sleep(delay)
    return result


def due(stamp,mask):
    return [i for i in range(432) if not (mask>>i)&1 and START+timedelta(hours=i//6,minutes=5)<=stamp]


def main():
    public=os.environ["PUBLIC_PEM"].encode()
    stamp=now()
    run=os.environ["GITHUB_RUN_ID"]+"-"+os.environ["GITHUB_RUN_ATTEMPT"]
    meta=dict(git_commit=os.environ["GITHUB_SHA"],config_sha256=DIGEST,seed=42,utc=stamp.isoformat(),
              run=run,limitation="Model-generated targets. Coverage only.",crypto=cryptography.__version__)
    if stamp>=END+timedelta(hours=12):
        print("Closed. No requests.")
        return
    previous=inventory()
    mask=0
    for _,bits in previous:
        mask|=bits
    if stamp<START:
        assert seal([{"self_test":True}],public).startswith(MAGIC)
        print("Encryption and inventory OK. Waiting for December 18 UTC. No posts requested.")
        return
    pending=due(stamp,mask)
    out=Path("sealed")
    out.mkdir(exist_ok=True)
    batch=[]
    bits=0
    for i in sorted(pending,key=lambda i:-(i//6)):
        if (now()-stamp).total_seconds()>850:
            break
        records=fetch(i,meta)
        batch.extend(records)
        if "posts" in records[-1]:
            bits|=1<<i
    if batch:
        (out/(run+".bin")).write_bytes(seal(batch,public))
    count=(mask|bits).bit_count()
    print("UTC",stamp.isoformat(),"fetched",bits.bit_count(),"total",count,"of 432, failures",
          sum("error" in p for p in batch))
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:
        print("batch="+PREFIX+format(bits,"0108x")+"-"+run if batch else "batch=",file=f)
    if stamp>=END:
        merged=Path("bundle")
        merged.mkdir(exist_ok=True)
        for artifact,_ in previous:
            with zipfile.ZipFile(io.BytesIO(get_artifact("/"+str(artifact)+"/zip"))) as z:
                for entry in z.infolist():
                    if re.fullmatch(r"[0-9]+-[0-9]+\.bin",entry.filename) and entry.file_size<15000000:
                        (merged/entry.filename).write_bytes(z.read(entry))
        for file in out.glob("*.bin"):
            (merged/file.name).write_bytes(file.read_bytes())
        if any(merged.glob("*.bin")):
            with open(os.environ["GITHUB_OUTPUT"],"a") as f:
                print("bundle=bsky72-final-"+str(count)+"-"+run,file=f)
    if count<len(due(stamp,0)):
        print("::warning::Some due slots are missing. The next pass retries missing requests.")


if __name__=="__main__":
    main()
