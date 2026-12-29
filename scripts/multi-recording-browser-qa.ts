import assert from "node:assert/strict";
import { spawn, execFileSync, type ChildProcess } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import type { PersistedVideoAnalysisJob } from "@/lib/video-analysis/domain/internal";

async function port():Promise<number>{
 const p=net.createServer();p.listen(0,"127.0.0.1");await once(p,"listening");
 const a=p.address();if(!a||typeof a==="string")throw Error("No QA port");
 p.close();await once(p,"close");return a.port;
}
async function stop(child:ChildProcess|undefined){
 if(!child||child.exitCode!==null)return;const done=once(child,"exit");child.kill("SIGTERM");
 if(!await Promise.race([done.then(()=>true),delay(5000,false)])){child.kill("SIGKILL");await done;}
}
class CDP{
 private id=0;
 private waiting=new Map<number,{resolve:(value:any)=>void,reject:(value:unknown)=>void}>();
 constructor(private ws:WebSocket){ws.addEventListener("message",e=>{const m=JSON.parse(String(e.data));const w=this.waiting.get(m.id);if(w){this.waiting.delete(m.id);m.error?w.reject(Error(JSON.stringify(m.error))):w.resolve(m.result);}});}
 async call(method:string,params:Record<string,unknown>={}):Promise<any>{
  const id=++this.id;
  return new Promise((resolve,reject)=>{this.waiting.set(id,{resolve,reject});this.ws.send(JSON.stringify({id,method,params}));});
 }
 async evaluate(expression:string):Promise<any>{
  const x=await this.call("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});
  if(x.exceptionDetails)throw Error(JSON.stringify(x.exceptionDetails));return x.result.value;
 }
 async until(expression:string,timeout=45000){
  const end=Date.now()+timeout;
  while(Date.now()<end){if(await this.evaluate(expression))return;await delay(300);}
  throw Error("Page condition not met: "+expression);
 }
}
async function main(){
 const browserPath=process.env.CAMX2_QA_CHROME;if(!browserPath)throw Error("CAMX2_QA_CHROME must explicitly identify the trusted headless browser");
 const output=process.env.CAMX2_QA_OUTPUT;if(!output)throw Error("CAMX2_QA_OUTPUT is required");
 const root=await mkdtemp(path.join(os.tmpdir(),"camx2-browser-qa-"));
 let next:ChildProcess|undefined,browser:ChildProcess|undefined,ws:WebSocket|undefined;
 try{
  const serverPort=await port(),browserPort=await port();
  process.env.CAMX2_EVIDENCE_MODE="1";process.env.CAMX2_DATA_DIR=root;
  const {LocalVideoAnalysisStore}=await import("@/lib/video-analysis/storage/local-store");const store=new LocalVideoAnalysisStore();
  const ids=["10000000-0000-4000-8000-000000000001","10000000-0000-4000-8000-000000000002"];
  for(let i=0;i<2;i++){
   const fingerprint=(i===0?"a":"b").repeat(64),color=i===0?"red":"blue",filename=`Synthetic-${color}.webm`;
   const temporary=path.join(root,filename);
   execFileSync("ffmpeg",["-nostdin","-v","error","-f","lavfi","-i",`color=c=${color}:s=320x180:d=3:r=25`,"-an","-c:v","libvpx-vp9","-threads","2","-y",temporary]);
   const job:PersistedVideoAnalysisJob={ok:true,jobId:ids[i],fingerprint,sourceFileName:filename,status:"completed",progress:{stage:"completed",totalFrames:3,completedFrames:3,completionRatio:1},provider:"local-evidence",providerConfig:{provider:"local-evidence",baseUrl:"local-evidence://offline",apiToken:"",frameModelKey:"synthetic-test",summaryModelKey:"synthetic-test",embeddingModelKey:"none"},cache:{fingerprint,cacheHit:false,source:"upload"},createdAt:"2026-01-01T00:00:00Z",updatedAt:"2026-01-01T00:00:00Z"};
   await store.saveJob(job);await store.writeSourceVideo(fingerprint,filename,await readFile(temporary));
   for(let frameIndex=0;frameIndex<3;frameIndex++)await store.saveFrameArtifact(fingerprint,{frameIndex,timestampMs:frameIndex*1000,timestampLabel:String(frameIndex),sceneSummary:"Synthetic QA",visibleObjects:[],events:[],continuityNotes:[],rawText:"Synthetic only",modelKey:"synthetic-test",latencyMs:0,imagePath:"/SYNTHETIC/unused.png",width:320,height:180,observation:{version:1,colors:[{label:color,percent:100}],meanBrightnessPercent:i?30:40,changedPixelPercent:frameIndex?0:null,detector:"unavailable",candidates:[]}});
  }
  next=spawn(process.execPath,[path.resolve("node_modules/next/dist/bin/next"),"dev","--hostname","127.0.0.1","--port",String(serverPort)],{env:{...process.env,NEXT_TELEMETRY_DISABLED:"1"},stdio:["ignore","pipe","pipe"]});
  let nextLog="",browserLog="";
  for(const stream of [next.stdout,next.stderr])stream?.on("data",d=>nextLog=(nextLog+String(d)).slice(-8000));
  const base=`http://127.0.0.1:${serverPort}`;
  const readiness=Date.now()+90000;
  let catalogReady=false;
  while(Date.now()<readiness&&next.exitCode===null){
   try{const r=await fetch(base+"/api/video-analysis/query/catalog",{signal:AbortSignal.timeout(60000)});const data=await r.json();if(r.ok&&data.jobs?.length===2){catalogReady=true;break;}}catch{}
   await delay(500);
  }
  if(!catalogReady)throw Error("Next did not start: "+nextLog);
  console.log("Browser QA: isolated Next catalog ready");
  browser=spawn(browserPath,["--headless","--disable-gpu","--disable-dev-shm-usage",`--remote-debugging-port=${browserPort}`,`--user-data-dir=${path.join(root,"browser-profile")}`,"about:blank"],{stdio:["ignore","pipe","pipe"]});
  for(const s of [browser.stdout,browser.stderr])s?.on("data",d=>browserLog=(browserLog+String(d)).slice(-8000));
  let target:any;const end=Date.now()+25000;
  while(Date.now()<end&&browser.exitCode===null){
   try{const r=await fetch(`http://127.0.0.1:${browserPort}/json/list`);target=(await r.json()).find((x:any)=>x.type==="page");if(target)break;}catch{}
   await delay(300);
  }
  if(!target)throw Error("Sandboxed headless browser unavailable: "+browserLog);
  console.log("Browser QA: sandboxed Chrome started");
  ws=new WebSocket(target.webSocketDebuggerUrl);await once(ws,"open");const cdp=new CDP(ws);
  await cdp.call("Page.enable");await cdp.call("Emulation.setDeviceMetricsOverride",{width:1440,height:1000,deviceScaleFactor:1,mobile:false});
  await cdp.call("Page.navigate",{url:base+"/analysis/multi"});
  await cdp.until("document.querySelectorAll('input[type=checkbox]').length===2",90000);
  await cdp.evaluate("Array.from(document.querySelectorAll('input[type=checkbox]')).forEach(el=>el.click());");
  await cdp.until("document.body.innerText.includes('2/8 selected')");
  await cdp.evaluate("Array.from(document.querySelectorAll('button')).find(b=>b.innerText==='Query selected recordings').click()");
  await cdp.until("document.body.innerText.includes('Samples found across all selected sources.')");
  const links=await cdp.evaluate("Array.from(document.querySelectorAll('button[aria-label^=Inspect]')).map(b=>b.getAttribute('aria-label'))");
  assert.equal(links.length,6);console.log("Browser: selected two actual persisted recordings and rendered six citation buttons");
  await cdp.evaluate("Array.from(document.querySelectorAll('button[aria-label^=Inspect]')).find(b=>b.getAttribute('aria-label').endsWith('0:01.000')).click()");
  await cdp.until("document.querySelector('video')?.readyState>=2&&Math.abs(document.querySelector('video').currentTime-1)<.15");
  console.log("Browser: clicked actual citation and decoded/seeks original synthetic video to 1s");
  const screenshot=await cdp.call("Page.captureScreenshot",{format:"png"});await writeFile(path.join(output,"multi-recording-desktop.png"),Buffer.from(screenshot.data,"base64"));
  await cdp.call("Emulation.setDeviceMetricsOverride",{width:390,height:860,deviceScaleFactor:1,mobile:true});
  await delay(500);
  const overflow=await cdp.evaluate("document.documentElement.scrollWidth>window.innerWidth+2");
  assert.equal(overflow,false);
  await cdp.evaluate("Array.from(document.querySelectorAll('button[aria-label^=Inspect]')).find(b=>b.getAttribute('aria-label').endsWith('0:02.000')).click()");
  await cdp.until("document.querySelector('video')?.readyState>=2&&Math.abs(document.querySelector('video').currentTime-2)<.15");
  await delay(800);
  assert.equal(await cdp.evaluate("document.activeElement?.textContent.includes('Source preview')"),true);
  const mobile=await cdp.call("Page.captureScreenshot",{format:"png"});await writeFile(path.join(output,"multi-recording-mobile.png"),Buffer.from(mobile.data,"base64"));
  console.log("Browser: 390px layout, clicked citation scrolls/focuses source and seeks to 2s without horizontal overflow");
  console.log("3/3 actual rendered browser checks passed");
 }finally{ws?.close();await stop(browser);await stop(next);await rm(root,{recursive:true,force:true});}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
