import { access, mkdir, stat } from "node:fs/promises";
import { constants, createReadStream } from "node:fs";
import { createHash } from "node:crypto";
import path from "node:path";
import { execFile } from "node:child_process";

export const modelDirectory = () => process.env.CAMX2_MODEL_DIR || path.join(process.cwd(), "public", "models");
export const dataDirectory = () => process.env.CAMX2_DATA_DIR || path.join(process.cwd(), "tmp");
export const detectorFiles = {
  rfdetr: "rf-detr-seg-nano.onnx",
  yolo: "yolo11n.onnx",
  yolo26: "yolo26n.onnx",
} as const;

const YOLO26_BYTES = 9941957;
const YOLO26_SHA = "2e947b787d9e787b93a16772a5f55b1d4d8c4d86f53146149c5d6a642442d6f7";
let yolo26Validation: { key: string; ok: boolean } | undefined;
export async function modelAvailable(file: string): Promise<boolean> {
  try {
    const modelPath = path.join(modelDirectory(), file);
    const info = await stat(modelPath);
    if (file === detectorFiles.yolo26) {
      if (!info.isFile() || info.size !== YOLO26_BYTES) return false;
      const key = [modelPath, info.dev, info.ino, info.size, info.mtimeMs, info.ctimeMs].join("|");
      if (yolo26Validation?.key === key) return yolo26Validation.ok;
      const hash = createHash("sha256");
      for await (const chunk of createReadStream(modelPath)) hash.update(chunk);
      const ok = hash.digest("hex") === YOLO26_SHA;
      yolo26Validation = { key, ok };
      return ok;
    }
    // Git LFS pointers are small text files, not runnable models.
    return info.isFile() && info.size > 1024;
  } catch { return false; }
}

const commandAvailable = (file: string) => new Promise<boolean>(resolve => {
  execFile(file, ["-version"], { timeout: 3000, maxBuffer: 64 * 1024 }, error => resolve(!error));
});

export async function runtimeHealth() {
  let writable = true;
  try { await mkdir(dataDirectory(), { recursive: true }); await access(dataDirectory(), constants.W_OK); }
  catch { writable = false; }
  const [ffmpeg, ffprobe, rfdetr, yolo, yolo26] = await Promise.all([
    commandAvailable(process.env.FFMPEG_PATH || "ffmpeg"),
    commandAvailable(process.env.FFPROBE_PATH || "ffprobe"),
    modelAvailable(detectorFiles.rfdetr),
    modelAvailable(detectorFiles.yolo),
    modelAvailable(detectorFiles.yolo26),
  ]);
  return {
    ready: writable && ffmpeg && ffprobe,
    storageWritable: writable,
    ffmpeg, ffprobe,
    models: { rfdetr, yolo, yolo26 },
    executionProvider: process.env.CAMX2_EXECUTION_PROVIDER === "webgpu" ? "webgpu-with-cpu-fallback" : "cpu",
    lmStudio: "not-checked",
  };
}
