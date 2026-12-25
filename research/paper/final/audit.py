"""Post hoc descriptive checks. Only the frozen historical experiment is read."""
from pathlib import Path
from collections import defaultdict
from statistics import mean
from datetime import datetime
import json, hashlib, math, csv
out=Path(__file__).resolve().parent
root=out.parents[1]
src=root/'experiments/shared_target_exploratory'
def read(path):
    with path.open(encoding='utf8',newline='') as stream:
        return list(csv.DictReader(stream))
def save(file,records):
    with (out/file).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=records[0],lineterminator='\n')
        w.writeheader()
        w.writerows(records)
def audit():
    for f,digest in json.loads((src/'manifest.json').read_text())['sha256'].items():
        assert hashlib.sha256((src/f).read_bytes()).hexdigest()==digest, f
    data=read(src/'predictions.csv')
    assert len(data)==704
    groups=defaultdict(dict)
    targets=defaultdict(set)
    for row in data:
        assert row['topic']=='weather'
        c,m,h,k=row['classifier'],row['method'],row['hour'],int(row['posts'])
        assert h[:10]==row['day'] and k in (6,12)
        key=c,m,h
        assert k not in groups[key]
        y,p=map(float,(row['actual'],row['prediction']))
        assert math.isfinite(y) and math.isfinite(p)
        targets[c,h].add(y)
        groups[key][k]=abs(y-p)
    hours=sorted({t for c,m,t in groups})
    assert len(hours)==44 and len(targets)==88 and all(len(v)==1 for v in targets.values())
    daily=[]
    rows=[]
    base=read(src/'overall.csv')
    for c in ['vader','roberta']:
        for m in ['timestral','chronos2','ridge','last_value']:
            pairs=[groups[c,m,t] for t in hours]
            deltas=[p[6]-p[12] for p in pairs]
            mae={k:mean(p[k] for p in pairs) for k in (6,12)}
            rmse={k:math.sqrt(mean(p[k]**2 for p in pairs)) for k in (6,12)}
            for k in (6,12):
                old,=[r for r in base if r['method']==m and r['classifier']==c and int(r['posts'])==k]
                assert abs(float(old['mae'])-mae[k]) < 1e-12
                assert abs(float(old['rmse'])-rmse[k]) < 1e-12
            days=sorted({h[:10] for h in hours})
            by_day=[]; leave=[]
            for d in days:
                a=[x for x,h in zip(deltas,hours) if h[:10]==d]
                leave.append(mean(x for x,h in zip(deltas,hours) if h[:10]!=d))
                by_day.append(mean(a))
                daily.append(dict(classifier=c,method=m,day=d,n=len(a),delta=mean(a),omit_delta=leave[-1]))
            rows.append(dict(classifier=c,method=m,n=len(pairs),mae6=mae[6],mae12=mae[12],rmse6=rmse[6],rmse12=rmse[12],
                 delta=mean(deltas),percent=100*mean(deltas)/mae[6],equal_day=mean(by_day),
                 leave_min=min(leave),leave_max=max(leave),wins=sum(x>1e-12 for x in deltas),
                 ties=sum(abs(x)<=1e-12 for x in deltas),losses=sum(x< -1e-12 for x in deltas)))
    save('paired_audit.csv',rows);save('day_audit.csv',daily)
    return rows
if __name__=='__main__':
    for r in audit():print(r['classifier'],r['method'],*(round(r[k],7) for k in ('delta','equal_day','leave_min','leave_max','wins','ties','losses')))
