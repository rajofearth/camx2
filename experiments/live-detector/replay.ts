/** Public-clip replay benchmark. No camera, downloads, model acquisition, or network access. */
import { readFileSync, readdirSync, writeFileSync, statSync } from 'node:fs';
import { performance } from 'node:perf_hooks';
import { createHash } from 'node:crypto';
import { availableParallelism, cpus } from 'node:os';
import { join } from 'node:path';
import * as ort from 'onnxruntime-node';
import sharp from 'sharp';
import { preprocess, type ImageInfo } from '../../app/api/detect/_lib/preprocess';
import { postprocessRfDetr, postprocessYolo, postprocessYolo26 } from '../../app/api/detect/_lib/postprocess';
import { getInputName, getOutputNames } from '../../app/api/detect/_lib/model';
import { cocoClassName } from '../../app/lib/coco';
import type { DetectionModel } from '../../app/lib/types';

type Variant = DetectionModel | 'yolo-stretch';
const [variantArg, directory, sourceFpsArg, durationArg, offeredFpsArg, outputPath, mode='paced'] = process.argv.slice(2);
const variant=variantArg as Variant;
const sourceFps=Number(sourceFpsArg), duration=Number(durationArg), offeredFps=Number(offeredFpsArg);
if (!['yolo','yolo-stretch','yolo26','rfdetr'].includes(variant) || !directory || !outputPath || !['paced','fixed'].includes(mode) || !Number.isInteger(sourceFps) || sourceFps<1 || sourceFps>60 || !Number.isFinite(duration) || duration<30 || duration>300 || !Number.isInteger(offeredFps) || offeredFps<1 || sourceFps%offeredFps!==0) {
  throw new Error('Usage: replay.ts {yolo|yolo-stretch|yolo26|rfdetr} <JPEG directory> <source FPS 1-60> <seconds 30-300> <offered FPS divisor> <output.json> [paced|fixed]');
}
const model:DetectionModel=variant==='yolo-stretch'?'yolo':variant;
const models={
 yolo:{file:'yolo11n.onnx',sha:'f7851911471815d0d9a90a2f5fa8867cf655d5680b3e79ff47a6f16df821c1be'},
 yolo26:{file:'yolo26n.onnx',sha:'2e947b787d9e787b93a16772a5f55b1d4d8c4d86f53146149c5d6a642442d6f7'},
 rfdetr:{file:'rf-detr-seg-nano.onnx',sha:'8d4ee9744d56cbdfe0de410bd248bbc95362c8709926c079e4ff44645f78df6e'},
} as const;
const modelPath=join(process.env.CAMX2_MODEL_DIR??'public/models',models[model].file);
const bytes=statSync(modelPath).size;
const sha256=createHash('sha256').update(readFileSync(modelPath)).digest('hex');
if(sha256!==models[model].sha) throw new Error('Pinned model hash mismatch; supply verified local model, no automatic download.');
const files=readdirSync(directory).filter(f=>/^\d+\.jpg$/.test(f)).sort();
if(files.length<Math.floor(duration*sourceFps)||files.length>18001)throw new Error('Unexpected number of frames');
const loadLimits=files.reduce((total,f)=>{const n=statSync(join(directory,f)).size;if(n>1024*1024)throw Error('Frame too large for replay');return total+n},0);
if(loadLimits>256*1024*1024)throw Error('Replay frame set exceeds 256MiB memory limit');
const frames=files.map(f=>readFileSync(join(directory,f)));
const wait=(ms:number)=>new Promise<void>(r=>setTimeout(r,Math.max(0,ms)));
function summary(values:number[]){if(!values.length)return null;const a=[...values].sort((x,y)=>x-y);const q=(p:number)=>a[Math.min(a.length-1,Math.ceil(p*a.length)-1)];return {p50:q(.5),p95:q(.95),max:a.at(-1),mean:a.reduce((s,v)=>s+v,0)/a.length};}

