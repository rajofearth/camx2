const fs = require('node:fs/promises');
const ort=require('onnxruntime-node');
const sharp=require('sharp');
const {performance}=require('node:perf_hooks');
const os=require('node:os');
const path=require('node:path');
const crypto=require('node:crypto');
const svg=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="640" height="640"><rect width="640" height="640" fill="#d8d3c8"/><rect y="440" width="640" height="200" fill="#977c5a"/><g stroke="#343434" stroke-width="4"><ellipse cx="185" cy="447" rx="105" ry="16" fill="#6e5542"/><rect x="95" y="270" width="170" height="175" rx="18" fill="#fdfbfa"/><circle cx="272" cy="350" r="44" fill="none" stroke="#fafafa" stroke-width="15"/><ellipse cx="180" cy="273" rx="84" ry="19" fill="#562819"/><rect x="340" y="360" width="210" height="88" rx="5" fill="#2a4980"/><rect x="340" y="374" width="210" height="65" fill="#e4d9bb"/><ellipse cx="455" cy="309" rx="43" ry="43" fill="#ba3027"/><path d="M455 270 L466 252" stroke="#69502c" stroke-width="7"/></g></svg>');
(async()=>{
 const images=[await sharp(svg).removeAlpha().raw().toBuffer(),await sharp({create:{width:640,height:640,channels:3,background:'#b0b0b0'}}).raw().toBuffer()];
 // Synthetic input remains in memory; no persistent personal media.
 const tensors=images.map(raw=>{const t=new Float32Array(3*640*640); for(let i=0;i<640*640;i++){for(let c=0;c<3;c++)t[c*640*640+i]=raw[i*3+c]/255;}return new ort.Tensor('float32',t,[1,3,640,640]);});
 const dir=process.env.CAMX2_MODEL_DIR||path.resolve('public/models'); const files=['yolo11n.onnx','yolo26n.onnx'].map(f=>path.join(dir,f));
 const expected=['f7851911471815d0d9a90a2f5fa8867cf655d5680b3e79ff47a6f16df821c1be','2e947b787d9e787b93a16772a5f55b1d4d8c4d86f53146149c5d6a642442d6f7'];
 for(let i=0;i<files.length;i++){const sha=crypto.createHash('sha256').update(await fs.readFile(files[i])).digest('hex');if(sha!==expected[i])throw Error('Pinned baseline/candidate SHA mismatch: '+files[i]);}
 const sessions=[];const meta=[];
 for(const file of files){let t=performance.now();const s=await ort.InferenceSession.create(file,{executionProviders:['cpu'],intraOpNumThreads:2,interOpNumThreads:1,executionMode:'sequential',graphOptimizationLevel:'all'});const loaded=performance.now()-t;sessions.push(s);meta.push({file,load_ms:loaded,input:s.inputMetadata,output:s.outputMetadata,size:(await fs.stat(file)).size});}
 const timing=[[],[]];const shapes=[[],[]];
 for(let run=-4;run<20;run++){
   for(const i of run%2===0?[0,1]:[1,0]){
     const s=sessions[i],t=performance.now(),out=await s.run({[s.inputNames[0]]:tensors[Math.max(0,run)%2]});const ms=performance.now()-t;
     for(const name of Object.keys(out)){const data=out[name].data;if(![...data].every(Number.isFinite))throw Error('non-finite output');if(run===0)shapes[i].push({name,dims:out[name].dims,range:[Math.min(...data.slice(0,1000)),Math.max(...data.slice(0,1000))]});}
     if(run>=0)timing[i].push(ms);
   }
 }
 function summarize(a){a.sort((a,b)=>a-b);return {median_ms:(a[9]+a[10])/2,p95_ms:a[18],min_ms:a[0],max_ms:a[19],runs:a.length}}
 const report={warning:'Cloud x64 CPU only; synthetic still life and blank. Not accuracy, not Snapdragon benchmark. 2 intra-op threads, inter-op 1, 4 warmups, alternating order, 20 each. Raw inference only.',ort:ort.env.versions,cpu:os.cpus()[0].model,arch:process.arch,available_parallelism:os.availableParallelism(),models:meta.map((m,i)=>({...m,outputs:shapes[i],timing:summarize(timing[i])}))}; console.log(JSON.stringify(report,null,2));
 for(const s of sessions)await s.release();
})().catch(e=>{console.error(e);process.exitCode=1});
