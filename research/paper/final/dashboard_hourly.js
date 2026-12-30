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
 const periods = recent ? [['24','Latest 24 hours'],['72','Latest 72 hours'],['168','Latest 7 days']]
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
  'Last response saved '+utcLabel(latest)+' UTC · VADER · '+(now-latest>2*hourMs?'Feed is stale. Check GitHub Actions.':'Scheduled cloud collection.')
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
  ['Mean net sentiment',values.length?sign(avg(values),3):'—','Average over usable hours'],
  ['Scorable hours',valid.length+' / '+rows.length,'At least twelve eligible posts'],
  ['Highest hourly score',best?sign(best.net,3):'—',best?utcLabel(best.h)+' UTC':'No usable sample'],
  ['Lowest hourly score',worst?sign(worst.net,3):'—',worst?utcLabel(worst.h)+' UTC':'No usable sample']
 ]);
 hourlyCharts.forEach(chart=>chart());
 hourlyCharts = ['hourTrend','hourMix','hourVolume'].map(id=>drawHourly(id,rows));
 renderTrending(recent ? data : rows.map(r=>({topic,r:r.item,hour:new Date(r.h).toISOString(),usable:r.item?.usable,counts:r.item?.counts,status:r.item?.status,backfilled:r.item?.backfilled})));
 const statusOf = r=>r.item?(r.item.status==='partial'?'Partial':r.item.backfilled?'Delayed':'On time'):'Missing';
 table('hourRows',['Hour (UTC)','Net score','Positive','Neutral','Negative','Usable posts','Status'],
  rows.map(r=>[utcLabel(r.h),sign(r.net,3),r.item?.counts?.[2]??'—',r.item?.counts?.[1]??'—',r.item?.counts?.[0]??'—',r.item?.usable??'—',statusOf(r)]));
 csv = [['source','topic','classifier','hour_utc','net_score','positive','neutral','negative','usable_posts','retrieval','trailing_6h'],
  ...rows.map(r=>[recent?'ongoing_vader':'study_archive',topic,classifier,new Date(r.h).toISOString(),r.net,
   r.item?.counts?.[2],r.item?.counts?.[1],r.item?.counts?.[0],r.item?.usable,statusOf(r),r.smooth])];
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
 $('trending').innerHTML=rankings.length?rankings.map((r,i)=>'<div class="series"><div class="between"><span><b>'+(i+1)+'. '+cap(r.topic)+'</b> <span class="muted">'+r.usable+' usable posts</span></span><b class="'+(r.delta>=0?'good':'bad')+'">'+sign(r.delta,3)+'</b></div>'+track(Math.abs(r.delta),Math.max(...rankings.map(x=>Math.abs(x.delta)))||1,r.delta>=0?'mint':'')+'<div class="small">Latest net sentiment '+sign(r.score,3)+' · '+utcLabel(r.time)+' UTC</div></div>').join(''):'<p class="muted">The live feed needs two complete hourly samples per topic before ranking trends.</p>';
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
