import { guardLocalRequest } from "@/app/lib/local-api";
import { LocalVideoAnalysisStore } from "@/lib/video-analysis/storage/local-store";
import { VIDEO_ANALYSIS_ROOT } from "@/lib/video-analysis/storage/paths";
import { evidenceModeEnabled } from "@/lib/video-analysis/providers/evidence-mode";
import { promises as fs } from "node:fs";
import path from "node:path";
import { z } from "zod";
export const runtime = "nodejs";
const MAX_JOBS = 200;
export async function GET(req: Request): Promise<Response> {
  const rejected = guardLocalRequest(req);
  if (rejected) return rejected;
  if (!evidenceModeEnabled()) return Response.json({ ok: false, message: "Enable local evidence mode to browse recordings." }, { status: 403 });
  try {
    const entries = await fs.readdir(VIDEO_ANALYSIS_ROOT, { withFileTypes: true }).catch((error: NodeJS.ErrnoException) => {
      if (error.code === "ENOENT") return [];
      throw error;
    });
    const candidates = entries.filter(e => e.isDirectory() && /^[a-f0-9]{64}$/.test(e.name));
    // Bound metadata collection; never read frame artifacts or source bytes for listing.
    const sorted: { id: string; modified: number }[] = [];
    for (let i=0;i<candidates.length;i+=16) {
      const group = await Promise.all(candidates.slice(i,i+16).map(async e => {
        const info = await fs.lstat(path.join(VIDEO_ANALYSIS_ROOT,e.name,"job.json")).catch(() => null);
        return info?.isFile() ? {id:e.name, modified:info.mtimeMs} : null;
      }));
      sorted.push(...group.flatMap(x=>x?[x]:[]));
    }
    sorted.sort((a,b)=>b.modified-a.modified||a.id.localeCompare(b.id));
    const store = new LocalVideoAnalysisStore();
    const jobs = [];
    let unreadable = 0;
    for (const item of sorted.slice(0,MAX_JOBS)) {
      try {
        const job = await store.loadJobByFingerprint(item.id);
        if (job?.provider !== "local-evidence" || job.fingerprint !== item.id || !z.uuid().safeParse(job.jobId).success) continue;
        jobs.push({ recordingId: job.jobId, sourceName: job.sourceFileName.split(/[\\/]/).pop()?.replace(/[\x00-\x1f\x7f]/g,"").slice(0,180) || "Recording",
          status:job.status, sampleCount:job.progress.completedFrames, updatedAt:job.updatedAt });
      } catch { unreadable++; }
    }
    return Response.json({ ok:true, jobs, truncated:sorted.length>MAX_JOBS, unreadable },{headers:{"Cache-Control":"no-store"}});
  } catch {
    return Response.json({ok:false,message:"Unable to read local recording catalog."},{status:500});
  }
}
