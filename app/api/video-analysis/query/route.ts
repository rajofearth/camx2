import { guardLocalRequest } from "@/app/lib/local-api";
import { videoAnalysisService } from "@/lib/video-analysis/application";
import { VideoAnalysisError, toErrorResponse } from "@/lib/video-analysis/contracts/error-codes";
import { evidenceModeEnabled } from "@/lib/video-analysis/providers/evidence-mode";
import { queryRecordedEvidence, type RecordedEvidenceSource } from "@/lib/video-analysis/retrieval/multi-recording.mjs";
import { z } from "zod";

export const runtime = "nodejs";
const MAX_BODY_BYTES = 16 * 1024;
const requestSchema = z.strictObject({
  recordingIds: z.array(z.uuid()).min(1).max(8),
  intent: z.enum(["colors", "brightness", "pixel-change", "candidates", "overview"]),
  ranges: z.array(z.strictObject({
    recordingId: z.uuid(),
    startMs: z.number().int().nonnegative().max(Number.MAX_SAFE_INTEGER),
    endMs: z.number().int().nonnegative().max(Number.MAX_SAFE_INTEGER),
  })).max(8).optional(),
  candidateLabel: z.string().trim().min(1).max(64).optional(),
  maxSamplesPerRecording: z.number().int().min(1).max(6).optional(),
}).superRefine((input, ctx) => {
  const selected = new Set(input.recordingIds);
  if (selected.size !== input.recordingIds.length) ctx.addIssue({ code: "custom", message: "Duplicate recording IDs" });
  if (input.candidateLabel && input.intent !== "candidates") ctx.addIssue({ code: "custom", message: "Candidate labels require candidates intent" });
  const seen = new Set<string>();
  for (const range of input.ranges ?? []) {
    if (!selected.has(range.recordingId) || seen.has(range.recordingId) || range.endMs < range.startMs)
      ctx.addIssue({ code: "custom", message: "Invalid or duplicate range" });
    seen.add(range.recordingId);
  }
});
const fault = (status: number, message: string) =>
  Response.json({ ok: false, message }, { status });

async function boundedJson(req: Request): Promise<unknown> {
  if (!/^application\/json(?:\s*;|$)/i.test(req.headers.get("content-type") ?? ""))
    throw new VideoAnalysisError("BAD_REQUEST", 415, "Expected an application/json request.");
  const declaredBytes = Number(req.headers.get("content-length"));
  if (declaredBytes > MAX_BODY_BYTES)
    throw new VideoAnalysisError("BAD_REQUEST", 413, "Query body exceeds 16 KiB.");
  const reader = req.body?.getReader();
  if (!reader) throw new VideoAnalysisError("BAD_REQUEST", 400, "Missing query body.");
  const bytes: Uint8Array[] = [];
  let size = 0;
  try {
    for (;;) {
      const chunk = await reader.read();
      if (chunk.done) break;
      size += chunk.value.byteLength;
      if (size > MAX_BODY_BYTES) {
        await reader.cancel();
        throw new VideoAnalysisError("BAD_REQUEST", 413, "Query body exceeds 16 KiB.");
      }
      bytes.push(chunk.value);
    }
    const all = new Uint8Array(size);
    let offset = 0;
    for (const chunk of bytes) { all.set(chunk, offset); offset += chunk.byteLength; }
    return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(all)) as unknown;
  } catch (error) {
    if (error instanceof VideoAnalysisError) throw error;
    throw new VideoAnalysisError("BAD_REQUEST", 400, "Invalid query JSON.");
  } finally {
    reader.releaseLock();
  }
}

export async function POST(req: Request): Promise<Response> {
  const rejected = guardLocalRequest(req);
  if (rejected) return rejected;
  if (!evidenceModeEnabled()) return fault(403, "Multi-recording evidence queries require opt-in local evidence mode.");
  try {
    const parsed = requestSchema.safeParse(await boundedJson(req));
    if (!parsed.success) return fault(400, "Invalid recording selection, range, or evidence intent.");
    const input = parsed.data;
    const recordings: RecordedEvidenceSource[] = [];
    // Validate all selected jobs before reading any frame artifacts.
    for (const jobId of input.recordingIds) {
      const job = await videoAnalysisService.getJobStatus({ jobId });
      if (!job) return fault(404, "A selected recording does not exist.");
      if (job.provider !== "local-evidence") return fault(409, "A selected recording is not a local evidence recording.");
    }
    for (const jobId of input.recordingIds) {
      const { job, frames } = await videoAnalysisService.getArtifacts(jobId);
      if (job.provider !== "local-evidence") return fault(409, "A selected recording is not a local evidence recording.");
      recordings.push({ recordingId: job.jobId, sourceName: job.sourceFileName, status: job.status, frames });
    }
    const result = queryRecordedEvidence(input, recordings);
    return Response.json(result, { status: result.ok ? 200 : result.status });
  } catch (error) {
    const handled = toErrorResponse(error);
    // Artifact errors can contain absolute filenames. Never return a stack or private path.
    if (handled.status >= 500) return fault(500, "Unable to read validated local recording evidence.");
    if (handled.status === 404) return fault(404, "A selected recording does not exist.");
    if (error instanceof VideoAnalysisError) return fault(handled.status, handled.body.message);
    return fault(400, "Invalid recording query.");
  }
}
