import {DatabaseSync} from 'node:sqlite';
import fs from 'node:fs';
import {generateKeyPairSync, privateDecrypt, createDecipheriv, constants} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import assert from 'node:assert/strict';
import {collect,due,START,END,STOP,selectSlot,queryFor} from './collector.mjs';
const db=new DatabaseSync(':memory:');
db.exec(fs.readFileSync(new URL('./schema.sql',import.meta.url),'utf8'));
const {publicKey,privateKey}=generateKeyPairSync('rsa',{modulusLength:3072});
const env={DB:{
  prepare(sql) {
    let args=[];
    const stmt=db.prepare(sql);
    return {bind(...a){args=a;return this;}, read(){return {results:stmt.all(...args)}}};
  },
  async batch(commands) {return commands.map(c=>c.read())}
},REVISION:"a".repeat(40),DIGEST:"b".repeat(64),RECIPIENT:publicKey.export({type:"spki",format:"der"}).toString('base64')};
function unseal(base64) {
  const data=Buffer.from(base64,"base64");
  const magic=Buffer.from("BSKY72-1");
  assert.ok(data.subarray(0,8).equals(magic));
  const key=privateDecrypt({key:privateKey,oaepHash:"sha256",oaepLabel:magic,padding:constants.RSA_PKCS1_OAEP_PADDING},data.subarray(8,392));
  const d=createDecipheriv("aes-256-gcm",key,data.subarray(392,404));
  d.setAAD(magic);
  d.setAuthTag(data.subarray(-16));
  return JSON.parse(gunzipSync(Buffer.concat([d.update(data.subarray(404,-16)),d.final()])))[0];
}
assert.equal(due(START+299999),0);
assert.equal(due(START+300000),6);
assert.equal(due(END),432);
assert.equal(selectSlot(STOP,[],[]),null);
assert.equal(queryFor(431).until,"2026-12-20T23:01:00+00:00");
let time=START+10*3600000+360000;
const fake=async()=>Response.json({posts:[{uri:"fake",record:{createdAt:"2026-12-18T00:00:12Z",text:"synthetic only",langs:["en"]}}]});
await collect(env,time,async()=>new Response("retry",{status:429,headers:{"Retry-After":"300"}}),()=>time);
assert.equal(unseal(db.prepare("SELECT encrypted FROM incidents").get().encrypted).error,"fetch-429");
await collect(env,time+120000,fake,()=>time+120000);
assert.equal(db.prepare("SELECT count(*) AS n FROM snapshots").get().n,0);
const log=console.log;
console.log=()=>{};
for (let t=time+360000;t<END;t+=120000) {
  if ((t/60000)%17!==0) await collect(env,t,fake,()=>t);
}
console.log=log;
const rows=db.prepare("SELECT * FROM snapshots ORDER BY slot").all();
assert.equal(rows.length,432);
assert.equal(db.prepare("SELECT count(*) AS n FROM retries").get().n,0);
rows.forEach((r,i)=>{
  const rec=unseal(r.encrypted);
  assert.equal(rec.query.since,queryFor(i).since);
  assert.equal(rec.posts[0].text,"synthetic only");
  assert.equal(rec.posts[0].backfilled,Boolean(r.backfilled));
  assert.equal(rec.topic,queryFor(i).q);
  assert.ok(!r.encrypted.includes("synthetic only"));
});
const first=rows[0].encrypted;
await collect(env,END,()=>assert.fail("duplicate"),()=>END);
assert.equal(first,db.prepare("SELECT encrypted FROM snapshots WHERE slot=0").get().encrypted);
console.log("PASS simulated late start, rate limits, interruptions, encrypted recovery and 432 unique slots.");
