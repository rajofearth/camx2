import type { VideoAnalysisFrameArtifact, VideoAnalysisJob, VideoAnalysisResolvedTimeRange } from "../../../types/video-analysis";
import type { VideoFrameManifest } from "../storage/types";

export interface RecordingEvidence {
  job: Pick<VideoAnalysisJob, "jobId" | "fingerprint" | "sourceFileName" | "progress">;
  frames: readonly VideoAnalysisFrameArtifact[];
  manifest: VideoFrameManifest | null;
}
export interface EvidenceCitation {
  id: string;
  jobId: string;
  recordingName: string;
  frameIndex: number;
  timestampMs: number;
  timestampLabel: string;
  observation: string;
  modelKey: string;
  score: number;
  status: "candidate_unverified";
}
export interface RecordingCoverage {
  jobId: string;
  recordingName: string;
  expected: number | null;
  available: number;
  returned: number;
  status: "samples_matched" | "no_matching_samples" | "no_samples_in_range";
  partial: boolean;
}
export interface MultiEvidenceResult {
  answer: string;
  modelKey: "sample-evidence-v1";
  citations: EvidenceCitation[];
  coverage: RecordingCoverage[];
  evidenceStatus: "candidate_unverified" | "insufficient_evidence";
}
const STOP = new Set("a an the this that these those in at on of to with is are was were be been being do does did can could would should has have had has what which who when where why how any all about across both compare versus vs recorded recording recordings video videos footage clip clips see seen show shows shown appears appear find tell me if there it they them and or not no without between from during after before happens happening happen describe summarize summary give list".split(" "));
function tokens(text: string): string[] {
  return [...new Set((text.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []).filter(t => t.length > 1 && !STOP.has(t) && !/^\d+$/.test(t)).map(t => t.endsWith("ies") && t.length > 4 ? t.slice(0,-3)+"y" : t.endsWith("s") && t.length > 3 && !t.endsWith("ss") ? t.slice(0,-1) : t))];
}
const matches = (ts: number, range: VideoAnalysisResolvedTimeRange | null) =>
  !range || (ts >= range.startMs && ts <= range.endMs);

/** Retrieval from persisted model observations, never a verification of the actual event.
 * One citation = one sample. No made-up intervals, no unselected recordings.
 */
export function retrieveMultiEvidence(input: {
  recordings: readonly RecordingEvidence[];
  question: string;
  range: VideoAnalysisResolvedTimeRange | null;
}): MultiEvidenceResult {
  const terms = tokens(input.question);
  const citations: EvidenceCitation[] = [];
  const coverage: RecordingCoverage[] = [];
  for (const {job,frames,manifest} of input.recordings) {
    const expected = manifest ? manifest.frames.filter(f => matches(f.timestampMs, input.range)).length : null;
    const allowed = manifest ? new Map(manifest.frames.map(f=>[f.frameIndex,f])) : null;
    const unique = new Map<number, VideoAnalysisFrameArtifact>();
    for (const frame of frames) {
      const entry = allowed?.get(frame.frameIndex);
      if (entry && entry.timestampMs !== frame.timestampMs) continue;
      if (allowed && !entry) continue;
      if (!Number.isFinite(frame.timestampMs) || !matches(frame.timestampMs,input.range)) continue;
      if (!unique.has(frame.frameIndex)) unique.set(frame.frameIndex, frame);
    }
    const rows = [...unique.values()].sort((a,b)=>a.timestampMs-b.timestampMs);
    const docs = rows.map(frame => ({
      frame,
      words: new Set(tokens([frame.sceneSummary,...frame.visibleObjects,...frame.events].join(" "))),
    }));
    // IDF-weighted token coverage; no forced top result. Broad queries have
    // explicitly labeled representative samples, never an inference of absence.
    const weights = new Map(terms.map(term=>[term,Math.log(1+(docs.length+.5)/(docs.filter(d=>d.words.has(term)).length+.5))]));
    const totalWeight = [...weights.values()].reduce((a,b)=>a+b,0);
    const represent = terms.length === 0 && (/\b(summary|summari[sz]e|overview|describe|happen(s|ed|ing)?)\b/i.test(input.question) || input.range !== null);
    const scored = docs.map(d=>{
      const overlap = terms.filter(t=>d.words.has(t));
      return {frame:d.frame, overlap:overlap.length, score:totalWeight ? overlap.reduce((s,t)=>s+(weights.get(t)??0),0)/totalWeight : 0};
    });
    const minHits = terms.length <= 2 ? terms.length : Math.ceil(terms.length/2);
    const ranked = represent
      ? [...new Set([0,Math.floor((rows.length-1)/2),rows.length-1])].filter(i=>i>=0 && i<scored.length).map(i=>scored[i])
      : scored.filter(x=>terms.length>0 && x.overlap>=minHits && x.score>=0.4).sort((a,b)=>b.score-a.score || a.frame.timestampMs-b.frame.timestampMs);
    const selected: typeof ranked = [];
    for (const item of ranked) {
      if (selected.some(x => Math.abs(x.frame.timestampMs-item.frame.timestampMs)<1000)) continue;
      selected.push(item);
      if (selected.length>=3) break;
    }
    for (const {frame,score} of selected) citations.push({
      id:`${job.fingerprint}:${frame.frameIndex}:${frame.timestampMs}`,
      jobId:job.jobId,recordingName:job.sourceFileName,frameIndex:frame.frameIndex,
      timestampMs:frame.timestampMs,timestampLabel:frame.timestampLabel,
      observation:frame.sceneSummary.slice(0,1200),
      modelKey:frame.modelKey, score,
      status:"candidate_unverified",
    });
    coverage.push({
      jobId:job.jobId, recordingName:job.sourceFileName,expected,
      available:rows.length, returned:selected.length,
      status:rows.length ? selected.length ? "samples_matched" : "no_matching_samples" : "no_samples_in_range",
      partial:expected === null || rows.length !== expected || !!job.progress.failedFrameIndices?.length,
    });
  }
  const heading = citations.length
    ? "Candidate observations from the selected recordings. These are cached model descriptions of sampled frames, not verified events. No exact event starts, durations, counts or absence can be inferred."
    : "Insufficient matching evidence in the selected recordings. This does not prove the event did not occur.";
  const detail = coverage.map(c => {
    const own = citations.filter(x=>x.jobId===c.jobId);
    const rows = own.map(e=>`[${e.timestampLabel}] ${e.observation}`);
    return [`${c.recordingName} — ${c.available}/${c.expected ?? "?"} sampled observations available in scope${c.partial?" (partial or unknown coverage)":""}.`,
      ...rows.length ? rows : ["No matching sampled observation."],
    ].join("\n");
  });
  return {answer:[heading,...detail].join("\n\n"),modelKey:"sample-evidence-v1",citations,coverage,evidenceStatus:citations.length?"candidate_unverified":"insufficient_evidence"};
}
