import type { VideoAnalysisFrameArtifact } from "@/types/video-analysis";
import type { VideoAnalysisProvider } from "../providers/types";
import { InvalidFrameOutput } from "../providers/frame-output";
import type { VideoAnalysisStore, VideoFrameManifest } from "../storage/types";
import { mapWithConcurrency } from "../utils/concurrency";

export async function analyzeFrames(input: {
  readonly fingerprint: string;
  readonly manifest: VideoFrameManifest;
  readonly provider: VideoAnalysisProvider;
  readonly store: VideoAnalysisStore;
  readonly concurrency: number;
  readonly onFrameComplete?: (
    completed: number,
    total: number,
    failedFrameIndices: readonly number[],
  ) => Promise<void> | void;
}): Promise<{ frames: readonly VideoAnalysisFrameArtifact[]; failedFrameIndices: readonly number[] }> {
  // Existing completed jobs are not silently rewritten. Fresh analysis is explicit.
  const cached = new Map((await input.store.readFrameArtifacts(input.fingerprint)).map(frame => [frame.frameIndex, frame]));
  const failedFrameIndices: number[] = [];
  let completed = 0;
  let notifications = Promise.resolve();
  const notify = async () => {
    const count = completed;
    const failures = [...failedFrameIndices].sort((a,b) => a-b);
    notifications = notifications.then(async () => { await input.onFrameComplete?.(count, input.manifest.frameCount, failures); });
    await notifications;
  };
  const frames = await mapWithConcurrency(
    input.manifest.frames,
    input.concurrency,
    async (frame) => {
      const existing = cached.get(frame.frameIndex);
      if (existing && existing.timestampMs === frame.timestampMs && existing.imagePath === frame.imagePath) {
        completed++;
        await notify();
        return existing;
      }
      const startedAt = Date.now();
      let analysis: Awaited<ReturnType<VideoAnalysisProvider["analyzeFrame"]>> | undefined;
      // Invalid structured output is recoverable. Storage/transport/model availability
      // and other unexpected errors still fail the job rather than masquerade as a gap.
      for (let attempt = 0; attempt < 2; attempt++) {
        try {
          analysis = await input.provider.analyzeFrame({
            imagePath: frame.imagePath,
            timestampLabel: frame.timestampLabel,
            retry: attempt > 0,
          });
          break;
        } catch (error) {
          if (!(error instanceof InvalidFrameOutput)) throw error;
        }
      }
      if (!analysis) {
        failedFrameIndices.push(frame.frameIndex);
        await notify();
        return null;
      }
      const artifact: VideoAnalysisFrameArtifact = {
        frameIndex: frame.frameIndex,
        timestampMs: frame.timestampMs,
        timestampLabel: frame.timestampLabel,
        ...analysis,
        latencyMs: Date.now() - startedAt,
        imagePath: frame.imagePath,
        width: frame.width,
        height: frame.height,
      };
      await input.store.saveFrameArtifact(input.fingerprint, artifact);
      completed++;
      await notify();
      return artifact;
    },
  );
  return {
    frames: frames.filter((frame): frame is VideoAnalysisFrameArtifact => frame !== null).sort((left, right) => left.frameIndex - right.frameIndex),
    failedFrameIndices: failedFrameIndices.sort((left,right) => left-right),
  };
}
