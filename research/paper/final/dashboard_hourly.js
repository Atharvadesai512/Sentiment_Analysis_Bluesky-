// Net sentiment and coverage share the same UTC axis and selection.
const feedUrl = '@@FEED@@';
const archiveStart = Date.UTC(2026, 11, 18);
const hourMs = 3600000;
let ongoing = null, feedError = false, feedRequest = null;
let selectedSource, selectedPeriod, hourlyCharts = [];

async function updateFeed() {
 const response = await fetch(feedUrl, {cache:'no-cache', signal:AbortSignal.timeout(12000)});
 if (!response.ok) throw new Error('Feed HTTP '+response.status);
 const feed = await response.json();
 if (feed.version !== 1 || !Array.isArray(feed.rows)) throw new Error('Hourly feed unavailable');
 return feed;
}
function loadFeed() {
 if (feedRequest) return;
 feedError = false;
 feedRequest = updateFeed().then(feed => ongoing = feed).catch(() => feedError = true).finally(() => {
  feedRequest = null;
  if (tab === 'hourly') render();
 });
 render();
}
function hourly() {
 const recent = val('hourSource') === 'recent';
 const topic = val('hourTopic'), classifier = recent ? 'vader' : val('hourClassifier');
 $('hourClassifier').disabled = recent;
 $('hourClassifierField').hidden = recent;
 const status = $('hourStatus');
 if (recent && !ongoing) {
  status.textContent = feedError ? 'The ongoing feed is unavailable. Select the study archive or retry.' : 'Loading ongoing collection…';
  if (feedError) {
   const retry = document.createElement('button');
   retry.className = 'textbtn';
   retry.textContent = 'Retry now';
   retry.onclick = loadFeed;
   status.append(' ',retry);
  }
  $('export').disabled = true;
  $('hourView').hidden = true;
  if (!feedRequest && !feedError) loadFeed();
  return;
 }
 const data = recent ? ongoing.rows : null;
 if (recent && !data.length) {
  $('hourStatus').textContent = 'The ongoing feed is ready. The first scheduled collection has not published a row yet.';
  $('hourView').hidden = true;
  $('export').disabled = true;
  return;
 }
 const now = Date.now();
 const last = recent ? Math.max(...data.map(r=>Date.parse(r.hour))) : archiveStart+71*hourMs;
 const start = recent ? Math.min(...data.map(r=>Date.parse(r.hour))) : archiveStart;
 const periods = recent ? [['24','Latest 24 hours'],['72','Latest 72 hours'],['168','Latest 7 days'],['240','Latest 10 days']]
  : [['72','All 72 hours'],['18','18 December 2026'],['19','19 December 2026'],['20','20 December 2026']];
 if (selectedSource !== val('hourSource')) {
  selectedSource = val('hourSource');
  $('hourDay').innerHTML = periods.map(([value,label])=>'<option value="'+value+'">'+label+'</option>').join('');
  selectedPeriod = periods[0][0];
 }
 const period = $('hourDay').value || selectedPeriod;
 const first = recent ? Math.max(start,last-(+period-1)*hourMs) : archiveStart+(period==='72'?0:(+period-18)*24*hourMs);
 const end = recent || period==='72' ? last : first+23*hourMs;
 const indexed = new Map(data?.filter(r=>r.topic===topic).map(r=>[Date.parse(r.hour),r]));
 const rows = [];
 for (let h=first;h<=end;h+=hourMs) {
  const i = (h-archiveStart)/hourMs;
  const item = recent ? indexed.get(h) : {
   counts:DATA.composition[topic][i][classifier==='roberta'?0:1],
   usable:DATA.coverage[topic][i][0], backfilled:!!DATA.coverage[topic][i][1], status:'complete'
  };
  const net = item?.counts ? (item.counts[2]-item.counts[0])/12 : null;
  rows.push({h,item,net,smooth:null});
 }
 for (let i=5;i<rows.length;i++) {
  const six = rows.slice(i-5,i+1).map(r=>r.net);
  if (six.every(x=>x!==null)) rows[i].smooth = avg(six);
 }
 const valid = rows.filter(r=>r.net!==null);
 const values = valid.map(r=>r.net);
 const best = valid.reduce((a,r)=>!a||r.net>a.net?r:a,null);
 const worst = valid.reduce((a,r)=>!a||r.net<a.net?r:a,null);
 const latest = recent ? Math.max(...data.map(r=>Date.parse(r.fetched_at))) : null;
 status.textContent = recent ?
  'Updated '+utcLabel(latest)+' UTC · '+(now-latest>2*hourMs?'Collection delayed · check GitHub Actions':'refreshes about once an hour')
  : 'Study archive · '+names[classifier]+' · '+rows.filter(r=>r.item?.backfilled).length+' delayed responses in this selection.';
 if (recent) {
  const refresh=document.createElement('button');
  refresh.type='button';
  refresh.className='textbtn';
  refresh.textContent='Refresh feed';
  refresh.onclick=loadFeed;
  status.append(' ',refresh);
 }
 $('hourView').hidden = false;
 cards('hourKpi',[
  ['Average mood score',values.length?sign(avg(values),3):'—','−1 more negative · +1 more positive'],
  ['Hours with a score',valid.length+' / '+rows.length,'At least 12 posts sampled'],
  ['Most positive hour',best?sign(best.net,3):'—',best?utcLabel(best.h)+' UTC':'No usable sample'],
  ['Most negative hour',worst?sign(worst.net,3):'—',worst?utcLabel(worst.h)+' UTC':'No usable sample']
 ]);
 const selectedRows=rows.filter(r=>r.net!==null), latestMood=selectedRows.at(-1), previousMood=selectedRows.at(-2);
 $('topicDetailTitle').textContent=cap(topic)+' · mood over time';
 if(latestMood){
  const current=sign(latestMood.net,3), prior=previousMood?sign(previousMood.net,3):'not available';
  const change=previousMood?latestMood.net-previousMood.net:null;
  const direction=change===null?'There is not yet a prior complete hour to compare.':Math.abs(change)<.01?'The score is nearly unchanged from the previous complete hour.':change>0?'The score moved in a more positive direction.':'The score moved in a more negative direction.';
  $('topicDetailSummary').textContent=recent?'VADER score '+current+' · '+direction:' '+names[classifier]+' score '+current+' · '+direction;
  $('topicChangeNote').innerHTML='<div><b>What changed?</b> '+cap(topic)+' moved from '+prior+' to '+current+' between the latest complete hours. Each score is based on twelve sampled posts; '+latestMood.item.usable+' eligible posts were available for this hour. This shows a change in the sample, not proof that a particular news event caused it.</div>';
 }else{
  $('topicDetailSummary').textContent='No complete hourly sample is available for this topic and period.';
  $('topicChangeNote').innerHTML='<div>No qualifying sample is available in this selection, so there is no score or change to explain.</div>';
 }
 hourlyCharts.forEach(chart=>chart());
 hourlyCharts = ['hourTrend','hourMix','hourVolume'].map(id=>drawHourly(id,rows));
 renderOverview(recent?data:null,first,end,topic,classifier,recent);
 renderTrending(recent ? data : rows.map(r=>({topic,r:r.item,hour:new Date(r.h).toISOString(),usable:r.item?.usable,counts:r.item?.counts,status:r.item?.status,backfilled:r.item?.backfilled})));
 renderLiveForecast(recent ? data : []);
 const statusOf = r=>r.item?(r.item.status==='partial'?'Partial':r.item.backfilled?'Delayed':'On time'):'Missing';
 table('hourRows',['Hour (UTC)','Net score','Positive','Neutral','Negative','Usable posts','Status'],
  rows.map(r=>[utcLabel(r.h),sign(r.net,3),r.item?.counts?.[2]??'—',r.item?.counts?.[1]??'—',r.item?.counts?.[0]??'—',r.item?.usable??'—',statusOf(r)]));
 csv = [['source','topic','classifier','hour_utc','net_score','positive','neutral','negative','usable_posts','retrieval','trailing_6h'],
  ...rows.map(r=>[recent?'ongoing_vader':'study_archive',topic,classifier,new Date(r.h).toISOString(),r.net,
   r.item?.counts?.[2],r.item?.counts?.[1],r.item?.counts?.[0],r.item?.usable,statusOf(r),r.smooth])];
}
function renderOverview(data, first, end, selected, classifier, recent) {
 const topics=['news','work','game','weather','life','art'];
 const cardsByTopic=topics.map(topic=>{
  let series=[];
  if(recent) series=data.filter(r=>r.topic===topic&&Date.parse(r.hour)>=first&&Date.parse(r.hour)<=end&&r.status==='complete'&&r.counts&&Number(r.usable)>=12)
   .map(r=>({time:Date.parse(r.hour),score:(r.counts[2]-r.counts[0])/12,posts:Number(r.usable)}));
  else for(let h=first;h<=end;h+=hourMs){
   const i=(h-archiveStart)/hourMs, counts=DATA.composition[topic][i]?.[classifier==='roberta'?0:1], coverage=DATA.coverage[topic][i];
   if(counts&&coverage?.[0]>=12)series.push({time:h,score:(counts[2]-counts[0])/12,posts:coverage[0]});
  }
  series.sort((a,b)=>a.time-b.time);
  const latest=series.at(-1), previous=series.at(-2);
  const delta=latest&&previous?latest.score-previous.score:null;
  const mood=!latest?'Waiting for a complete sample':latest.score>.2?'More positive':latest.score<-.2?'More negative':'Mixed / near neutral';
  const change=delta===null?'No previous hour':Math.abs(delta)<.01?'Little change':(delta>0?'↑ Mood moved up ':'↓ Mood moved down ')+sign(delta,3)+' since last hour';
  const width=latest?Math.min(100,Math.abs(latest.score)*100):0;
  return '<button type="button" class="topic-card" data-topic="'+topic+'" aria-pressed="'+(topic===selected)+'"><div class="between"><span class="topic-name">'+cap(topic)+'</span><span class="topic-change '+(delta===null?'':delta>=0?'good':'bad')+'">'+change+'</span></div><div class="topic-score '+(latest?(latest.score>=0?'good':'bad'):'')+'">'+(latest?sign(latest.score,3):'—')+'</div><div class="topic-mood">'+mood+'</div><div class="track"><i style="width:'+width+'%"></i></div><div class="small">'+(latest?latest.posts+' eligible posts · '+utcLabel(latest.time)+' UTC':'No qualifying hour yet')+'</div></button>';
 }).join('');
 $('overview').innerHTML=cardsByTopic;
 $('overview').onclick=e=>{const card=e.target.closest('[data-topic]');if(card){$('hourTopic').value=card.dataset.topic;render()}};
}
function renderTrending(sourceRows) {
 const byTopic = new Map();
 for (const row of sourceRows) {
  const counts = row.counts;
  if (!counts || row.status === 'partial' || Number(row.usable) < 12) continue;
  const score = (counts[2]-counts[0])/12;
  const item = byTopic.get(row.topic) || [];
  item.push({time:Date.parse(row.hour), score, usable:Number(row.usable)});
  byTopic.set(row.topic,item);
 }
 const rankings=[];
 for (const [topic,items] of byTopic) {
  items.sort((a,b)=>a.time-b.time);
  if (items.length<2) continue;
  const latest=items.at(-1), previous=items.at(-2);
  rankings.push({topic,delta:latest.score-previous.score,score:latest.score,usable:latest.usable,time:latest.time});
 }
 rankings.sort((a,b)=>b.delta-a.delta);
 $('trendWindow').textContent=rankings.length?'Latest complete hours':'Waiting for two complete hours';
 $('trending').innerHTML=rankings.length?rankings.map((r,i)=>'<div class="series"><div class="between"><span><b>'+(i+1)+'. '+cap(r.topic)+'</b> <span class="muted">· '+r.usable+' posts available</span></span><b class="'+(r.delta>=0?'good':'bad')+'">'+(r.delta>=0?'↑ ':'↓ ')+sign(r.delta,3)+'</b></div>'+track(Math.abs(r.delta),Math.max(...rankings.map(x=>Math.abs(x.delta)))||1,r.delta>=0?'mint':'')+'<div class="small">Current mood '+sign(r.score,3)+' · '+utcLabel(r.time)+' UTC</div></div>').join(''):'<p class="muted">Waiting for two complete hourly samples for each topic.</p>';
}
function renderLiveForecast(sourceRows) {
 if(val('hourSource')!=='recent'){
  $('forecastStatus').textContent='Live collection only';
  $('liveForecast').innerHTML='<div class="warming"><strong>Open the ongoing collection to see live forecasts.</strong><p>The study archive below contains the completed historical model comparison.</p></div>';
  $('liveScores').textContent='Live model scores appear when ongoing collection is selected.';$('liveBreakdown').replaceChildren();return;
 }
 const byTopicHour = new Map(sourceRows.map(row=>[row.topic+'|'+row.hour,row]));
 const targets=[];
 for (const origin of sourceRows) {
  const forecast=origin.forecast;
  if (!forecast || forecast.status!=='ready') continue;
  const observed=byTopicHour.get(origin.topic+'|'+forecast.target_hour);
  if (!observed?.counts || observed.status!=='complete') continue;
  const actual=(observed.counts[2]-observed.counts[0])/12;
  for (const [model,prediction] of Object.entries(forecast.predictions)) targets.push({
   topic:origin.topic, hour:forecast.target_hour, issued_at:forecast.issued_at,
   input_cutoff:forecast.input_cutoff, input_available_at:forecast.input_available_at,
   target_available_at:forecast.target_available_at||observed.fetched_at,
   target_latency_seconds:forecast.target_latency_seconds??(Date.parse(observed.fetched_at)-Date.parse(forecast.target_hour))/1000,
   input_to_issue_seconds:forecast.input_to_issue_seconds??(Date.parse(forecast.issued_at)-Date.parse(forecast.input_available_at))/1000,
   actual, prediction, model,
   posts:observed.usable, error:Math.abs(actual-prediction), delay:observed.backfilled
  });
 }
 const topic=val('hourTopic'), topicRows=targets.filter(r=>r.topic===topic);
 const pairs=new Map();
 for(const r of topicRows){const x=pairs.get(r.hour)||{hour:r.hour,actual:r.actual,delay:r.delay,values:{}};x.values[r.model]=r.prediction;pairs.set(r.hour,x)}
 const matched=[...pairs.values()].sort((a,b)=>a.hour.localeCompare(b.hour));
 const models=['last_value','trailing_mean','ridge_no_counts','ridge_with_counts'];
 $('forecastStatus').textContent=matched.length?matched.length+' target hours checked':'Building forecast history';
 if(topicRows.length)table('liveScores',['Model','Hours checked','Average error','Typical error','Over / under estimate'],models.map(model=>{
  const records=topicRows.filter(r=>r.model===model);
  return [model==='last_value'?'Last value':model==='trailing_mean'?'24-hour mean':model==='ridge_no_counts'?'Ridge · no counts':'Ridge · with counts',records.length,
   records.length?fmt(avg(records.map(r=>r.error)),4):'—',
   records.length?fmt(Math.sqrt(avg(records.map(r=>r.error**2))),4):'—',
   records.length?sign(avg(records.map(r=>r.prediction-r.actual)),4):'—'];
 }));
 else $('liveScores').textContent='Forecast scorecard will fill in after a forecast target is collected.';
 const breakdown=new Map();
 for(const r of targets){const key=[r.topic,r.hour.slice(0,10),r.model].join('|');const group=breakdown.get(key)||[];group.push(r);breakdown.set(key,group)}
 const median=values=>{const sorted=values.filter(Number.isFinite).sort((a,b)=>a-b);return sorted.length?sorted[Math.floor(sorted.length/2)]:null};
 if(breakdown.size)table('liveBreakdown',['Topic','Date (UTC)','Model','Cases','MAE','Input age at issue (s)','Target arrival lag (min)'],[...breakdown].sort(([a],[b])=>a.localeCompare(b)).map(([key,group])=>{
  const [t,day,model]=key.split('|');return [cap(t),day,model,group.length,fmt(avg(group.map(r=>r.error)),4),
   fmt(median(group.map(r=>r.input_to_issue_seconds)),1),fmt(median(group.map(r=>r.target_latency_seconds))/60,2)];
 })); else $('liveBreakdown').textContent='Per-topic and per-day results will appear as target hours arrive.';
 const graphRows=matched.map(x=>({h:Date.parse(x.hour),item:{status:'complete',backfilled:x.delay},net:x.actual,smooth:x.values.ridge_with_counts??null,forecast:x.values.ridge_no_counts??null}));
 if(graphRows.length){
  const canvas=document.createElement('canvas'),width=$('liveForecast').clientWidth,height=250,dpr=devicePixelRatio||1;
  canvas.width=width*dpr;canvas.height=height*dpr;canvas.style.cssText='display:block;width:100%;height:'+height+'px';
  canvas.setAttribute('aria-label','Live next-hour actual sentiment and Ridge predictions');
  $('liveForecast').replaceChildren(canvas);const ctx=canvas.getContext('2d');ctx.scale(dpr,dpr);
  const left=48,right=width-14,top=15,bottom=height-35,step=(right-left)/Math.max(1,graphRows.length-1);
  const x=i=>left+i*step,y=v=>top+(1-Math.max(-1,Math.min(1,v)))*(bottom-top)/2;
  ctx.font='12px system-ui';ctx.textAlign='right';
  for(let v=-1;v<=1.001;v+=.5){ctx.strokeStyle=v===0?'#a8b6cf':'#e1e6f2';ctx.beginPath();ctx.moveTo(left,y(v));ctx.lineTo(right,y(v));ctx.stroke();ctx.fillStyle='#566681';ctx.fillText(v.toFixed(1),left-7,y(v)+4)}
  for(const [key,color] of [['net','#4c51e8'],['forecast','#db7155'],['smooth','#008c80']]){
   ctx.strokeStyle=color;ctx.lineWidth=key==='net'?2.4:1.8;ctx.beginPath();let active=false;
   graphRows.forEach((r,i)=>{if(r[key]===null){active=false;return}if(!active){ctx.moveTo(x(i),y(r[key]));active=true}else ctx.lineTo(x(i),y(r[key]))});ctx.stroke();
  }
  graphRows.forEach((r,i)=>{if(r.delay){ctx.fillStyle='#db7155';ctx.fillRect(x(i)-1.5,bottom+4,3,3)}});
  ctx.fillStyle='#566681';ctx.textAlign='center';const interval=Math.max(1,Math.ceil(graphRows.length/8));
  graphRows.forEach((r,i)=>{if(i%interval===0)ctx.fillText(utcLabel(r.h).slice(5),x(i),height-8)});
 }else {
  const history=sourceRows.filter(r=>r.topic===topic&&r.forecast).sort((a,b)=>Date.parse(a.hour)-Date.parse(b.hour)).at(-1)?.forecast;
  const ready=sourceRows.some(r=>r.topic===topic&&r.forecast?.status==='ready');
  if(ready)$('liveForecast').innerHTML='<div class="warming"><strong>The next-hour estimate is ready.</strong><p>It will be checked when the next complete hour arrives. Until then there is no actual value to compare against.</p></div>';
  else {const hours=Math.min(24,history?.history_hours||0), pct=Math.round(hours/24*100);
   $('liveForecast').innerHTML='<div class="warming"><strong>Learning the recent hourly pattern</strong><p>'+hours+' of 24 consecutive complete hours collected for the basic forecast. The time-series Ridge models start after 36 hours.</p><div class="track" role="progressbar" aria-label="Forecast history collected" aria-valuemin="0" aria-valuemax="24" aria-valuenow="'+hours+'"><i style="width:'+pct+'%"></i></div></div>';
  }
 }
}
function utcLabel(t) {
 const date = new Date(t).toISOString();
 return date.slice(0,10)+' '+date.slice(11,16);
}
$('hourControls').onsubmit = e=>e.preventDefault();
$('hourControls').onchange = render;
function drawHourly(id, rows) {
 const target = $(id), trend = id==='hourTrend', mix = id==='hourMix';
 const width = target.clientWidth;
 const height = trend?300:214;
 const left = 43, right = width-14, top = 12, bottom = height-36;
 const dx = (right-left)/rows.length;
 const max = trend ? 1 : mix ? 100 : Math.max(20,Math.ceil(Math.max(...rows.map(r=>r.item?.usable??0))/10)*10);
 const min = trend?-1:0, x=i=>left+(i+.5)*dx, y=v=>bottom-(v-min)*(bottom-top)/(max-min);
 const ratio = window.devicePixelRatio || 1;
 const canvas = document.createElement('canvas');
 canvas.width = width*ratio;
 canvas.height = height*ratio;
 canvas.style.cssText='display:block;width:100%;height:'+height+'px';
 canvas.role='img';
 canvas.setAttribute('aria-label',trend?'Hourly and six-hour trailing net sentiment':mix?'Class shares by hour':'Eligible post count by hour');
 target.replaceChildren(canvas);
 const ctx = canvas.getContext('2d');
 ctx.scale(ratio,ratio);
 function line(a,b,c,d,color,dash=[]) {
  ctx.beginPath();ctx.setLineDash(dash);ctx.strokeStyle=color;ctx.moveTo(a,b);ctx.lineTo(c,d);ctx.stroke();
  ctx.setLineDash([]);
 }
 function plot(index=-1) {
  ctx.clearRect(0,0,width,height);
  ctx.font='12px system-ui';
  ctx.textAlign='right';
  for (let i=0;i<5;i++) {
   const v=min+(max-min)*i/4, yi=y(v);
   line(left,yi,right,yi,v===0?'#9dabc2':'#e1e6f2',[3,4]);
   ctx.fillStyle='#566681';
   ctx.fillText(trend?v.toFixed(1):mix?v+'%':Number(v.toFixed(1)),left-7,yi+4);
  }
  ctx.textAlign='center';
  const every = [1,2,3,4,6,12,24,48].find(n=>n*dx>=55)??72;
  for (let i=0;i<rows.length;i+=every) {
   const text = utcLabel(rows[i].h);
   ctx.fillText(i===0||text.endsWith('00:00')?text.slice(5,10):text.slice(11),x(i),bottom+21);
  }
  rows.forEach((r,i)=>{
   if (!r.item||r.item.status==='partial') {
    ctx.fillStyle='#d9deea80';
    ctx.fillRect(x(i)-dx*.44,top,Math.max(1,dx*.88),bottom-top);
   }
   if (trend && r.item?.backfilled) {
    ctx.fillStyle=coral;ctx.fillRect(x(i)-1.5,bottom+3,3,3);
   }
   if (mix && r.item?.counts) {
    let base=0;
    r.item.counts.forEach((n,j)=>{
     const size=100*n/12;
     ctx.fillStyle=[coral,'#abb9ce',teal][j];
     ctx.fillRect(x(i)-dx*.36,y(base+size),dx*.72,y(base)-y(base+size));
     base+=size;
    });
   } else if (!trend && !mix && r.item?.status==='complete') {
    ctx.fillStyle=r.item.backfilled?coral:blue;
    ctx.fillRect(x(i)-dx*.36,y(r.item.usable),dx*.72,bottom-y(r.item.usable));
   }
  });
  if (trend) {
   ctx.lineWidth=2;
   for (const [key,color] of [['net',blue],['smooth',teal]]) {
    rows.forEach((r,i)=>{
     if (r[key]===null) return;
     if (i&&rows[i-1][key]!==null) line(x(i-1),y(rows[i-1][key]),x(i),y(r[key]),color);
     ctx.fillStyle=color;ctx.beginPath();ctx.arc(x(i),y(r[key]),rows.length>75?1.3:2.5,0,2*Math.PI);ctx.fill();
    });
   }
   ctx.lineWidth=1;
  }
  if (!trend&&!mix) line(left,y(12),right,y(12),'#192949',[4,3]);
  if (index>=0) line(x(index),top,x(index),bottom,'#334767',[4,4]);
 }
 const tip=document.createElement('div');
 tip.className='tooltip';
 tip.hidden=true;
 target.style.position='relative';
 target.append(tip);
 canvas.tabIndex=0;
 let active=-1;
 function inspect(i) {
  i=Math.max(0,Math.min(rows.length-1,i));
  active=i;
  const r=rows[i], counts=r.item?.counts;
  plot(i);
  tip.textContent=utcLabel(r.h)+' UTC · '+(counts ?
   'Net '+sign(r.net,3)+' · '+counts[2]+' positive, '+counts[1]+' neutral, '+counts[0]+' negative' :
   r.item ? (r.item.status==='partial'?'Partial response':'Insufficient posts') : 'No response');
  if (r.item) tip.textContent+=' · '+r.item.usable+' usable'+(r.item.backfilled?' · delayed':'');
  tip.hidden=false;
  tip.style.left=Math.max(0,Math.min(width-tip.offsetWidth,x(i)+8))+'px';
 }
 canvas.onpointermove=canvas.onclick=e=>inspect(Math.floor((e.offsetX-left)/dx));
 canvas.onpointerleave=canvas.onblur=()=>{active=-1;tip.hidden=true;plot()};
 canvas.onkeydown=e=>{
  if (e.key==='ArrowLeft'||e.key==='ArrowRight') {
   e.preventDefault();
   inspect(active+(e.key==='ArrowLeft'?-1:1));
  }
 };
 plot();
 return ()=>{canvas.onpointermove=null};
}
function levelErrors(rows, weighting) {
 const errors = rows.map(row=>{
  const [topic,classifier,offset,actual] = row;
  const index = classifier==='roberta'?0:1;
  const history = DATA.composition[topic].slice(offset,offset+24).map(hour=>{
   const counts=hour[index];
   if (!counts) throw new Error('Missing history for a matched forecast');
   return (counts[2]-counts[0])/12;
  });
  const mean=avg(history);
  const sorted=history.sort((a,b)=>a-b);
  const median=(sorted[11]+sorted[12])/2;
  return [0,mean,median,pred(row,0,12)].map(p=>Math.abs(p-actual));
 });
 const groups=weighting==='topic'?[...new Set(rows.map(r=>r[0]))].map(t=>errors.filter((_,i)=>rows[i][0]===t)):[errors];
 return errors[0].map((_,i)=>avg(groups.map(group=>avg(group.map(e=>e[i])))));
}
function renderLevelComparison(rows, weighting) {
 const labels=['Zero','Trailing 24-hour mean','Trailing 24-hour median','Timestral'];
 const values=levelErrors(rows,weighting);
 table('levels',['Model','MAE','MAE vs Timestral'],
  labels.map((name,i)=>[name,fmt(values[i],5),i===3?'Reference':sign(values[i]-values[3],5)]));
}
