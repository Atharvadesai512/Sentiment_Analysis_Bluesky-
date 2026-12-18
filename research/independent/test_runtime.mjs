import {Miniflare,convertV4MiniflareOptions} from "../../.cache/bluesky-cf/node_modules/miniflare/dist/src/index.js";
import {generateKeyPairSync} from "node:crypto";
import fs from "node:fs";
import assert from "node:assert/strict";
const pair=generateKeyPairSync("rsa",{modulusLength:3072});
const worker=fs.readFileSync(".cache/bluesky-cf/build/entry.js","utf-8");
assert.ok(worker.includes("await collect(env);"), "Build changed. Refuse to start with live fetch.");
const runtime=new Miniflare(convertV4MiniflareOptions({name:"check",
  modules:true,
  script:worker.replace('await collect(env);','await collect(env,START+600000,async()=>Response.json({posts:[{uri:"fixture",record:{text:"private example"}}]}),()=>START+600001);'),
  compatibilityDate:"2026-06-01",
  d1Databases:["DB"],
  bindings:{RECIPIENT:pair.publicKey.export({format:"der",type:"spki"}).toString('base64'),DIGEST:"b".repeat(64),REVISION:"a".repeat(40)},
}));
try {
 const db=await runtime.getD1Database("DB");
 await db.exec(fs.readFileSync('research/independent/schema.sql','utf-8').replace(/\s+/g,' ').replaceAll(';',';\n').trim());
 const instance=await runtime.getWorker("check");
 for(let i=0;i<8;i++) await instance.scheduled({cron:'*/2 * 18-20 12 *'});
 const res=await db.prepare("select count(*) as n from snapshots where post_count=1").first();
 assert.equal(res.n,6);
 console.log("Verified six synthetic encrypted snapshots in local Cloudflare runtime.");
} finally {await runtime.dispose()}
