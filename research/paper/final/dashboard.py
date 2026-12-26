"""Generate the portable dashboard. Pass --pages for a GitHub Pages copy as well."""
import argparse
import json
from audit import out, read

REPO = "https://github.com/Atharvadesai512/Sentiment_Analysis_Bluesky-"
TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Compare one-hour Bluesky sentiment forecasts across four models, two classifiers and six queries.">
<title>Bluesky sentiment forecasts | 6 vs 12 posts</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f8;color:#112f46;font:16px/1.5 system-ui,sans-serif}
main,.wrap{max-width:1060px;margin:auto;padding:0 28px}
header{background:#102f47;color:white;padding:24px 0 36px}
nav,footer,.line{display:flex;gap:18px;align-items:center;justify-content:space-between;flex-wrap:wrap}
nav{font-size:14px;color:#9ee7d7}nav strong{letter-spacing:.11em;font-size:12px}
a{color:#07645d;text-underline-offset:4px}nav a{color:white}nav a+a{margin-left:20px}
h1{font-size:clamp(29px,4vw,44px);line-height:1.12;letter-spacing:-.038em;margin:30px 0 12px}
h2{line-height:1.2;font-size:23px;margin:0 0 10px}p{margin:0 0 14px}
header p{color:#d5e8ef;max-width:790px;font-size:17px;margin:0}
form{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin:24px 0}
label{font-size:14px;font-weight:600}select{display:block;width:100%;margin-top:7px;padding:11px 8px;font:inherit;background:white;border:1px solid #b5c6d1;color:#133550;border-radius:6px}
select:disabled{opacity:.65}section{background:white;border:1px solid #dae4e9;padding:26px 30px;border-radius:12px;margin-bottom:18px}
aside{color:#52667a;font-size:15px}.line a{font-size:14px;font-weight:600}summary{cursor:pointer;font-weight:650}
table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums;margin:15px 0}
th,td{text-align:right;border-bottom:1px solid #e1e9ee;padding:11px 12px}th:first-child,td:first-child{text-align:left;padding-left:0}
th{color:#475e72;font-size:14px}td:first-child{font-weight:600}td.win{background:#e2f5ee;color:#065f53;font-weight:750}
.loss{color:#973820}.scroll{overflow-x:auto}.gain{color:#096356;font-weight:650}
#note{font-weight:600;margin:6px 0 0}.bars{display:flex;flex-direction:column;gap:6px;width:100%}
.bar{height:10px;background:#e4ebef;border-radius:3px;overflow:hidden}.bar i{display:block;height:100%;background:#586f9d}.bar+.bar i{background:#008071}
.chart{width:38%}.legend{font-weight:500}.legend b{color:#435d93}.legend em{color:#006a5d;font-style:normal;font-weight:700}
details{padding:10px 0}details p{margin:12px 0 0}footer{padding:0 0 32px;font-size:14px}footer a{font-weight:600}
@media(max-width:720px){form{grid-template-columns:1fr 1fr;gap:12px}.wrap,main{padding:0 14px}section{padding:20px 14px}
.chart{display:none}th,td{font-size:14px;padding:10px 5px}h2{font-size:20px}nav{gap:9px}nav a+a{margin-left:12px}.line{gap:5px}header{padding:18px 0 25px}h1{margin-top:20px}}
@media(max-width:380px){th,td{font-size:12px;padding:9px 3px}label{font-size:13px}}
</style></head>
<body><header><div class="wrap">
<nav><strong>BLUESKY RESEARCH &nbsp; / &nbsp; DEC 2026</strong><div><a href="@@PAPER@@">Read the paper</a><a href="@@REPO@@">GitHub</a></div></nav>
<h1>Do six extra posts improve the forecast?</h1>
<p>Compare the next hour’s sentiment score using six or twelve posts in each of the past 24 hours. Both forecasts predict the same twelve future posts.</p>
</div></header><main>
<form id="filters">
<label>Sentiment model<select id="c"><option value="roberta">RoBERTa</option><option value="vader">VADER</option></select></label>
<label>Query<select id="t"><option value="all">All queries</option><option value="news">News</option><option value="work">Work</option><option value="game">Game</option><option value="weather">Weather</option><option value="life">Life</option><option value="art">Art</option></select></label>
<label>Target date (UTC)<select id="d"><option value="all">Both days</option><option value="2026-12-19">19 Dec 2026</option><option value="2026-12-20">20 Dec 2026</option></select></label>
<label>Weighting<select id="w"><option value="case">Equal per case</option><option value="topic">Equal per topic</option></select></label>
</form>
<section aria-live="polite"><div class="line"><h2 id="top"></h2><a href="@@CSV@@" download>Daily scores (CSV)</a></div>
<aside id="sub"></aside><div class="scroll" id="scores"></div><p id="note"></p>
<details><summary>How to read the scores</summary><p>Lower mean absolute error (MAE) means a closer forecast. Green cells mark the lowest error for each budget. Gain is the percentage reduction from the six-post error. Compare models within one classifier because each classifier defines its own target.</p></details></section>
<section><h2>Why the weighting matters</h2>
<p>News supplied 47 of the 84 cases. Doubling the input reduced Timestral’s RoBERTa error for news but increased it for work and game. Giving the three topics equal weight reverses the overall improvement. We added this check after reviewing the results.</p>
<details><summary>Coverage by query, 18–20 December</summary><div id="cov" class="scroll"></div>
<p>We recovered 432 responses. Of 405 qualifying topic-hours, 87 ended an uninterrupted 25-hour window. The first complete window for each contributing query initialized ridge. December 18 supplied history only.</p></details>
</section><section><h2>What the experiment can establish</h2>
<p>We replayed forecasts by post creation time. Every test window included a delayed response. Two target dates give exploratory evidence only. We forecast classifier scores and had no human reference labels for these Bluesky posts.</p>
<aside>Excluding delayed responses or requiring twenty posts throughout left no test cases. The separate archived weather comparison is in the paper.</aside></section>
<footer><a href="@@PAPER@@">Conference paper</a><a href="@@VIVA@@">Viva slides</a><a href="@@REPO@@/blob/main/README_RESULTS.md">Results and methods</a></footer>
</main>
<script>
const data=@@DATA@@,coverage=@@COVERAGE@@;
const el=id=>document.getElementById(id);
const names={last_value:"Last value",ridge:"Ridge",chronos2:"Chronos-2",timestral:"Timestral"};
const table=(heads,body)=>'<table><thead><tr>'+heads.map(x=>'<th scope="col">'+x+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody></table>';
el('cov').innerHTML=table(['Topic','Usable hours','Dec 19','Dec 20','Cases'],coverage.map(r=>'<tr>'+[r.topic,r.usable,r.dec19,r.dec20,r.cases].map(x=>'<td>'+x+'</td>').join('')+'</tr>').join(''));
function update(){
 const [c,t,d,w]=['c','t','d','w'].map(k=>el(k).value);
 el('w').disabled=t!='all';
 const part=data.filter(r=>r.classifier==c&&r.day==d&&(t=='all'?r.topic!='all':r.topic==t));
 if(!part.length){
  el('top').textContent='No forecast cases for this query';
  el('sub').textContent='The sample lacked enough uninterrupted history for evaluation.';
  el('scores').innerHTML='';el('note').textContent='An unavailable estimate is different from zero error.';return;
 }
 const rows=Object.entries(names).map(([m,name])=>{
  const a=part.filter(r=>r.method==m),n=a.reduce((s,r)=>s+r.n,0);
  const avg=k=>a.reduce((s,r)=>s+r[k]*(w=='case'?r.n/n:1/a.length),0);
  return {name,n,x:avg('mae6'),y:avg('mae12')};
 });
 const best=k=>Math.min(...rows.map(r=>r[k]));
 const scale=Math.max(...rows.flatMap(r=>[r.x,r.y]))||1;
 const bar=v=>'<div class="bar"><i style="width:'+(v/scale*100)+'%"></i></div>';
 el('top').textContent=rows.find(r=>r.y==best('y')).name+' has the lowest MAE at twelve posts';
 el('sub').textContent=rows[0].n+' matched cases. '+(t=='all'&&w=='topic'?'Each contributing topic has equal weight.':'Each matched case has equal weight.')+' Lower MAE is better.';
 el('scores').innerHTML=table(['Forecaster','<span class="legend"><b>6</b> vs <em>12</em> posts</span>','6 posts','12 posts','Gain'],rows.map(r=>
  '<tr><td>'+r.name+'</td><td class="chart"><div class="bars" aria-hidden="true">'+bar(r.x)+bar(r.y)+'</div></td>'+
  ['x','y'].map(k=>'<td class="'+(r[k]==best(k)?'win':'')+'">'+r[k].toFixed(5)+'</td>').join('')+
  '<td class="'+(r.y>r.x?'loss':'gain')+'">'+(r.x>0?((1-r.y/r.x)*100).toFixed(2)+'%':'N/A')+'</td></tr>').join(''));
 el('scores').querySelector('thead th:nth-child(2)').className='chart';
 el('note').textContent='Twelve posts reduced error for '+rows.filter(r=>r.y<r.x).length+' of the four methods.';
}
el('filters').addEventListener('change',update);update();
</script></body></html>
"""


def render(pages=False):
    summaries = [
        dict(topic=r["topic"], classifier=r["classifier"], day=r["day"], method=r["method"],
             n=int(r["n"]), mae6=float(r["mae6"]), mae12=float(r["mae12"]))
        for r in read(out / "extension_audit.csv")
        if r["variant"] == "main" and r["topic"] != "all"
    ]
    counts = [r for r in read(out / "coverage_audit.csv") if r["variant"] == "main"]
    prefix = REPO + "/raw/refs/heads/main/research/paper/final/" if pages else ""
    values = dict(REPO=REPO, PAPER=prefix+"Bluesky-IEEE.pdf", VIVA=prefix+"Bluesky-Viva.pptx",
                  CSV=prefix+"by_topic_day.csv", DATA=summaries, COVERAGE=counts)
    html = TEMPLATE
    for key, value in values.items():
        if not isinstance(value, str):
            value = json.dumps(value, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
        html = html.replace("@@" + key + "@@", value)
    return html


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--pages", action="store_true")
    (out / "Results.html").write_text(render(), encoding="utf8", newline="\n")
    if args.parse_args().pages:
        site = out.parents[2] / "docs"
        site.mkdir(exist_ok=True)
        (site / "index.html").write_text(render(True), encoding="utf8", newline="\n")
        (site / ".nojekyll").touch()
