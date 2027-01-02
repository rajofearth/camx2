/** Actual provider + extraction + timeline comparison, fixed synthetic clip exclusively. */
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { analyzeFrames } from "../lib/video-analysis/pipeline/analyze-frames";
import { buildTimeline } from "../lib/video-analysis/pipeline/build-timeline";
import { extractVideoFrames } from "../lib/video-analysis/pipeline/extract-video";
import { LocalVideoAnalysisStore } from "../lib/video-analysis/storage/local-store";
import { LocalOpenAiVideoAnalysisProvider } from "../lib/video-analysis/providers/local-openai-provider";
async function main(){
 const key=process.env.MODEL_KEY,base=process.env.CAMX2_VLM_URL,data=process.env.CAMX2_DATA_DIR;
 if(!key||!base||!/^http:\/\/127\.0\.0\.1:[0-9]+$/.test(base)||!data||process.env.CAMX2_LOCAL_AI!=="1")throw Error("Explicit synthetic test workspace and loopback endpoint required");
 const path=resolve("public/demo/test-pattern.mp4"),bytes=await readFile(path),fingerprint=createHash("sha256").update(bytes).digest("hex");
 if(fingerprint!=="fbb462cc9b83356ea4f5f7d3921120487c36de3e59895e9128df5d5e90a188dc")throw Error("Expected fixed generated fixture");
 const provider=new LocalOpenAiVideoAnalysisProvider({provider:"local-openai",baseUrl:base,apiToken:"",frameModelKey:key,summaryModelKey:key,embeddingModelKey:"nomic-embed-text-v1.5-q4"});
 const store=new LocalVideoAnalysisStore(),manifest=await extractVideoFrames({fingerprint,sourceFileName:"test-pattern.mp4",sourcePath:path,sourceByteLength:bytes.length,store});
 if(manifest.frameCount!==4)throw Error("Expected 4 synthetic frames");
 const started=performance.now();const {frames,failedFrameIndices}=await analyzeFrames({fingerprint,manifest,provider,store,concurrency:1});
 const frameTotalMs=performance.now()-started;if (!frames.length) throw Error('No valid frame observations');const timeline=buildTimeline(frames),summaryStart=performance.now();const summary=await provider.summarizeTimeline(timeline);
 const summaryMs=performance.now()-summaryStart;const result={model:key,fixture:fingerprint,timestamps:frames.map(f=>f.timestampMs),frameTotalMs,summaryMs,failedFrameIndices,
  frames:frames.map(({frameIndex,timestampMs,timestampLabel,sceneSummary,visibleObjects,events,continuityNotes,latencyMs})=>({frameIndex,timestampMs,timestampLabel,sceneSummary,visibleObjects,events,continuityNotes,latencyMs})),timeline:timeline.map(({startTimestampMs,endTimestampMs,summary})=>({startTimestampMs,endTimestampMs,summary})),summary:summary.summaryText};
 console.log(JSON.stringify(result,null,2));
}
main().catch(e=>{console.error(e);process.exitCode=1;});
