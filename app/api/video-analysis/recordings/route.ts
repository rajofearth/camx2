import { guardLocalRequest } from "@/app/lib/local-api";
import { videoAnalysisService } from "@/lib/video-analysis/application";
import { toErrorResponse } from "@/lib/video-analysis/contracts/error-codes";
export const runtime = "nodejs";
export async function GET(req: Request): Promise<Response> {
  const rejected = guardLocalRequest(req);
  if (rejected) return rejected;
  try { return Response.json({ok:true,recordings:await videoAnalysisService.listCompletedRecordings()}); }
  catch (e) {const result=toErrorResponse(e);return Response.json(result.body,{status:result.status});}
}
