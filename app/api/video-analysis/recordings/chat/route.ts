import { guardLocalRequest } from "@/app/lib/local-api";
import { videoAnalysisService } from "@/lib/video-analysis/application";
import { toErrorResponse } from "@/lib/video-analysis/contracts/error-codes";
import { z } from "zod";
export const runtime = "nodejs";
const schema=z.object({
  jobIds:z.array(z.string().uuid()).min(1).max(8),
  question:z.string().trim().min(1).max(4000),
  timeRange:z.object({start:z.string().max(20),end:z.string().max(20)}).optional(),
});
export async function POST(req: Request): Promise<Response> {
  const rejected = guardLocalRequest(req);
  if (rejected) return rejected;
  let body;
  try {body=schema.safeParse(await req.json());}catch {return Response.json({ok:false,errorCode:"BAD_REQUEST",message:"Invalid JSON"},{status:400});}
  if (!body.success) return Response.json({ok:false,errorCode:"BAD_REQUEST",message:"Select 1–8 recordings and enter a valid question."},{status:400});
  try {return Response.json({ok:true,...await videoAnalysisService.answerSelectedRecordings(body.data)});}
  catch(e) {const result=toErrorResponse(e);return Response.json(result.body,{status:result.status});}
}
