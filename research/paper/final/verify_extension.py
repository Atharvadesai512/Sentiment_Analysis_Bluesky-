"""Independent replay from aggregate clock-hour counts and stored forecast records. Python 3.12."""
import hashlib, json, math
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from statistics import mean,stdev
from itertools import product
from audit import read,save,root,out
C=('vader','roberta')
M=('last_value','ridge','chronos2','timestral')
topics=('news','work','game','weather','life','art')
base=root/'experiments/shared_target_short_exploratory'
def audit_extension():
    coverage=read(out/'hour_counts.csv')
    assert len(coverage)==432 and sum(int(x['cleaned']) for x in coverage)==10118
    origin=datetime(2026,12,18,tzinfo=timezone.utc)
    output=[]; counts=[]
    for variant in ['main','target8','target16','strict20','no_backfill']:
        folder=base/variant
        manifest=json.loads((folder/'manifest.json').read_text())
        for name,digest in manifest['sha256'].items():
            assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest,name
        series=read(folder/'predictions.csv')
        points=defaultdict(dict);targets=defaultdict(set)
        expected={}
        for topic in topics:
            hours=sorted([r for r in coverage if r['topic']==topic],key=lambda x:x['hour'])
            assert [datetime.fromisoformat(r['hour']) for r in hours]==[origin+timedelta(hours=i) for i in range(72)]
            cutoff={'strict20':20,'target16':16}.get(variant,12)
            valid=[int(r['usable'])>=cutoff and (variant!='no_backfill' or r['backfilled']=='False') for r in hours]
            windows=[i for i in range(24,72) if all(valid[i-24:i+1])]
            for i in windows[1:]:
                expected[topic,hours[i]['hour']]=any(x['backfilled']=='True' for x in hours[i-24:i+1])
            counts.append(dict(variant=variant,topic=topic,usable=sum(valid),windows=len(windows),cases=len(windows[1:]),
                dec19=sum(i<48 for i in windows[1:]),dec20=sum(i>=48 for i in windows[1:])))
        assert len(series)==len(expected)*16
        for r in series:
            t,h,c,m,k=r['topic'],r['hour'],r['classifier'],r['method'],int(r['posts'])
            assert c in C and m in M and k in (6,12) and r['day']==h[:10]
            assert r['backfilled']==str(expected[t,h]) and r['variant']==variant
            y,p=float(r['actual']),float(r['prediction'])
            assert math.isfinite(y) and math.isfinite(p)
            x=abs(y-p)
            assert abs(x-float(r['ae']))<1e-12 and abs(x*x-float(r['se']))<1e-12
            targets[t,h,c].add(y)
            assert k not in points[t,h,c,m]
            points[t,h,c,m][k]=x
        assert all(len(v)==1 for v in targets.values()) and len(targets)==len(expected)*2
        assert all(set(v)=={6,12} for v in points.values())
        if variant=='main':
            assert all(expected.values()) and len(expected)==84
            main_hours=set(expected)
        if variant=='target8':assert set(expected)==main_hours
        for t,d in product((*topics,'all'),('all','2026-12-19','2026-12-20')):
            a=[(u,h) for u,h in expected if t in ('all',u) and d in ('all',h[:10])]
            if not a:continue
            for c,m in product(C,M):
                vals=[points[u,h,c,m] for u,h in a]
                y=[next(iter(targets[u,h,c])) for u,h in a]
                v,w=[mean(r[k] for r in vals) for k in (6,12)]
                sd=stdev(y) if len(y)>1 else 0
                delta=[r[6]-r[12] for r in vals]
                output.append(dict(variant=variant,topic=t,day=d,classifier=c,method=m,n=len(a),mae6=v,mae12=w,delta=v-w,
                    percent=100*(v-w)/v if v else '',target_sd=sd,scaled_delta=(v-w)/sd if sd>=0.02 else '',
                    rmse6=math.sqrt(mean(r[6]**2 for r in vals)),rmse12=math.sqrt(mean(r[12]**2 for r in vals)),
                    wins=sum(x>1e-12 for x in delta),ties=sum(abs(x)<=1e-12 for x in delta),losses=sum(x< -1e-12 for x in delta)))
    main=[r for r in output if r['variant']=='main']
    idx={(r['topic'],r['classifier'],r['method']):r for r in main if r['day']=='all'}
    check=read(root/'results/tables/short_exploratory/main/table3.csv')
    assert len(check)==48
    for r in check:
        z=idx[r['topic'],r['classifier'],r['method']]
        assert int(r['n'])==z['n']
        for key in ('mae','rmse'):
            assert abs(float(r[key])-z[key+r['posts']])<1e-12
    save('coverage_audit.csv',counts)
    save('extension_audit.csv',output)
    save('scorecard.csv',[r for r in main if r['topic']=='all' and r['day']=='all'])
    save('by_topic_day.csv',[r for r in main if r['topic']!='all' and r['day']!='all'])
    return idx
if __name__=='__main__':
    result=audit_extension()
    for (t,c,m),r in result.items():
        if t=='all':print(c,m,*[round(r[k],6) for k in ('mae6','mae12','percent','scaled_delta')])
