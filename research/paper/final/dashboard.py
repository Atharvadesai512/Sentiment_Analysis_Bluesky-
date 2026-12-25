"""Create a standalone offline explorer from summary tables. No network or post-level data."""
from audit import read,out
import json
data = [r for r in read(out/'extension_audit.csv') if r['variant']=='main']
html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bluesky forecast results</title><style>
*{box-sizing:border-box}body{font:17px/1.5 system-ui;margin:0;background:#f3f7f9;color:#122f46}main{max-width:1060px;margin:0 auto;padding:36px 5%}header{background:#102e47;color:white}header main{padding-bottom:32px}h1{font-size:clamp(30px,4vw,46px);line-height:1.12;letter-spacing:-.03em;margin:.4em 0}h2{font-size:23px;line-height:1.25}b,small{color:#0a6a60}header small{color:#97e1d5;font-weight:bold;letter-spacing:.12em}header p{margin:0;color:#cfe1ef}section{background:white;padding:22px 4%;border:1px solid #dae5ea;border-radius:12px;margin-bottom:20px}form{display:flex;flex-wrap:wrap;gap:14px;margin-bottom:26px}label{flex:1 1 135px;font-weight:600;font-size:15px}select{font:inherit;display:block;width:100%;margin-top:6px;background:white;border:1px solid #a4b6c3;padding:12px 6px;border-radius:6px;color:#122f46}
table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{text-align:right;border-bottom:1px solid #d5e0e5;padding:13px 10px}th:first-child,td:first-child{text-align:left}th{font-size:14px;color:#526878}td:first-child{font-weight:600}td.win{background:#def5ed;color:#075d54;font-weight:700}.loss{color:#973820}.scroll{overflow-x:auto}small{font-size:14px}p:last-child{margin-bottom:5px}a{color:#00625b}span{display:block;color:#526878;font-size:15px}summary{font-weight:650;cursor:pointer}@media(max-width:600px){main{padding:22px 12px}td,th{font-size:14px;padding:11px 6px}section{padding:15px 10px}}
</style><header><main><small>M.SC. DATA SCIENCE AND AI &nbsp; / &nbsp; DECEMBER 2026</small><h1>Do six extra posts improve the forecast?</h1><p>Bluesky sentiment forecasts for the next hour, evaluated against the same twelve posts.</p></main></header>
<main><form><label>Sentiment model<select id="c"><option value="roberta">RoBERTa</option><option value="vader">VADER</option></select></label><label>Topic<select id="t"><option value="all">All topics</option><option>news</option><option>work</option><option>game</option><option>weather</option><option>life</option><option>art</option></select></label><label>Target date (UTC)<select id="d"><option value="all">Both days</option><option>2026-12-19</option><option>2026-12-20</option></select></label><label>Weighting<select id="w"><option value="case">Equal per case</option><option value="topic">Equal per topic</option></select></label></form>
<section aria-live="polite"><h2 id="top"></h2><span id="sub"></span><div class="scroll" id="scores"></div><p id="note"></p></section>
<section><h2>Why the average changes</h2><p>News supplied 47 of 84 cases. With RoBERTa, doubling the input reduced Timestral error on news and increased it on work and game. The result reverses when the three topics get equal weight. Use the weighting menu to compare both estimates.</p><details><summary>Coverage by query, December 18–20</summary><div id="cov" class="scroll"></div><p>All 432 searches returned a response. Each case needs 24 previous hours and a target, all with at least twelve cleaned posts. The first complete example per topic trains ridge. The first date supplies history only.</p></details></section>
<section><h2>What the scores measure</h2><p>Lower mean absolute error (MAE) means a closer forecast of a classifier’s average score. Green highlights the lowest error at each budget. A positive gain favors twelve inputs. Compare models within the same classifier.</p><p>These are exploratory replays. Every window included delayed data. Two target dates cannot establish a statistically reliable winner. No human labels were collected for Bluesky.</p><p><a href="Bluesky-IEEE.pdf">Read the paper</a> &nbsp; <a href="by_topic_day.csv">Topic and day scores</a> &nbsp; <a href="Bluesky-Viva.pptx">Viva slides</a></p></section></main>
<script>
const data=DATA,coverage=COV,el=id=>document.getElementById(id),names={last_value:"Last value",ridge:"Ridge",chronos2:"Chronos-2",timestral:"Timestral"};
const table=(heads,body)=>'<table><thead><tr>'+heads.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody></table>';
el('cov').innerHTML=table(['Topic','Usable hours','Dec 19','Dec 20','Cases'],coverage.map(r=>'<tr>'+[r.topic,r.usable,r.dec19,r.dec20,r.cases].map(x=>'<td>'+x+'</td>').join('')+'</tr>').join(''));
function update(){
const [c,t,d,w]=['c','t','d','w'].map(k=>el(k).value);el('w').disabled=t!='all';
let part=data.filter(r=>r.classifier==c&&r.day==d&&(t=='all'?r.topic!='all':r.topic==t));
if(!part.length){el('top').textContent='No forecast cases for this query';el('sub').textContent='There was no uninterrupted history long enough for evaluation.';el('scores').innerHTML='';el('note').textContent='An unavailable estimate is different from zero error.';return}
let rows=Object.entries(names).map(([m,name])=>{let a=part.filter(r=>r.method==m),n=a.reduce((s,r)=>s+Number(r.n),0);
let avg=k=>a.reduce((s,r)=>s+Number(r[k])*(w=='case'?Number(r.n)/n:1/a.length),0);
return {name,n,x:avg('mae6'),y:avg('mae12')}});
const best=k=>Math.min(...rows.map(r=>r[k]));
el('top').textContent=rows.find(r=>r.y==best('y')).name+' has the lowest MAE at twelve posts';
el('sub').textContent=rows[0].n+' matched cases. '+(t=='all'&&w=='topic'?'Each contributing topic has equal weight (additional analysis).':'Each matched case has equal weight.');
el('scores').innerHTML=table(['Forecast','6 posts','12 posts','Gain'],rows.map(r=>'<tr><td>'+r.name+'</td>'+['x','y'].map(k=>'<td class="'+(r[k]==best(k)?'win':'')+'">'+r[k].toFixed(5)+'</td>').join('')+'<td class="'+(r.y>r.x?'loss':'')+'">'+(r.x>0?((1-r.y/r.x)*100).toFixed(2)+'%':'N/A')+'</td></tr>').join(''));
el('note').textContent='Twelve posts reduced error for '+rows.filter(r=>r.y<r.x).length+' of the four methods.';
}
document.querySelector('form').addEventListener('change',update);update();
</script></html>"""
(out/'Results.html').write_text(html.replace('DATA,coverage',json.dumps(data)+',coverage').replace('=COV,','= '+json.dumps(read(out/'coverage_audit.csv')[:6])+','),encoding='utf8')
