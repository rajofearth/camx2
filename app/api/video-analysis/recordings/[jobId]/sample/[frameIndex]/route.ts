import { guardLocalRequest } from "@/app/lib/local-api";
import { videoAnalysisService } from "@/lib/video-analysis/application";
import { toErrorResponse } from "@/lib/video-analysis/contracts/error-codes";
import { z } from "zod";
export const runtime="nodejs";
export async function GET(req:Request,ctx:{params:Promise<{jobId:string;frameIndex:string}>}){
 const rejected=guardLocalRequest(req);if(rejected)return rejected;
 const {jobId,frameIndex}=await ctx.params;
 if (!z.string().uuid().safeParse(jobId).success || !/^\d{1,7}$/.test(frameIndex)) return Response.json({ok:false,errorCode:"BAD_REQUEST",message:"Invalid sample ID"},{status:400});
 try {
   const bytes=await videoAnalysisService.getRecordingSampleImage(jobId,Number(frameIndex));
   return new Response(bytes,{headers:{"content-type":"image/png","cache-control":"private, no-store","x-content-type-options":"nosniff"}});
 }catch(e){const result=toErrorResponse(e);return Response.json(result.body,{status:result.status});}
}
