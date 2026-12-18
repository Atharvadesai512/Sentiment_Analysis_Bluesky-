/** Cloudflare scheduled Worker. No public HTTP route, GitHub client or raw-text logs. */
const HOUR = 3600000, MIN = 60000;
export const START = Date.parse('2026-12-18T00:00:00Z');
export const END = START + 72*HOUR;
export const STOP = END + 12*HOUR;
const topics = ['weather','news','game','work','life','art'];
const iso = ms => new Date(ms).toISOString().replace('.000Z','+00:00');
const stamp = ms => new Date(ms).toISOString().replace('Z','+00:00');
const enc = new TextEncoder();
const magic = enc.encode("BSKY72-1");

function b64(bytes) {
  let text = '';
  for (let i=0; i<bytes.length; i+=16384) text += String.fromCharCode(...bytes.subarray(i,i+16384));
  return btoa(text);
}

export async function seal(data, recipient) {
  const pub = Uint8Array.from(atob(recipient), c=>c.charCodeAt(0));
  const key = await crypto.subtle.importKey("spki",pub,{name:"RSA-OAEP",hash:"SHA-256"},false,["encrypt"]);
  const session = crypto.getRandomValues(new Uint8Array(32));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const wrapped = await crypto.subtle.encrypt({name:"RSA-OAEP",label:magic},key,session);
  const aes = await crypto.subtle.importKey("raw",session,"AES-GCM",false,["encrypt"]);
  const payload = new Response(JSON.stringify([data])).body.pipeThrough(new CompressionStream("gzip"));
  const zipped = await new Response(payload).arrayBuffer();
  const ciphertext = await crypto.subtle.encrypt({name:"AES-GCM",iv,additionalData:magic},aes,zipped);
  const bytes = await new Blob([magic,wrapped,iv,ciphertext]).arrayBuffer();
  return b64(new Uint8Array(bytes));
}

export function due(now) {
  return Math.min(432, Math.max(0,6*(1+Math.floor((now-START-5*MIN)/HOUR))));
}
export function selectSlot(now,saved,retries) {
  if (now>=STOP || now<START+5*MIN) return null;
  const n=due(now);
  const done=new Set(saved.map(x=>x.slot));
  const wait=new Map(retries.map(x=>[x.slot,x]));
  if (retries.some(x=>x.last_status===429 && x.retry_after>now)) return null;
  // Current hour first, then oldest missing. A failing query cannot block later topics.
  for (let i=0; i<n; ++i) {
    const slot=i<6 ? n-6+i : i-6;
    const retry=wait.get(slot);
    if (!done.has(slot) && (!retry || retry.retry_after<=now)) return slot;
  }
  return null;
}

export function queryFor(slot) {
  const hour=START+Math.floor(slot/6)*HOUR;
  return {q:topics[slot%6],lang:"en",sort:"latest",limit:100,since:iso(hour),until:iso(hour+MIN)};
}

export async function collect(env,now=Date.now(),request=fetch,clock=Date.now) {
  if (now<START+5*MIN || now>=STOP) return;
  const db=env.DB;
  const [saved,retries]=await db.batch([
    db.prepare("SELECT slot FROM snapshots"),
    db.prepare("SELECT slot, attempts, retry_after, last_status FROM retries")
  ]);
  const slot=selectSlot(now,saved.results,retries.results);
  if (slot===null) return;
  const query=queryFor(slot);
  const url="https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?"+new URLSearchParams(query);
  const run=String(now)+"-"+String(slot+1);
  const provenance={run,git_commit:env.REVISION,config_sha256:env.DIGEST,seed:42,utc:stamp(now),
    source:"Cloudflare D1",limitation:"Coverage only. Targets are model-generated."};
  const base={topic:query.q,hour:query.since,provenance};
  let status=0, data, retryAfter=0;
  try {
    const response=await request(url,{redirect:"error",signal:AbortSignal.timeout(20000)});
    status=response.status;
    const header=response.headers.get("Retry-After");
    if (header) retryAfter=/^\d+$/.test(header)? now+Number(header)*1000 : Date.parse(header)||0;
    if (!response.ok) throw new Error("HTTP");
    data=await response.json();
    if (!Array.isArray(data?.posts) || data.posts.length>100) throw new Error("schema");
  } catch {
    const attempts=1+(retries.results.find(x=>x.slot===slot)?.attempts||0);
    const retry=Math.max(retryAfter,now+MIN*Math.min(60,2**Math.min(attempts,6)));
    const record={...base,attempt:1+(attempts-1)%4,error:"fetch-"+status,fetched:stamp(clock())};
    const bytes=await seal(record,env.RECIPIENT);
    await db.batch([
      db.prepare("INSERT OR IGNORE INTO incidents VALUES(?,?,?,?)").bind(run,slot,status,bytes),
      db.prepare("INSERT OR REPLACE INTO retries VALUES(?,?,?,?,?)").bind(slot,attempts,retry,status,record.fetched)
    ]);
    console.warn("Retry pending",slot,status,attempts);
    return;
  }
  const time=clock(), backfilled=time>=Date.parse(query.since)+HOUR;
  const posts=data.posts.map(p=>({
    uri:p?.uri??null,created_at:p?.record?.createdAt??null,text:p?.record?.text??null,
    langs:p?.record?.langs??null,backfilled,
    repost:p?.record?.$type==="app.bsky.feed.repost" || String(p?.reason?.$type||"").endsWith("reasonRepost")
  }));
  const partial=Boolean(data.cursor)||posts.length>=100;
  const record={...base,query,fetched:stamp(time),posts,partial,backfilled};
  const bytes=await seal(record,env.RECIPIENT);
  await db.batch([
    db.prepare("INSERT OR IGNORE INTO snapshots VALUES(?,?,?,?,?,?,?)")
       .bind(slot,run,record.fetched,posts.length,+partial,+backfilled,bytes),
    db.prepare("DELETE FROM retries WHERE slot=?").bind(slot)
  ]);
  console.log("Saved slot",slot,"returned",posts.length,"due",due(time));
}

export default {
  async scheduled(event, env) { await collect(env); }
};
