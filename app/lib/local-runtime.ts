import { access, mkdir, stat } from "node:fs/promises";
import { constants } from "node:fs";
import path from "node:path";
import { execFile } from "node:child_process";

export const modelDirectory = () => process.env.CAMX2_MODEL_DIR || path.join(process.cwd(), "public", "models");
export const dataDirectory = () => process.env.CAMX2_DATA_DIR || path.join(process.cwd(), "tmp");
export const detectorFiles = {
  rfdetr: "rf-detr-seg-nano.onnx",
  yolo: "yolo11n.onnx",
} as const;

export async function modelAvailable(file: string): Promise<boolean> {
  try {
    const info = await stat(path.join(modelDirectory(), file));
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
  const [ffmpeg, ffprobe, rfdetr, yolo] = await Promise.all([
    commandAvailable(process.env.FFMPEG_PATH || "ffmpeg"),
    commandAvailable(process.env.FFPROBE_PATH || "ffprobe"),
    modelAvailable(detectorFiles.rfdetr),
    modelAvailable(detectorFiles.yolo),
  ]);
  return {
    ready: writable && ffmpeg && ffprobe,
    storageWritable: writable,
    ffmpeg, ffprobe,
    models: { rfdetr, yolo },
    executionProvider: process.env.CAMX2_EXECUTION_PROVIDER === "webgpu" ? "webgpu-with-cpu-fallback" : "cpu",
    lmStudio: "not-checked",
  };
}
