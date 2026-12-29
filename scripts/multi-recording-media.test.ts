import assert from "node:assert/strict";
import { mkdtemp, rm, symlink, unlink, writeFile } from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { test } from "node:test";
import type { PersistedVideoAnalysisJob } from "@/lib/video-analysis/domain/internal";
test("recording catalog and media route, actual isolated files",async t=>{
 const root=await mkdtemp(path.join(os.tmpdir(),"camx2-catalog-media-test-"));
 process.env.CAMX2_DATA_DIR=root;process.env.CAMX2_EVIDENCE_MODE="1";
 try{
  const {LocalVideoAnalysisStore}=await import("@/lib/video-analysis/storage/local-store");
  const {GET:catalog}=await import("@/app/api/video-analysis/query/catalog/route");
  const {GET:media}=await import("@/app/api/video-analysis/query/media/[jobId]/route");
  const {sourceVideoPath}=await import("@/lib/video-analysis/storage/paths");
  const store=new LocalVideoAnalysisStore();
  const good="10000000-0000-4000-8000-000000000001",bad="10000000-0000-4000-8000-000000000002";
  const sha="a".repeat(64);
  const job:PersistedVideoAnalysisJob={ok:true,jobId:good,fingerprint:sha,sourceFileName:"C:\\SYNTHETIC_PATH\\demo.webm",status:"completed",progress:{stage:"completed",totalFrames:3,completedFrames:3,completionRatio:1},provider:"local-evidence",providerConfig:{provider:"local-evidence",baseUrl:"local-evidence://offline",apiToken:"",frameModelKey:"synthetic-test",summaryModelKey:"synthetic-test",embeddingModelKey:"none"},cache:{fingerprint:sha,cacheHit:false,source:"upload"},createdAt:"2026-01-01T00:00:00Z",updatedAt:"2026-01-01T00:00:00Z"};
  await store.saveJob(job);
  const otherFingerprint="b".repeat(64);await store.saveJob({...job,jobId:bad,fingerprint:otherFingerprint,provider:"local-openai",sourceFileName:"OTHER_PROVIDER.webm",cache:{fingerprint:otherFingerprint,cacheHit:false,source:"upload"},providerConfig:{...job.providerConfig,provider:"local-openai"}});
  // Synthetic byte fixture tests transport only; actual decode/seek is a separate browser gate.
  const bytes=Buffer.from("0123456789abcdef");await store.writeSourceVideo(sha,job.sourceFileName,bytes);
  const request=(headers:Record<string,string>={})=>new Request("http://127.0.0.1/api/video-analysis/query/media",{headers:{host:"127.0.0.1",...headers}});
  const get=(headers:Record<string,string>={},id=good)=>media(request(headers),{params:Promise.resolve({jobId:id})});
  await t.test("catalog excludes other provider, never exposes local path",async()=>{
   const r=await catalog(request());assert.equal(r.status,200);const raw=await r.text();assert.ok(!raw.includes("SYNTHETIC_PATH")&&!raw.includes("OTHER_PROVIDER")&&!raw.includes(root));const data=JSON.parse(raw);assert.equal(data.jobs.length,1);assert.equal(data.jobs[0].sourceName,"demo.webm");
  });
  await t.test("whole source exact bytes",async()=>{const r=await get();assert.equal(r.status,200);assert.equal(r.headers.get("content-type"),"video/webm");assert.deepEqual(Buffer.from(await r.arrayBuffer()),bytes);});
  await t.test("exact byte range and suffix range",async()=>{
   const r=await get({range:"bytes=3-7"});assert.equal(r.status,206);assert.equal(r.headers.get("content-range"),"bytes 3-7/16");assert.equal(await r.text(),"34567");
   const tail=await get({range:"bytes=-4"});assert.equal(tail.status,206);assert.equal(await tail.text(),"cdef");
  });
  await t.test("bad ranges and non-evidence/invalid caller denied",async()=>{
   for(const range of ["bytes=99-","bytes=3-2","bytes=0-1,3-4","bytes=-0","bytes=0-999999999999999999999"])assert.equal((await get({range})).status,416);
   assert.equal((await get({},bad)).status,404);assert.equal((await get({origin:"https://example.com"})).status,403);assert.equal((await get({},"../secret")).status,400);
  });
  await t.test("disabled profile denied",async()=>{process.env.CAMX2_EVIDENCE_MODE="0";try{assert.equal((await catalog(request())).status,403);assert.equal((await get()).status,403);}finally{process.env.CAMX2_EVIDENCE_MODE="1";}});
  await t.test("symlink leaf refused",async()=>{
   const expected=sourceVideoPath(sha,job.sourceFileName),outside=path.join(root,"synthetic-other.txt");await writeFile(outside,"SYNTHETIC_OTHER");await unlink(expected);await symlink(outside,expected);
   assert.equal((await get()).status,404);
  });
 }finally{await rm(root,{recursive:true,force:true});}
});
