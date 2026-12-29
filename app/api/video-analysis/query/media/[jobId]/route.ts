import { guardLocalRequest } from "@/app/lib/local-api";
import { LocalVideoAnalysisStore } from "@/lib/video-analysis/storage/local-store";
import { sourceVideoPath } from "@/lib/video-analysis/storage/paths";
import { evidenceModeEnabled } from "@/lib/video-analysis/providers/evidence-mode";
import { constants, promises as fs } from "node:fs";
import { Readable } from "node:stream";
import path from "node:path";
import { z } from "zod";
export const runtime = "nodejs";
const types: Record<string,string>={".mp4":"video/mp4",".webm":"video/webm",".ogv":"video/ogg",".mov":"video/quicktime",".m4v":"video/mp4"};
const fail=(status:number,message:string)=>Response.json({ok:false,message},{status});

export async function GET(req:Request,context:{params:Promise<{jobId:string}>}):Promise<Response>{
  const denied=guardLocalRequest(req);if(denied)return denied;
  if(!evidenceModeEnabled())return fail(403,"Local evidence mode is disabled.");
  let handle:Awaited<ReturnType<typeof fs.open>>|undefined;
  try {
    const {jobId}=await context.params;
    if(!z.uuid().safeParse(jobId).success)return fail(400,"Invalid recording ID.");
    const job=await new LocalVideoAnalysisStore().loadJobById(jobId);
    if(!job||job.provider!=="local-evidence"||!/^[a-f0-9]{64}$/.test(job.fingerprint))return fail(404,"Selected recording unavailable.");
    const mime=types[path.extname(job.sourceFileName).toLowerCase()];
    if(!mime)return fail(415,"This format cannot be previewed in the browser.");
    const expected=path.resolve(sourceVideoPath(job.fingerprint,job.sourceFileName));
    const actual=await fs.realpath(expected).catch(()=>null);
    if(!actual||(process.platform==="win32"?path.resolve(actual).toLowerCase()!==expected.toLowerCase():actual!==expected))return fail(404,"Selected source is no longer available.");
    // Reject symlink leaves; no client-supplied pathname and no arbitrary file reading.
    handle=await fs.open(expected,constants.O_RDONLY|(constants.O_NOFOLLOW||0));
    const stat=await handle.stat();
    if(!stat.isFile()||stat.size<=0||!Number.isSafeInteger(stat.size))return fail(404,"Selected source is unavailable.");
    const size=stat.size, range=req.headers.get("range");
    let start=0,end=size-1,status=200;
    const headers=new Headers({"Content-Type":mime,"Accept-Ranges":"bytes","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"});
    if(range){
      const match=/^bytes=(\d*)-(\d*)$/.exec(range);
      if(!match||(!match[1]&&!match[2])){headers.set("Content-Range",`bytes */${size}`);return new Response(null,{status:416,headers});}
      if(!match[1]){const suffix=Number(match[2]);start=Number.isSafeInteger(suffix)&&suffix>0?Math.max(0,size-suffix):size;end=size-1;}
      else{start=Number(match[1]);const requestedEnd=match[2]?Number(match[2]):size-1;end=Number.isSafeInteger(requestedEnd)?Math.min(requestedEnd,size-1):-1;}
      if(!Number.isSafeInteger(start)||!Number.isSafeInteger(end)||start<0||start>=size||end<start){
        headers.set("Content-Range",`bytes */${size}`);return new Response(null,{status:416,headers});
      }
      status=206;headers.set("Content-Range",`bytes ${start}-${end}/${size}`);
    }
    headers.set("Content-Length",String(end-start+1));
    const stream=handle.createReadStream({start,end,autoClose:true});handle=undefined;
    return new Response(Readable.toWeb(stream) as ReadableStream<Uint8Array>,{status,headers});
  } catch {
    return fail(404,"Selected local source could not be opened.");
  } finally {
    await handle?.close().catch(()=>{});
  }
}
