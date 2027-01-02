// Only the exact original repository artifacts used by v2. No credentials or
// model providers are added. Missing downloads leave the app in honest degraded mode.
import { createHash } from "node:crypto";
import { createReadStream } from "node:fs";
import { stat, rename, rm, mkdir } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import path from "node:path";
const revision = "c7bfd9f78b0aeec3ff094596fe579496342237f1";
const files = {
  "rf-detr-seg-nano.onnx": [122610239, "8d4ee9744d56cbdfe0de410bd248bbc95362c8709926c079e4ff44645f78df6e"],
  "yolo11n.onnx": [10635437, "f7851911471815d0d9a90a2f5fa8867cf655d5680b3e79ff47a6f16df821c1be"],
};
const modern = ["yolo26n.onnx", [9941957, "2e947b787d9e787b93a16772a5f55b1d4d8c4d86f53146149c5d6a642442d6f7"]];
if (process.env.CAMX2_FETCH_YOLO26 === "1") files[modern[0]] = modern[1];
const directory = path.resolve("public/models");
await mkdir(directory,{recursive:true});
async function verified(file, size, expected) {
  try {
    if ((await stat(file)).size !== size) return false;
    const hash = createHash("sha256");
    for await (const chunk of createReadStream(file)) hash.update(chunk);
    return hash.digest("hex") === expected;
  } catch { return false; }
}
for (const [name,[size,sha]] of Object.entries(files)) {
  const destination = path.join(directory,name);
  if (await verified(destination,size,sha)) { console.log(name + ": verified"); continue; }
  if (name !== modern[0] && process.env.CAMX2_FETCH_MODELS !== "1") { console.log(name + ": not hydrated"); continue; }
  const temp = destination + ".download";
  const url = name === modern[0] ? "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n.onnx" : "https://media.githubusercontent.com/media/rajofearth/camx2/" + revision + "/public/models/" + name;
  const result = spawnSync("curl",["--fail","--location","--retry","2","--max-time","180","--silent","--show-error","--output",temp,url],{stdio:"inherit"});
  if (result.status === 0 && await verified(temp,size,sha)) {
    await rename(temp,destination); console.log(name + ": downloaded and verified");
  } else {
    await rm(temp,{force:true}); console.warn(name + ": unavailable (app can start without this detector)");
  }
}