// Geometry baseline of b851ccfc only, intentionally not used by app runtime.
async function legacyStretch(buffer:Buffer):Promise<{tensor:ort.Tensor,image:ImageInfo}>{
 const metadata=await sharp(buffer).metadata();const origWidth=metadata.width,origHeight=metadata.height;
 if(!origWidth||!origHeight)throw Error('Invalid dimensions');
 const raw=await sharp(buffer).removeAlpha().resize(640,640,{fit:'fill',kernel:sharp.kernel.lanczos3}).raw().toBuffer();
 if(raw.length!==640*640*3)throw Error('expected RGB');
 const data=new Float32Array(640*640*3),plane=640*640;
 for(let i=0;i<plane;i++){data[i]=raw[i*3]/255;data[i+plane]=raw[i*3+1]/255;data[i+2*plane]=raw[i*3+2]/255;}
 return {tensor:new ort.Tensor('float32',data,[1,3,640,640]),image:{origWidth,origHeight,inputWidth:640,inputHeight:640}};
}
async function main(){
 const startLoad=performance.now();
 const session=await ort.InferenceSession.create(modelPath,{executionProviders:['cpu'],intraOpNumThreads:2,interOpNumThreads:1,executionMode:'sequential',graphOptimizationLevel:'all'});
 const loadMs=performance.now()-startLoad;
 const input=getInputName(session,model);
 try{
  async function run(index:number){
   const start=performance.now();const {tensor,image}=variant==='yolo-stretch'?await legacyStretch(frames[index]):await preprocess(frames[index],model);const pre=performance.now();
   const out=await session.run({[input]:tensor});const infer=performance.now();
   let detections;
   if(model==='rfdetr'){const names=getOutputNames(session,'rfdetr');detections=postprocessRfDetr(out[names.boxes],out[names.logits],image,names.masks?out[names.masks]:undefined);}
   else {const names=getOutputNames(session,model);detections=model==='yolo26'?postprocessYolo26(out[names.output],image):postprocessYolo(out[names.output],image);}
   // Time the real API payload serialization, but exclude JPEG capture/video decode/transport/UI.
   const responseBytes=Buffer.byteLength(JSON.stringify({ok:true,detections,frame:{width:image.origWidth,height:image.origHeight}}));
   const filtered=detections.filter(d=>d.confidence>=.5).map(({mask,...d})=>({...d,label:cocoClassName(d.class,model)}));const end=performance.now();
   return {index,pts:index/sourceFps,preMs:pre-start,inferMs:infer-pre,postMs:end-infer,serviceMs:end-start,responseBytes,detections:filtered,rssBytes:process.memoryUsage().rss};
  }
  for(let i=0;i<4;i++)await run(Math.min(frames.length-1,i*5*sourceFps));
  const step=sourceFps/offeredFps;const t0=performance.now(),cpu0=process.cpuUsage();let previous=-1;
  const live: (Awaited<ReturnType<typeof run>> & {ageMs:number})[]=[];
  if(mode==='paced')while(true){
   const elapsed=performance.now()-t0;if(elapsed>=duration*1000)break;
   const eligible=Math.floor(elapsed*offeredFps/1000)*step;
   if(eligible<=previous){await wait((previous+step)*1000/sourceFps-elapsed);continue;}
   const index=Math.min(frames.length-1,eligible);if(index<=previous)break;previous=index;
   const row=await run(index);live.push({...row,ageMs:performance.now()-t0-index*1000/sourceFps});
  }
  const wallMs=performance.now()-t0,cpu=process.cpuUsage(cpu0),expected=Math.ceil(duration*offeredFps);
  const fixed:Awaited<ReturnType<typeof run>>[]=[];for(let t=0;t<Math.floor(duration)+1;t++){const index=t*sourceFps;if(index<frames.length)fixed.push(await run(index));}
  const report={variant,modelPath,sha256,modelBytes:bytes,ort:ort.env.versions,cpu:cpus()[0].model,arch:process.arch,availableParallelism:availableParallelism(),threads:2,sourceFps,duration,offeredFps,mode,loadMs,live:mode==='paced'?{expected,processed:live.length,dropped:expected-live.length,wallMs,fps:live.length/(wallMs/1000),service:summary(live.map(r=>r.serviceMs)),age:summary(live.map(r=>r.ageMs)),peakRssBytes:Math.max(...live.map(r=>r.rssBytes)),cpuSeconds:(cpu.user+cpu.system)/1e6,rows:live}:null,fixed};
  writeFileSync(outputPath,JSON.stringify(report,null,2),{flag:'wx'});
 }finally{await session.release();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
