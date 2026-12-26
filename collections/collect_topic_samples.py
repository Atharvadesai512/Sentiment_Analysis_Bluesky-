"""Resumable, per-topic, fixed-minute public Bluesky search collection."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]
DATABASE=ROOT/'data/forecast_extension/topic_samples.sqlite'
URL='https://api.bsky.app/xrpc/app.bsky.feed.searchPosts'


def fetch(topic,hour):
    end=hour+timedelta(minutes=1)
    params={'q':topic,'lang':'en','sort':'latest','limit':100,'since':hour.isoformat(),'until':end.isoformat()}
    for attempt in range(3):
        try:
            with urlopen(URL+'?'+urlencode(params),timeout=20) as response:
                data=json.load(response)
            break
        except (HTTPError,URLError,TimeoutError,ValueError) as exc:
            if attempt==2:return topic,hour,[],False,True,str(exc)[:160],0
            time.sleep(2**attempt)
    results=[]
    for post in data.get('posts',[]):
        record=post.get('record',{}); uri=post.get('uri');created=record.get('createdAt')
        if not uri or not created:continue
        try: timestamp=datetime.fromisoformat(created.replace('Z','+00:00'))
        except ValueError:continue
        if hour<=timestamp<end:
            results.append((topic,uri,created,datetime.now(timezone.utc).isoformat(),record.get('text','')))
    return topic,hour,results,True,bool(data.get('cursor')) or len(data.get('posts',[]))>=100,'',len(data.get('posts',[]))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--start',required=True);parser.add_argument('--end',required=True)
    parser.add_argument('--topics',nargs='+',required=True);parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args();start=datetime.fromisoformat(args.start).replace(tzinfo=timezone.utc);end=datetime.fromisoformat(args.end).replace(tzinfo=timezone.utc)
    if not start<end<=datetime.now(timezone.utc) or end-start>timedelta(days=31) or not 1<=args.workers<=4:raise ValueError('Invalid interval or workers')
    if any(not t.isascii() or not t.isalpha() for t in args.topics):raise ValueError('Use alphabetic ASCII topic terms')
    DATABASE.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DATABASE)
    db.executescript('CREATE TABLE IF NOT EXISTS posts(topic TEXT,uri TEXT,created_at TEXT,collected_at TEXT,text TEXT,PRIMARY KEY(topic,uri)); CREATE TABLE IF NOT EXISTS hours(topic TEXT,start TEXT,success INTEGER,partial INTEGER,returned_raw INTEGER,valid INTEGER,error TEXT,PRIMARY KEY(topic,start));')
    done={(x[0],x[1]) for x in db.execute('SELECT topic,start FROM hours WHERE success=1 AND partial=0')}
    work=[(topic,start+timedelta(hours=i)) for topic in args.topics for i in range(int((end-start).total_seconds()/3600)) if (topic,(start+timedelta(hours=i)).isoformat()) not in done]
    print('Requests:',len(work),flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for n,f in enumerate(as_completed([pool.submit(fetch,*item) for item in work]),1):
            topic,hour,posts,success,partial,error,raw=f.result()
            db.executemany('INSERT OR IGNORE INTO posts VALUES (?,?,?,?,?)',posts)
            db.execute('INSERT OR REPLACE INTO hours VALUES (?,?,?,?,?,?,?)',(topic,hour.isoformat(),int(success),int(partial),raw,len(posts),error));db.commit()
            if n%48==0 or not success or partial:print(f'{n}/{len(work)} {topic} {hour.isoformat()} success={success} partial={partial} raw={raw} valid={len(posts)} {error}',flush=True)
    for topic in args.topics:
        print(topic,'posts',db.execute('SELECT COUNT(*) FROM posts WHERE topic=?',(topic,)).fetchone()[0],flush=True)
    db.close()

if __name__=='__main__':main()
