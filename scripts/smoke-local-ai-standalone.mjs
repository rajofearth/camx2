// Requires both local model servers already running. Uses generated non-person fixture only.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { cp, mkdtemp, readFile, rm } from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import net from 'node:net';
const root=process.cwd(), entry=path.join(root,'.next/standalone');
assert.equal(process.env.CAMX2_LOCAL_AI,'1');
await cp(path.join(root,'public'),path.join(entry,'public'),{recursive:true,force:true});
await cp(path.join(root,'.next/static'),path.join(entry,'.next/static'),{recursive:true,force:true});
const scratch=await mkdtemp(path.join(os.tmpdir(),'camx2-local-ai-'));
const listener=net.createServer();
await new Promise((ok,fail)=>{listener.once('error',fail);listener.listen(0,'127.0.0.1',ok);});
const port=listener.address().port;
await new Promise(ok=>listener.close(ok));
const srv=spawn(process.execPath,['server.js'],{cwd:entry,env:{...process.env,HOSTNAME:'127.0.0.1',PORT:String(port),CAMX2_DATA_DIR:scratch,CAMX2_MODEL_DIR:path.join(entry,'public/models'),NEXT_TELEMETRY_DISABLED:'1'},stdio:['ignore','pipe','pipe']});
let logs='';srv.stdout.on('data',x=>logs+=x);srv.stderr.on('data',x=>logs+=x);
const request=(url,init={})=>fetch('http://127.0.0.1:'+port+url,{...init,signal:AbortSignal.timeout(180000)});
try {
 let health;
 for(let i=0;i<60;i++){try{const r=await request('/api/health');health=await r.json();if(r.ok)break;}catch{} await new Promise(ok=>setTimeout(ok,500));}
 assert.equal(health?.ready,true);
 assert.deepEqual(health.localAi,{vision:true,embedding:true});
 console.log('health',JSON.stringify(health));
 for(const route of ['/','/analysis','/analysis/query','/chat','/monitor']){const r=await request(route);assert.equal(r.status,200);await r.arrayBuffer();console.log('page',route,r.status);}
 const frameVideo=await readFile(path.join(root,'public/demo/test-pattern.mp4'));
 const body=new FormData();body.set('video',new Blob([frameVideo],{type:'video/mp4'}),'test-pattern.mp4');
 // Saved browser settings must not override local-model mode.
 body.set('model_config',JSON.stringify({baseUrl:'http://127.0.0.1:1',frameAnalysisModelKey:'wrong'}));
 const r=await request('/api/video-analysis/jobs',{method:'POST',body});assert.equal(r.status,200);
 let job=await r.json();assert.equal(job.provider,'local-openai');const id=job.jobId;
 const start=Date.now();
 while(!['completed','error'].includes(job.status)){
  if(Date.now()-start>180000)throw Error('Analysis timed out');
  await new Promise(ok=>setTimeout(ok,1000));
  const response=await request('/api/video-analysis/jobs/'+id);assert.equal(response.status,200);job=await response.json();
 }
 console.log('job',JSON.stringify({status:job.status,progress:job.progress,seconds:(Date.now()-start)/1000,summary:job.summary?.summaryText,error:job.error}));
 assert.equal(job.status,'completed');assert.equal(job.progress.completedFrames,4);
 const qStart=Date.now();
 const chat=await request('/api/video-analysis/jobs/'+id+'/chat',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({question:'Describe the colored pattern in the video using only available evidence.',messages:[]})});
 const result=await chat.json();console.log('chat',chat.status,JSON.stringify({...result,seconds:(Date.now()-qStart)/1000}));
 assert.equal(chat.status,200);assert.equal(result.ok,true);assert.ok(result.answer?.trim());
 console.log('Production standalone recorded analysis, retrieval, and chat completed.');
} catch(e){console.error(e);console.error(logs);process.exitCode=1;}
finally {srv.kill('SIGTERM');await new Promise(ok=>{if(srv.exitCode!==null||srv.signalCode!==null)ok();else srv.once('exit',ok);});await rm(scratch,{recursive:true,force:true});}
