import { createHash } from "node:crypto";
import { readFile, stat } from "node:fs/promises";
import { resolve } from "node:path";
import { LocalVideoAnalysisStore } from "../lib/video-analysis/storage/local-store";
import { extractVideoFrames } from "../lib/video-analysis/pipeline/extract-video";

async function main() {
  const sourcePath=resolve("public/demo/test-pattern.mp4");
  const bytes=await readFile(sourcePath);
  const fingerprint=createHash("sha256").update(bytes).digest("hex");
  const store=new LocalVideoAnalysisStore();
  const manifest=await extractVideoFrames({fingerprint,sourceFileName:"test-pattern.mp4",sourceByteLength:bytes.length,sourcePath,store});
  if (manifest.frameCount!==4) throw Error("Expected four real extracted frames");
  for (const frame of manifest.frames) if (!(await stat(frame.imagePath)).isFile()) throw Error("Missing frame");
  console.log(JSON.stringify({source:"generated FFmpeg test pattern; no person/camera",frames:manifest.frameCount,timestamps:manifest.frames.map(f=>f.timestampMs),width:manifest.frames[0].width,height:manifest.frames[0].height}));
}
main().catch(e=>{console.error(e);process.exitCode=1;});
