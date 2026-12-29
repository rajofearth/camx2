import {readFile} from "node:fs/promises";
import {videoAnalysisService} from "../lib/video-analysis/application";
import {defaultProviderConfig} from "../lib/video-analysis/providers/runtime";
import {LocalOpenAiVideoAnalysisProvider} from "../lib/video-analysis/providers/local-openai-provider";
async function main() {
  if (process.env.CAMX2_LOCAL_AI !== "1" || !process.env.CAMX2_DATA_DIR) throw Error("Specify local AI and an isolated test data directory.");
  const provider = new LocalOpenAiVideoAnalysisProvider(defaultProviderConfig());
  const vectors = await provider.embedTexts(["colored bars", "striped pattern"]);
  console.log(JSON.stringify({embeddingCount:vectors.length, dimension:vectors[0].length, finite:vectors.every(v=>v.every(Number.isFinite))}));
  const initial = await videoAnalysisService.createJob({
    sourceFileName:"test-pattern.mp4", videoBuffer:await readFile("public/demo/test-pattern.mp4"),
    forceRefresh:true,providerConfig:defaultProviderConfig()
  });
  const start=Date.now();
  let current = initial;
  while (current.status !== "completed" && current.status !== "error") {
    if (Date.now()-start > 240000) throw Error("Timed out awaiting local analysis");
    await new Promise(r=>setTimeout(r,1500));
    current = (await videoAnalysisService.getJobStatus({jobId:initial.jobId}))!;
  }
  console.log(JSON.stringify({status:current.status,progress:current.progress,seconds:(Date.now()-start)/1000,error:current.error,summary:current.summary?.summaryText}));
  if (current.status !== "completed" || current.progress.completedFrames !== 4) throw Error("Expected four completed source-generated frames");
  const answer=await videoAnalysisService.answerQuestion({jobId:current.jobId,question:"Describe the colored pattern in the video using only the available evidence.",messages:[]});
  console.log(JSON.stringify({answer:answer.answer,modelKey:answer.modelKey}));
  if (!answer.answer.trim()) throw Error("Empty answer");
}
main().catch(e=>{console.error(e);process.exitCode=1;});
