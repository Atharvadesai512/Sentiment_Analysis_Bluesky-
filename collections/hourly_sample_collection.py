"""Collect a fixed one-minute sample per hour with explicit request coverage."""
import argparse,json,sqlite3,time
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError,URLError

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data/forecast_extension/hourly_sample.sqlite'
URL='https://api.bsky.app/xrpc/app.bsky.feed.searchPosts'

def collect(hour):
    stop=hour+timedelta(minutes=1)
    params={'q':'AI','lang':'en','sort':'latest','limit':100,'since':hour.isoformat(),'until':stop.isoformat()}
    for attempt in range(3):
        try:
            with urlopen(URL+'?'+urlencode(params),timeout=20) as response:d=json.load(response)
            break
        except (HTTPError,URLError,TimeoutError,ValueError) as e:
            if attempt==2:return hour,[],False,True,str(e)[:140]
            time.sleep(2**attempt)
    posts=[]
    for item in d.get('posts',[]):
        rec=item.get('record',{});uri=item.get('uri');t=rec.get('createdAt')
        if not uri or not t:continue
        try:dt=datetime.fromisoformat(t.replace('Z','+00:00'))
        except ValueError:continue
        if hour<=dt<stop:posts.append((uri,t,datetime.now(timezone.utc).isoformat(),rec.get('text',''),'AI'))
    return hour,posts,True,bool(d.get('cursor')) or len(d.get('posts',[]))>=100,''

def main():
    p=argparse.ArgumentParser();p.add_argument('--start',required=True);p.add_argument('--end',required=True);p.add_argument('--workers',type=int,default=3);a=p.parse_args()
    start=datetime.fromisoformat(a.start).replace(tzinfo=timezone.utc);end=datetime.fromisoformat(a.end).replace(tzinfo=timezone.utc)
    if not start<end<=datetime.now(timezone.utc) or end-start>timedelta(days=31) or not 1<=a.workers<=4:raise ValueError('Invalid date range or worker count')
    DB.parent.mkdir(parents=True,exist_ok=True);db=sqlite3.connect(DB)
    db.executescript('CREATE TABLE IF NOT EXISTS posts(uri TEXT PRIMARY KEY,created_at TEXT,collected_at TEXT,text TEXT,query TEXT);CREATE TABLE IF NOT EXISTS hours(start TEXT PRIMARY KEY,success INTEGER,partial INTEGER,returned INTEGER,error TEXT);')
    done={r[0] for r in db.execute('SELECT start FROM hours WHERE success=1 AND partial=0')}
    todo=[start+timedelta(hours=i) for i in range(int((end-start).total_seconds()/3600)) if (start+timedelta(hours=i)).isoformat() not in done]
    print('Requests:',len(todo),flush=True)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for n, future in enumerate(as_completed([pool.submit(collect,h) for h in todo]),1):
            hour,posts,success,partial,error=future.result()
            db.executemany('INSERT OR IGNORE INTO posts VALUES (?,?,?,?,?)',posts)
            db.execute('INSERT OR REPLACE INTO hours VALUES (?,?,?,?,?)',(hour.isoformat(),int(success),int(partial),len(posts),error));db.commit()
            if n%24==0 or not success or partial:print(f'{n}/{len(todo)} hour={hour.isoformat()} success={success} partial={partial} posts={len(posts)} {error}',flush=True)
    print('Finished. Unique posts:',db.execute('SELECT count(*) FROM posts').fetchone()[0],flush=True);db.close()

if __name__=='__main__':main()
