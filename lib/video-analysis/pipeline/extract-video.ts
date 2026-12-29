import { spawn } from "node:child_process";
import { promises as fs } from "node:fs";
import path from "node:path";
import { EVIDENCE_MAX_SAMPLES } from "../providers/evidence-mode";
import ffmpegStatic from "ffmpeg-static";
import ffprobeStatic from "ffprobe-static";
import { makeSquareAndCompressServer } from "@/app/lib/image-utils-server";
import { framesDirPath } from "../storage/paths";
import type { VideoAnalysisStore, VideoFrameManifest } from "../storage/types";
import { mapWithConcurrency } from "../utils/concurrency";
import { toTimestampLabel } from "../utils/time";

const SAMPLE_FPS = 1;
const FRAME_TARGET_SIZE = 160;
const FRAME_COMPRESSION_QUALITY = 0.45;

function packagedPath(value: unknown): string | undefined {
  if (typeof value === "string") return value;
  if (
    typeof value === "object" &&
    value !== null &&
    "path" in value &&
    typeof (value as { path?: unknown }).path === "string"
  ) {
    return (value as { path: string }).path;
  }
  return undefined;
}

async function runCommand(
  command: string,
  args: string[],
  timeoutMs?: number,
): Promise<{ stdout: string; stderr: string }> {
  return await new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    });
    let stdout = "";
    let stderr = "";
    let timedOut = false;
    const timer = timeoutMs
      ? setTimeout(() => {
          timedOut = true;
          child.kill("SIGKILL");
        }, timeoutMs)
      : null;
    child.stdout.on("data", (chunk) => {
      if (!timeoutMs || stdout.length < 1_000_000) stdout += chunk;
    });
    child.stderr.on("data", (chunk) => {
      if (!timeoutMs || stderr.length < 1_000_000) stderr += chunk;
    });
    child.once("error", (error) => {
      if (timer) clearTimeout(timer);
      reject(error);
    });
    child.once("close", (code) => {
      if (timer) clearTimeout(timer);
      if (timedOut) {
        reject(
          new Error(
            "Local video decoder exceeded the evidence-mode time budget",
          ),
        );
        return;
      }
      if (code === 0) {
        resolve({ stdout, stderr });
      } else {
        reject(
          new Error(
            `${command} exited with code ${code}: ${stderr.trim() || stdout.trim()}`,
          ),
        );
      }
    });
  });
}

async function resolveExecutablePath(
  command: string,
  explicitPath: string | undefined,
  fallbackPath: string | undefined,
): Promise<string> {
  if (explicitPath) return explicitPath;
  try {
    await runCommand(command, ["-version"]);
    return command;
  } catch {
    if (fallbackPath) {
      await fs.access(fallbackPath);
      return fallbackPath;
    }
  }
  throw new Error(`Required executable "${command}" was not found`);
}

// Recorded evidence accepts ordinary local video containers only. Do not let
// an uploaded playlist trigger decoder network requests or read other files.
const EVIDENCE_INPUT_FORMATS = [
  "-protocol_whitelist",
  "file,pipe",
  "-format_whitelist",
  "mov,matroska,webm,avi,mpegts",
] as const;
async function probeVideoDimensions(
  sourcePath: string,
  evidenceMode?: boolean,
) {
  const ffprobePath = await resolveExecutablePath(
    "ffprobe",
    process.env.FFPROBE_PATH,
    packagedPath(ffprobeStatic),
  );
  const { stdout } = await runCommand(
    ffprobePath,
    [
      "-v",
      "error",
      "-select_streams",
      "v:0",
      "-show_entries",
      "stream=width,height",
      "-of",
      "json",
      ...(evidenceMode ? EVIDENCE_INPUT_FORMATS : []),
      sourcePath,
    ],
    evidenceMode ? 15_000 : undefined,
  );
  const parsed = JSON.parse(stdout) as {
    streams?: Array<{ width?: number; height?: number }>;
  };
  return {
    width:
      typeof parsed.streams?.[0]?.width === "number"
        ? parsed.streams[0].width
        : null,
    height:
      typeof parsed.streams?.[0]?.height === "number"
        ? parsed.streams[0].height
        : null,
  };
}

