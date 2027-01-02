import assert from "node:assert/strict";
import test from "node:test";
import { analyzeFrames } from "../lib/video-analysis/pipeline/analyze-frames";
import { buildTimeline } from "../lib/video-analysis/pipeline/build-timeline";
import { InvalidFrameOutput, parseFrameOutput } from "../lib/video-analysis/providers/frame-output";
import { progressSchema } from "../lib/video-analysis/contracts/schemas";
import type { VideoAnalysisProvider, ProviderFrameInput } from "../lib/video-analysis/providers/types";
import type { VideoAnalysisStore, VideoFrameManifest } from "../lib/video-analysis/storage/types";
import type { VideoAnalysisFrameArtifact } from "../types/video-analysis";

const good = {sceneSummary: "Tray of candy", visibleObjects: ["tray"], events: [], continuityNotes: []};
const rawText = JSON.stringify(good);
const manifest = {frameCount: 4, frames: Array.from({length: 4}, (_,frameIndex)=>({frameIndex,timestampMs:frameIndex*1000,timestampLabel:String(frameIndex),imagePath:String(frameIndex),width:160,height:160}))} as unknown as VideoFrameManifest;
test("strict parsing rejects truncated/extra/wrong schema output", () => {
  assert.deepEqual(parseFrameOutput(rawText), good);
  for (const raw of ['{"sceneSummary":"abc', JSON.stringify({...good,extra:"unsupported"}), JSON.stringify({...good,events:"not array"}), "", undefined]) {
    assert.throws(()=>parseFrameOutput(raw), InvalidFrameOutput);
  }
});
test("one retry, explicit gap, no caption history, no false timeline span", async () => {
  const saved: VideoAnalysisFrameArtifact[] = [];
  const calls: ProviderFrameInput[] = [];
  const progress: unknown[] = [];
  const store = {readFrameArtifacts: async()=>[],saveFrameArtifact: async(_key:string,a:VideoAnalysisFrameArtifact)=>{saved.push(a)}} as unknown as VideoAnalysisStore;
  const provider = {analyzeFrame: async(i:ProviderFrameInput)=>{
    calls.push(i);
    if(i.imagePath==="1" || (i.imagePath==="2" && !i.retry)) throw new InvalidFrameOutput();
    return {...good,rawText,modelKey:"synthetic-unit-only"};
  }} as unknown as VideoAnalysisProvider;
  const result=await analyzeFrames({fingerprint:"synthetic",manifest,provider,store,concurrency:1,onFrameComplete:(completed,total,failed)=>{progress.push({completed,total,failed})}});
  assert.deepEqual(result.failedFrameIndices,[1]);
  assert.deepEqual(result.frames.map(f=>f.frameIndex),[0,2,3]);
  assert.equal(saved.length,3);
  assert.equal(calls.length,6);
  assert.ok(calls.every(c=>!('previousSummary' in c)&&!('recentTimeline' in c)));
  assert.deepEqual(calls.filter(c=>c.retry).map(c=>c.imagePath),["1","2"]);
  assert.deepEqual(progress.at(-1),{completed:3,total:4,failed:[1]});
  assert.deepEqual(buildTimeline(result.frames).map(e=>[e.startFrameIndex,e.endFrameIndex]),[[0,0],[2,3]]);
  assert.deepEqual(progressSchema.parse({stage:"completed",totalFrames:4,completedFrames:3,completionRatio:.75,failedFrameIndices:[1]}).failedFrameIndices,[1]);
});
test("transport failures are not disguised as missing observations", async()=>{
  const store={readFrameArtifacts:async()=>[],saveFrameArtifact:async()=>{throw new Error("should not save")}} as unknown as VideoAnalysisStore;
  const provider={analyzeFrame:async()=>{throw new Error("transport failed")}} as unknown as VideoAnalysisProvider;
  await assert.rejects(analyzeFrames({fingerprint:"synthetic",manifest,provider,store,concurrency:1}),/transport failed/);
});
