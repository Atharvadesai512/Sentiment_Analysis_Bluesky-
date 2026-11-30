"""Collect non-destructive, resumable historical search windows for research."""
import argparse
import json
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'data/forecast_extension'
URL = 'https://api.bsky.app/xrpc/app.bsky.feed.searchPosts'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', required=True, help='inclusive UTC date YYYY-MM-DD')
    parser.add_argument('--end', required=True, help='exclusive UTC date YYYY-MM-DD')
    parser.add_argument('--max-pages', type=int, default=5)
    args = parser.parse_args()
    start = datetime.fromisoformat(args.start).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(args.end).replace(tzinfo=timezone.utc)
    if not start < end <= datetime.now(timezone.utc) or end-start > timedelta(days=31):
        raise ValueError('Use a completed UTC period of at most 31 days')
    DEST.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DEST / 'collection.sqlite')
    db.execute('CREATE TABLE IF NOT EXISTS posts(uri TEXT PRIMARY KEY, created_at TEXT, collected_at TEXT, text TEXT, query TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS windows(start TEXT PRIMARY KEY, end TEXT, success INTEGER, pages INTEGER, returned INTEGER, valid INTEGER, truncated INTEGER, error TEXT)')
    current = start
    while current < end:
        stop = min(current + timedelta(minutes=15), end)
        key = current.isoformat()
        if db.execute('SELECT success FROM windows WHERE start=?', (key,)).fetchone() == (1,):
            current = stop
            continue
        cursor = None
        seen_cursors = set()
        pages = returned = valid = 0
        success = False
        truncated = False
        error = ''
        try:
            for _ in range(args.max_pages):
                params = {'q':'AI','lang':'en','sort':'latest','limit':100,'since':key,'until':stop.isoformat()}
                if cursor:
                    params['cursor'] = cursor
                for attempt in range(3):
                    try:
                        with urlopen(URL + '?' + urlencode(params), timeout=30) as response:
                            payload = json.load(response)
                        break
                    except HTTPError as exc:
                        if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                            raise
                        time.sleep(min(30, 2 ** (attempt + 1)))
                posts = payload.get('posts', [])
                pages += 1
                returned += len(posts)
                for post in posts:
                    record = post.get('record', {})
                    created = record.get('createdAt')
                    uri = post.get('uri')
                    if not created or not uri:
                        continue
                    timestamp = datetime.fromisoformat(created.replace('Z', '+00:00'))
                    if current <= timestamp < stop:
                        db.execute('INSERT OR IGNORE INTO posts VALUES (?,?,?,?,?)',
                                   (uri,created,datetime.now(timezone.utc).isoformat(),record.get('text',''),'AI'))
                        valid += 1
                cursor = payload.get('cursor')
                if not cursor or not posts:
                    success = True
                    break
                if cursor in seen_cursors:
                    truncated = True
                    error = 'repeated cursor'
                    break
                seen_cursors.add(cursor)
                time.sleep(.2)
            else:
                truncated = bool(cursor)
                success = True  # Request succeeded; coverage remains flagged as truncated.
                error = 'page limit reached' if truncated else ''
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as exc:
            error = f'{type(exc).__name__}: {str(exc)[:200]}'
            if pages:
                # Retain the first page but never call it complete coverage.
                success = True
                truncated = True
        db.execute('INSERT OR REPLACE INTO windows VALUES (?,?,?,?,?,?,?,?)',
                   (key,stop.isoformat(),int(success),pages,returned,valid,int(truncated),error))
        db.commit()
        print(f'{key} success={success} pages={pages} returned={returned} valid={valid} truncated={truncated} {error}',flush=True)
        if not success and pages == 0:
            print('Stopping after failed request; rerun to resume.',flush=True)
            break
        current = stop
        time.sleep(.2)
    print('Unique posts:', db.execute('SELECT COUNT(*) FROM posts').fetchone()[0], flush=True)
    db.close()


if __name__ == '__main__':
    main()
