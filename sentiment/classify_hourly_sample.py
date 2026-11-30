"""Resume VADER and cached RoBERTa classification for collected hourly samples."""
import os,sqlite3,sys,hashlib
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
os.environ.setdefault('USE_TF','0')
ROOT=Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'venv/Lib/site-packages'))
import torch
from transformers import AutoTokenizer,AutoModelForSequenceClassification
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

DB=ROOT/'data/forecast_extension/hourly_sample.sqlite'
MODEL='cardiffnlp/twitter-roberta-base-sentiment-latest'

def main():
    torch.set_num_threads(4)
    tokenizer=AutoTokenizer.from_pretrained(MODEL,local_files_only=True)
    model=AutoModelForSequenceClassification.from_pretrained(MODEL,local_files_only=True).eval()
    print('Model revision:',model.config._commit_hash,flush=True)
    vader=SentimentIntensityAnalyzer()
    with sqlite3.connect(DB,timeout=60) as db:
        db.execute('CREATE TABLE IF NOT EXISTS predictions(uri TEXT PRIMARY KEY, vader TEXT, roberta TEXT, revision TEXT)')
        posts=db.execute('SELECT uri,text,created_at FROM posts WHERE length(trim(text))>=10').fetchall()
        by_hour=defaultdict(list)
        for uri,text,created in posts:
            hour=datetime.fromisoformat(created.replace('Z','+00:00')).astimezone(timezone.utc).replace(minute=0,second=0,microsecond=0)
            by_hour[hour].append((hashlib.sha256(uri.encode()).digest(),uri,text))
        selected=[(uri,text) for group in by_hour.values() for _,uri,text in sorted(group)[:6]]
        done={x[0] for x in db.execute('SELECT uri FROM predictions')}
        rows=[r for r in selected if r[0] not in done]
        print('Selected at most 6 posts per hour, by SHA-256 of URI:',len(selected),flush=True)
        print('Posts to classify:',len(rows),flush=True)
        for offset in range(0,len(rows),32):
            batch=rows[offset:offset+32];texts=[r[1] for r in batch]
            with torch.inference_mode():
                inputs=tokenizer(texts,padding=True,truncation=True,max_length=128,return_tensors='pt')
                ids=model(**inputs).logits.argmax(dim=1).tolist()
            output=[]
            for (uri,text),idx in zip(batch,ids):
                s=vader.polarity_scores(text)['compound'];v='negative' if s<=-.05 else 'positive' if s>=.05 else 'neutral'
                output.append((uri,v,model.config.id2label[idx].lower(),model.config._commit_hash))
            db.executemany('INSERT OR IGNORE INTO predictions VALUES (?,?,?,?)',output);db.commit()
            if (offset//32)%20==0:print(f'Classified {min(offset+32,len(rows))}/{len(rows)}',flush=True)
    print('Finished.',flush=True)

if __name__=='__main__':main()
