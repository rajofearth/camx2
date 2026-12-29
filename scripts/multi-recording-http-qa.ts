import assert from "node:assert/strict";
import { spawn, type ChildProcess } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, rm } from "node:fs/promises";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import type { PersistedVideoAnalysisJob } from "@/lib/video-analysis/domain/internal";

async function main() {
  const root = await mkdtemp(path.join(os.tmpdir(), "camx2-http-evidence-qa-"));
  let child: ChildProcess | undefined;
  const portProbe = net.createServer();
  portProbe.listen(0, "127.0.0.1");
  await once(portProbe, "listening");
  const address = portProbe.address();
  if (!address || typeof address === "string") throw new Error("Unable to allocate QA port");
  const port = address.port;
  portProbe.close();
  await once(portProbe, "close");
  try {
    process.env.CAMX2_EVIDENCE_MODE = "1";
    process.env.CAMX2_DATA_DIR = root;
    const { LocalVideoAnalysisStore } = await import("@/lib/video-analysis/storage/local-store");
    const store = new LocalVideoAnalysisStore();
    const ids = ["10000000-0000-4000-8000-000000000001","10000000-0000-4000-8000-000000000002"];
    for (let i=0;i<ids.length;i++) {
      const fingerprint=(i===0?"a":"b").repeat(64), color=i===0?"red":"blue";
      const job: PersistedVideoAnalysisJob = {
        ok:true,jobId:ids[i],fingerprint,sourceFileName:`SYNTHETIC_${color}.webm`,status:"completed",
        progress:{stage:"completed",totalFrames:2,completedFrames:2,completionRatio:1},
        provider:"local-evidence",providerConfig:{provider:"local-evidence",baseUrl:"local-evidence://offline",apiToken:"",frameModelKey:"synthetic-test",summaryModelKey:"synthetic-test",embeddingModelKey:"none"},
        cache:{fingerprint,cacheHit:false,source:"upload"},createdAt:"2026-01-01T00:00:00Z",updatedAt:"2026-01-01T00:00:00Z",
      };
      await store.saveJob(job);
      for (let frameIndex=0;frameIndex<2;frameIndex++) {
        const timestampMs=frameIndex*1000.5;
        await store.saveFrameArtifact(fingerprint,{frameIndex,timestampMs,timestampLabel:String(timestampMs),sceneSummary:"Synthetic only",visibleObjects:[],events:[],continuityNotes:[],rawText:"SYNTHETIC_NOT_RETURNED",modelKey:"synthetic-test",latencyMs:0,imagePath:"/SYNTHETIC_NOT_RETURNED/image.png",width:320,height:180,
          observation:{version:1,colors:[{label:color,percent:100}],meanBrightnessPercent:50,changedPixelPercent:frameIndex?0:null,detector:"unavailable",candidates:[]}});
      }
    }
    child=spawn(process.execPath,[path.resolve("node_modules/next/dist/bin/next"),"dev","--hostname","127.0.0.1","--port",String(port)],{
      env:{...process.env,NEXT_TELEMETRY_DISABLED:"1"},stdio:["ignore","pipe","pipe"],
    });
    let recent="";
    for(const stream of [child.stdout,child.stderr]) stream?.on("data",data=>{recent=(recent+String(data)).slice(-12000);});
    const endpoint=`http://127.0.0.1:${port}/api/video-analysis/query`;
    const post=async(body:unknown,headers:Record<string,string>={})=>{
      const response=await fetch(endpoint,{method:"POST",headers:{"content-type":"application/json",...headers},body:JSON.stringify(body),signal:AbortSignal.timeout(60000)});
      const raw=await response.text();
      assert.ok(!raw.includes("SYNTHETIC_NOT_RETURNED")&&!raw.includes(root));
      return {status:response.status,body:JSON.parse(raw)};
    };
    let first;
    const deadline=Date.now()+90000;
    while(Date.now()<deadline&&child.exitCode===null) {
      try { first=await post({recordingIds:ids,intent:"colors"}); break; } catch(error) {
        if (error instanceof SyntaxError || error instanceof assert.AssertionError) throw error;
        await delay(1000);
      }
    }
    if (!first) throw new Error("Next QA server did not become ready: "+recent.replaceAll(root,"<qa-root>"));
    assert.equal(first.status,200);assert.equal(first.body.answerStatus,"supported");assert.equal(first.body.citations.length,4);
    assert.equal(new Set(first.body.citations.map((c:{id:string})=>c.id)).size,4);console.log("HTTP actual Next: two selected recordings, 4 model-free citations");
    const scoped=await post({recordingIds:[ids[0]],intent:"overview",ranges:[{recordingId:ids[0],startMs:1000,endMs:1001}]});
    assert.equal(scoped.body.citations.length,1);assert.equal(scoped.body.citations[0].startMs,1000.5);console.log("HTTP actual Next: exact fractional PTS range");
    assert.equal((await post({recordingIds:ids,intent:"overview",frames:[]})).status,400);console.log("HTTP actual Next: caller-supplied frames rejected");
    assert.equal((await post({recordingIds:ids,intent:"overview"},{origin:"https://example.com"})).status,403);console.log("HTTP actual Next: cross-origin request blocked");
    const absent=await post({recordingIds:ids,intent:"candidates",candidateLabel:"elephant"});
    assert.equal(absent.body.answerStatus,"insufficient");assert.equal(absent.body.citations.length,0);console.log("HTTP actual Next: absence not certified");
    console.log("5/5 real Next HTTP checks passed");
  } finally {
    if(child&&child.exitCode===null) {
      const exited=once(child,"exit");child.kill("SIGTERM");
      const done=await Promise.race([exited.then(()=>true),delay(8000,false)]);
      if(!done){child.kill("SIGKILL");await exited;}
    }
    await rm(root,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
