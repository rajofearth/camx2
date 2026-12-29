// Actual production output smoke. Uses only generated synthetic media and
// local requests; never opens a browser camera or contacts a model provider.
import { spawn, execFileSync } from "node:child_process";
import { cp, mkdir, mkdtemp, readFile, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import assert from "node:assert/strict";
import net from "node:net";

const root = process.cwd(), entry = path.join(root, ".next/standalone");
execFileSync(process.execPath,["scripts/finalize-standalone.mjs"],{stdio:"inherit"});
const scratch = await mkdtemp(path.join(tmpdir(),"camx2-standalone-"));
const media = path.join(scratch,"media");
await mkdir(media);
await cp(path.join(root,"public"),path.join(entry,"public"),{recursive:true,force:true});
await cp(path.join(root,".next/static"),path.join(entry,".next/static"),{recursive:true,force:true});
const clip = path.join(root,"public/demo/test-pattern.mp4");
await cp(clip,path.join(media,"test-pattern.mp4"));
await writeFile(path.join(scratch,"outside.mp4"),"test fixture");
const frame = path.join(scratch,"test.png");
execFileSync(process.env.FFMPEG_PATH || "ffmpeg",["-hide_banner","-loglevel","error","-y","-i",clip,"-frames:v","1",frame]);
const probe = net.createServer();
await new Promise((resolve,reject)=>{probe.once("error",reject);probe.listen(0,"127.0.0.1",resolve);});
const port = probe.address().port;
await new Promise(resolve=>probe.close(resolve));
const server = spawn(process.execPath,["server.js"],{
  cwd:entry,
  env:{...process.env,HOSTNAME:"127.0.0.1",PORT:String(port),
    CAMX2_EXECUTION_PROVIDER:"cpu",CAMX2_MODEL_DIR:path.join(entry,"public/models"),
    CAMX2_DATA_DIR:path.join(scratch,"data"),CAMX2_MEDIA_ROOT:media,
    CAMX2_ENABLE_NETWORK_RELAY:"0",LMSTUDIO_BASE_URL:"http://127.0.0.1:1",NEXT_TELEMETRY_DISABLED:"1"},
  stdio:["ignore","pipe","pipe"]
});
let logs="";server.stdout.on("data",d=>logs+=d);server.stderr.on("data",d=>logs+=d);
const url = `http://127.0.0.1:${port}`;
const fetchLocal = (pathname,options={}) => fetch(url+pathname,{...options,signal:AbortSignal.timeout(120000)});
try {
  let health;
  for (let i=0;i<60;i++) {
    try { const r=await fetchLocal("/api/health"); health=await r.json(); if(r.ok)break; }
    catch {}
    await new Promise(r=>setTimeout(r,500));
  }
  assert.equal(health?.ready,true);console.log("health",JSON.stringify(health));
  for (const route of ["/","/monitor","/operations","/analysis","/analysis/query","/chat","/settings","/settings/model-configuration"]) {
    const r=await fetchLocal(route);assert.equal(r.status,200,route);await r.arrayBuffer();console.log("route",route,r.status);
  }
  for (const [file, size] of Object.entries({"yolo11n.onnx":10635437,"rf-detr-seg-nano.onnx":122610239})) {
    const r=await fetchLocal("/models/"+file,{method:"HEAD"});assert.equal(r.status,200);console.log("asset",file,r.headers.get("content-length"));if(health.models[file.startsWith("yolo")?"yolo":"rfdetr"])assert.equal(Number(r.headers.get("content-length")),size);
  }
  const demo=await fetchLocal("/demo/test-pattern.mp4",{method:"HEAD"});assert.equal(demo.status,200);console.log("demo",demo.headers.get("content-length"));
  const relay=await fetchLocal("/api/camera-file?source="+encodeURIComponent(path.join(media,"test-pattern.mp4")),{headers:{Range:"bytes=0-99"}});
  assert.equal(relay.status,206);assert.equal((await relay.arrayBuffer()).byteLength,100);
  const denied=await fetchLocal("/api/camera-file?source="+encodeURIComponent(path.join(scratch,"outside.mp4")));assert.equal(denied.status,400);
  const netDenied=await fetchLocal("/api/camera-stream?source="+encodeURIComponent("rtsp://example.invalid/dead"));assert.equal(netDenied.status,400);
  const originDenied=await fetchLocal("/api/health",{headers:{Origin:"https://example.invalid"}});if(process.env.CAMX2_SMOKE_REQUIRE_PROXY !== "0") assert.equal(originDenied.status,403);
  console.log("local relay, external-path/network/origin denial",206,denied.status,netDenied.status,originDenied.status);
  for (const model of ["yolo","rfdetr"]) {
    const form=new FormData();form.set("model",model); form.set("frame",new Blob([await readFile(frame)],{type:"image/png"}),"synthetic.png");
    const start=performance.now(); const response=await fetchLocal("/api/detect",{method:"POST",body:form});
    const result=await response.json();console.log("detector",model,response.status,JSON.stringify({ok:result.ok,frame:result.frame,count:result.detections?.length,latencyMs:Math.round(performance.now()-start),error:result.message}));
    if(health.models[model]) {assert.equal(response.status,200);assert.equal(result.ok,true);}
    else assert.equal(response.status,503);
  }
  console.log("standalone smoke passed; no camera/person data or LLM provider calls");
} catch(error) {console.error(error);console.error(logs);process.exitCode=1;}
finally {
  server.kill("SIGTERM");
  await new Promise(resolve=>{if(server.exitCode!==null||server.signalCode!==null)resolve();else server.once("exit",resolve)});
  await rm(scratch,{recursive:true,force:true});
}
