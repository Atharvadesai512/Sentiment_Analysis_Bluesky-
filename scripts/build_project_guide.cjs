// Render the trusted local PROJECT_GUIDE.md with Node 24 and marked 17.
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
process.chdir(path.resolve(__dirname, '..'));
const markedPath = require.resolve('marked', {paths: [path.resolve('.cache/guide-tools'),process.cwd()]});
const {marked} = require(markedPath);
const source = 'PROJECT_GUIDE.md', dest = 'Project-Guide.html';
const escape = s => s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const raw = fs.readFileSync(source,'utf8').replace(/\r\n/g,'\n');
const [intro,...chapters] = raw.split(/^## /m);
const contents = chapters.map((s,i) => {
  const [title,...body] = s.split('\n');
  const [num,label] = title.split(' · ');
  if (+num !== i+1 || !label) throw Error('Unexpected chapter title '+title);
  const html = marked.parse(body.join('\n')).replaceAll('<table>','<div class="scroll"><table>').replaceAll('</table>','</table></div>');
  return {num,label,html};
});
const short = ['Start here','One real forecast','Repository map','Backend flow','Sampling & coverage','Sentiment scoring','Four forecasters','Metrics & results','Zero baseline','Dashboard & papers','Run & verify','Manual edits','Research priorities','Viva preparation'];
if (contents.length !== short.length) throw Error('Update navigation labels');
const fileList = execFileSync('git',['ls-files','-z'],{encoding:'utf8'}).split('\0').filter(Boolean);
const extras = [source,dest,'scripts/build_project_guide.cjs','scripts/explain_results.py'];
const files = [...new Set([...fileList,...extras])].sort();
function indexRow(file) {
  let names = [];
  if (file.endsWith('.py') || file.endsWith('.html.in') || file.endsWith('.cjs')) {
    const code = fs.readFileSync(file,'utf8');
    names = [...code.matchAll(/^\s*(?:async\s+)?(?:class|function|def)\s+([a-zA-Z_]\w*)/gm)].map(m=>m[1]);
  }
  const href = file.split('/').map(encodeURIComponent).join('/');
  return '<li><a href="'+href+'">'+escape(file)+'</a>'+(names.length?'<small>'+names.join(' · ')+'</small>':'')+'</li>';
}
const page = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bluesky Forecast Lab | Project guide</title>
<style>
*{box-sizing:border-box}html{scroll-padding-top:78px}body{margin:0;background:#f4f6fa;color:#1a2941;font:16px/1.64 "Segoe UI",sans-serif}a{color:#3645bb;text-underline-offset:3px}a:hover{color:#037e76}button,input{font:inherit}button{cursor:pointer}header{background:#111e39;color:white;position:sticky;top:0;z-index:2}header>div,main{width:min(1240px,94%);margin:auto;display:flex;align-items:center;gap:18px}header>div{height:60px}header a{color:white;text-decoration:none;font-size:14px}header a:hover{color:#bafff9}header b{margin-right:auto;letter-spacing:-.4px;font-size:18px}header i{font-style:normal;color:#a3b7e1;font-weight:400}header button{background:#32416a;border:none;border-radius:7px;font-size:13px;color:white;padding:6px 12px}
main{align-items:flex-start;gap:30px;margin-top:25px}aside{position:sticky;top:78px;width:235px;max-height:calc(100vh - 90px);overflow:auto;padding:4px}nav a{display:flex;gap:11px;padding:6px 9px;font-size:14px;text-decoration:none;color:#334567;font-weight:550}nav a span{font-variant-numeric:tabular-nums;color:#647699;font-size:13px}nav a:hover,nav a.active{background:#e1e7fd;color:#243bb8;border-radius:6px}aside label,.eyebrow{display:block;font-size:11px;text-transform:uppercase;letter-spacing:1.6px;color:#465888;font-weight:bold;margin-bottom:10px}input{border:1px solid #ccd5e6;padding:9px 11px;border-radius:7px;width:100%;font-size:14px;margin-bottom:9px}article{min-width:0;flex:1}section,.intro{background:#fff;border:1px solid #dce2ed;border-radius:15px;margin-bottom:20px;padding:clamp(18px,3vw,44px);overflow-wrap:anywhere}section>*:last-child,.intro>*:last-child{margin-bottom:0}h1,h2{line-height:1.18;margin:0 0 20px;letter-spacing:-.9px;color:#112045}h1{font-size:clamp(31px,3vw,44px);max-width:650px}h2{font-size:27px}p{margin:16px 0}li{margin:7px 0}li::marker{color:#384aca;font-weight:bold}ol,ul{padding-left:23px}code{font: .9em/1.55 Consolas,monospace;color:#363f94;padding:1px 3px;border-radius:4px;background:#f1f3fb}pre{overflow:auto;padding:20px;background:#132340;border-radius:10px}pre code{background:none;color:#d5f6ff;padding:0}.scroll{overflow:auto;margin:18px 0}table{border-collapse:collapse;font-size:14px;line-height:1.5;width:100%;min-width:540px}th,td{border-bottom:1px solid #e1e7f0;padding:11px;vertical-align:top}th{background:#ecf1fc;color:#283c64;text-align:left}td:first-child{font-weight:600}th[align=right],td[align=right]{text-align:right;font-variant-numeric:tabular-nums}tbody tr:hover{background:#f7f9fd}
.badges{display:flex;flex-wrap:wrap;gap:10px;margin-top:22px}.badges span{background:#edf0ff;font-weight:600;padding:6px 12px;border-radius:6px;font-size:13px;color:#3744b4}.badges span:last-child{background:#ddf6ee;color:#086357}#files ul{list-style:none;padding:0}#files li{padding:9px 0;border-bottom:1px solid #e5eaf5}#files a{font:14px Consolas,monospace}small{display:block;font-size:13px;color:#516991}#count{font-size:13px;color:#526485}#files{scroll-margin-top:6px}.tip{border-left:4px solid #118979;padding:10px 15px;background:#eff9f8}
@media(max-width:860px){main{display:block;margin-top:16px}aside{position:static;width:auto;max-height:none;overflow:visible;margin-bottom:15px}nav{display:flex;overflow-x:auto;white-space:nowrap;padding-bottom:6px}header>div{gap:12px}header i{display:none}header b{font-size:16px}header a{font-size:12px}body{font-size:15px}h2{font-size:23px}}
@media print{header,aside,#files{display:none}main,article{display:block;width:100%;margin:0}body{background:white;font:10pt/1.4 Arial}section,.intro{display:block!important;border:0;padding:0}section{break-before:page}tr,pre{break-inside:avoid}pre code{white-space:pre-wrap;color:black}pre{padding:8px;background:white}table{min-width:0;font-size:9pt}th,td{padding:5px}.scroll,pre{overflow:visible}a{color:inherit;text-decoration:none}}
</style></head>
<body><header><div><b>Bluesky <i>Forecast Lab</i></b><a href="research/paper/final/Results.html">Dashboard</a><a href="#files">File index</a><button id="print">Print</button></div></header>
<main><aside><label for="q">Project guide</label><input type="search" id="q" placeholder="Find a topic or file" autocomplete="off">
<nav>${contents.map(({num},i)=>'<a href="#s'+num+'"><span>'+num+'</span>'+short[i]+'</a>').join('')}<a href="#files"><span>↗</span>File index</a></nav>
<div id="count" aria-live="polite"></div></aside>
<article>
<div class="intro" id="intro"><div class="eyebrow">M.Sc. Data Science and AI &nbsp; / &nbsp; Maintenance guide</div>${marked.parse(intro)}
<div class="badges"><span>432 searches</span><span>84 topic-hours</span><span>1,344 predictions</span><span>Historical replay</span></div></div>
${contents.map(({num,label,html})=>'<section id="s'+num+'"><div class="eyebrow">Chapter '+num+' / 14</div><h2>'+escape(label)+'</h2>'+html+'</section>').join('')}
<section id="files"><div class="eyebrow">Project directory</div><h2>File index</h2><p>Find a tracked path, a Python function or a named dashboard function. Links open local files relative to the repository root. Private workspace folders are excluded. Keep the reader beside README.md when moving the project.</p>
<input id="lookup" type="search" aria-label="Filter the file index" placeholder="Try run_series, eligibility.csv or dashboard" autocomplete="off">
<small id="total" aria-live="polite"></small><ul>${files.map(indexRow).join('')}</ul></section>
</article></main>
<script>
const byId=id=>document.getElementById(id);
const q=byId('q'),lookup=byId('lookup');
const rows=[...document.querySelectorAll('#files li')],parts=[...document.querySelectorAll('section[id^="s"]')];
const nav=[...document.querySelectorAll('nav a')];
function files(){
 const query=lookup.value.trim().toLowerCase();
 let hits=0;
 for(const r of rows){r.hidden=!r.textContent.toLowerCase().includes(query);if(!r.hidden)hits++}
 byId('total').textContent=hits+' of '+rows.length+' files';
 return hits;
}
function filter(){
 const query=q.value.trim().toLowerCase();
 let hits=0;
 parts.forEach((s,i)=>{
  s.hidden=query!==''&&!(s.textContent+' '+nav[i].textContent).toLowerCase().includes(query);
  nav[i].hidden=s.hidden;nav[i].style.display=s.hidden?'none':'flex';
  if(!s.hidden)hits++;
 });
 byId('intro').hidden=!!query;
 lookup.value=q.value;
 const n=files();
 byId('count').textContent=query?hits+' chapter'+(hits===1?'':'s')+' · '+n+' file'+(n===1?'':'s'):'';
 window.scrollTo(0,0);highlight();
}
function highlight(){
 const active=[...parts,byId('files')].filter(s=>!s.hidden&&s.getBoundingClientRect().top<150).at(-1);
 nav.forEach(a=>a.classList.toggle('active',a.hash==='#'+(active?.id||'s01')));
}
q.oninput=filter;lookup.oninput=files;byId('print').onclick=()=>window.print();
window.addEventListener('scroll',highlight,{passive:true});
files();highlight();
</script></body></html>`;
for(const [,href] of page.matchAll(/href="([^"]+)"/g)) {
  if(!href.startsWith('#') && href !== dest && !fs.existsSync(decodeURIComponent(href))) {
    throw Error('Missing local link '+href);
  }
}
fs.writeFileSync(dest,page+'\n');
console.log('Built '+dest+' with '+contents.length+' chapters and '+files.length+' indexed files.');
