"""Collect hourly search data by recursively dividing capped time intervals.

No cursor calls, credentials or overwrite of earlier collections. A successful,
cursor-free response is recorded as API-exhausted, not complete population coverage.
"""
import argparse
import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / 'data/forecast_extension/adaptive.sqlite'
URL = 'https://api.bsky.app/xrpc/app.bsky.feed.searchPosts'
MIN_SECONDS = 15


def search(start, end, attempts=4):
    q=urlencode({'q':'AI','lang':'en','sort':'latest','limit':100,
                 'since':start.isoformat(),'until':end.isoformat()})
    for attempt in range(attempts):
        try:
            with urlopen(URL+'?'+q,timeout=30) as response:
                return json.load(response)
        except (HTTPError, URLError, TimeoutError) as error:
            if isinstance(error,HTTPError) and error.code not in (429,500,502,503,504):
                raise
            if attempt==attempts-1: raise
            time.sleep(2**attempt)


def collect_hour(start):
    stack=[(start,start+timedelta(hours=1))]
    records={}; leaves=[]; requests=0
    while stack:
        a,b=stack.pop()
        try:
            data=search(a,b);requests+=1
            posts=data.get('posts',[])
            needs_split=bool(data.get('cursor')) or len(posts)>=100
            if needs_split and (b-a).total_seconds()>MIN_SECONDS:
                mid=a+(b-a)/2
                stack.extend([(mid,b),(a,mid)])
                continue
            for p in posts:
                rec=p.get('record',{});created=rec.get('createdAt');uri=p.get('uri')
                if not uri or not created:continue
                try:t=datetime.fromisoformat(created.replace('Z','+00:00'))
                except ValueError:continue
                if a<=t<b:
                    records[uri]=(uri,created,datetime.now(timezone.utc).isoformat(),rec.get('text',''),'AI')
            leaves.append((a.isoformat(),b.isoformat(),len(posts),int(needs_split),''))
        except (URLError,HTTPError,TimeoutError,ValueError) as e:
            leaves.append((a.isoformat(),b.isoformat(),0,1,str(e)[:160]))
    return start,records,leaves,requests


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--start',required=True);parser.add_argument('--end',required=True)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args();start=datetime.fromisoformat(args.start).replace(tzinfo=timezone.utc);end=datetime.fromisoformat(args.end).replace(tzinfo=timezone.utc)
    if not start<end<=datetime.now(timezone.utc) or end-start>timedelta(days=31) or not 1<=args.workers<=4:raise ValueError('Invalid interval or workers')
    DATABASE.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DATABASE)
    db.executescript('CREATE TABLE IF NOT EXISTS posts(uri TEXT PRIMARY KEY,created_at TEXT,collected_at TEXT,text TEXT,query TEXT); CREATE TABLE IF NOT EXISTS hours(start TEXT PRIMARY KEY, requests INTEGER,leaf_count INTEGER,partial_leaves INTEGER,posts INTEGER); CREATE TABLE IF NOT EXISTS leaves(start TEXT PRIMARY KEY,end TEXT,returned INTEGER,partial INTEGER,error TEXT);')
    completed={x[0] for x in db.execute('SELECT start FROM hours WHERE partial_leaves=0')}
    hours=[start+timedelta(hours=i) for i in range(int((end-start).total_seconds()/3600)) if (start+timedelta(hours=i)).isoformat() not in completed]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(collect_hour,t) for t in hours]):
            hour,records,leaves,requests=future.result();partial=sum(x[3] for x in leaves)
            db.executemany('INSERT OR IGNORE INTO posts VALUES (?,?,?,?,?)',records.values())
            db.executemany('INSERT OR REPLACE INTO leaves VALUES (?,?,?,?,?)',leaves)
            db.execute('INSERT OR REPLACE INTO hours VALUES (?,?,?,?,?)',(hour.isoformat(),requests,len(leaves),partial,len(records)))
            db.commit();print(f'{hour.isoformat()} requests={requests} leaves={len(leaves)} partial={partial} posts={len(records)}',flush=True)
    print('Unique posts:',db.execute('SELECT count(*) FROM posts').fetchone()[0],flush=True)
    db.close()

if __name__=='__main__':main()