export async function extractVideoFrames(input: {
  readonly fingerprint: string;
  readonly sourceFileName: string;
  readonly sourceByteLength: number;
  readonly sourcePath: string;
  readonly store: VideoAnalysisStore;
  readonly evidenceMode?: boolean;
}): Promise<VideoFrameManifest> {
  const cached = await input.store.readManifest(input.fingerprint);
  if (cached) return cached;

  const frameDir = framesDirPath(input.fingerprint);
  await fs.mkdir(frameDir, { recursive: true });
  const { width, height } = await probeVideoDimensions(
    input.sourcePath,
    input.evidenceMode,
  );
  const ffmpegPath = await resolveExecutablePath(
    "ffmpeg",
    process.env.FFMPEG_PATH,
    packagedPath(ffmpegStatic),
  );
  const decoded = await runCommand(
    ffmpegPath,
    input.evidenceMode
      ? [
          "-hide_banner",
          "-loglevel",
          "info",
          ...EVIDENCE_INPUT_FORMATS,
          "-i",
          input.sourcePath,
          "-an",
          "-vf",
          "setpts=PTS-STARTPTS,select='isnan(prev_selected_t)+gte(t-prev_selected_t,1)',showinfo,scale=640:640:force_original_aspect_ratio=decrease:force_divisible_by=2",
          "-fps_mode",
          "vfr",
          "-frames:v",
          String(EVIDENCE_MAX_SAMPLES),
          "-q:v",
          "2",
          path.join(frameDir, "raw-%06d.jpg"),
        ]
      : [
          "-hide_banner",
          "-loglevel",
          "error",
          "-i",
          input.sourcePath,
          "-vf",
          `fps=${SAMPLE_FPS}`,
          path.join(frameDir, "raw-%06d.jpg"),
        ],
    input.evidenceMode ? 120_000 : undefined,
  );

  const rawFrames = (await fs.readdir(frameDir))
    .filter((entry) => entry.startsWith("raw-") && entry.endsWith(".jpg"))
    .sort();

  // showinfo is before scale and after setpts+select, so timestamps are chosen
  // decoder frame PTS relative to the first decoded frame, not synthetic fps slots.
  const times = input.evidenceMode
    ? [
        ...decoded.stderr.matchAll(
          /\bn:\s*(\d+)\s+pts:\s*[-\d]+\s+pts_time:([-+\d.eE]+)/g,
        ),
      ].map((m) => ({
        index: Number(m[1]),
        ms: Math.round(Number(m[2]) * 1000),
      }))
    : [];
  if (
    input.evidenceMode &&
    (times.length !== rawFrames.length ||
      times.some(
        (t, i) =>
          t.index !== i ||
          !Number.isFinite(t.ms) ||
          t.ms < 0 ||
          (i > 0 && t.ms <= times[i - 1].ms),
      ))
  ) {
    throw new Error("Decoded sample timestamps do not match extracted frames");
  }
  if (rawFrames.length === 0) throw new Error("No decodable video frames");
  const frames = await mapWithConcurrency(
    rawFrames,
    6,
    async (entry, index) => {
      const rawPath = path.join(frameDir, entry);
      const targetPath = path.join(
        frameDir,
        `frame-${String(index + 1).padStart(6, "0")}.png`,
      );
      const rawBuffer = await fs.readFile(rawPath);
      const processed = input.evidenceMode
        ? await (await import("sharp"))
            .default(rawBuffer, { limitInputPixels: 2_000_000 })
            .png()
            .toBuffer()
        : await makeSquareAndCompressServer(rawBuffer, {
            quality: FRAME_COMPRESSION_QUALITY,
            mode: "crop",
            targetSize: FRAME_TARGET_SIZE,
            output: "png",
          });
      await Promise.all([
        fs.writeFile(targetPath, processed),
        fs.rm(rawPath, { force: true }),
      ]);
      const timestampMs = input.evidenceMode ? times[index].ms : index * 1000;
      return {
        frameIndex: index,
        timestampMs,
        timestampLabel: toTimestampLabel(timestampMs),
        imagePath: targetPath,
        width,
        height,
      };
    },
  );

  const manifest: VideoFrameManifest = {
    fingerprint: input.fingerprint,
    sourceFileName: input.sourceFileName,
    sourceByteLength: input.sourceByteLength,
    videoPath: input.sourcePath,
    frameCount: frames.length,
    createdAt: new Date().toISOString(),
    frames,
  };
  await input.store.saveManifest(manifest);
  return manifest;
}
