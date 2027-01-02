import { retrieveMultiEvidence } from "../retrieval/multi-evidence";
import { resolveTimeRange } from "../retrieval/time-range";
import { randomUUID } from "node:crypto";
import { readFile, realpath, stat } from "node:fs/promises";
import path from "node:path";
import type {
  VideoAnalysisChatMessage,
  VideoAnalysisFrameArtifact,
  VideoAnalysisJob,
  VideoAnalysisProviderConfig,
  VideoAnalysisSummaryArtifact,
  VideoAnalysisTimelineEntry,
} from "@/types/video-analysis";
import { VideoAnalysisError } from "../contracts/error-codes";
import type { PersistedVideoAnalysisJob } from "../domain/internal";
import { createProgress, withProgressFrameCount } from "../domain/stages";
import { analyzeFrames } from "../pipeline/analyze-frames";
import { answerChatQuestion } from "../pipeline/answer-chat";
import { buildTimeline } from "../pipeline/build-timeline";
import { extractVideoFrames } from "../pipeline/extract-video";
import {
  analyzeEvidenceFrames,
  answerEvidence,
  buildEvidenceTimeline,
  summarizeEvidence,
} from "../pipeline/evidence";
import { evidenceModeEnabled } from "../providers/evidence-mode";
import { LmStudioVideoAnalysisProvider } from "../providers/lmstudio-provider";
import { LocalOpenAiVideoAnalysisProvider } from "../providers/local-openai-provider";
import type { VideoAnalysisProvider } from "../providers/types";
import {
  ensureRetrievalArtifacts,
  resolveVideoQueryContext,
} from "../retrieval/query-service";
import { LocalVideoAnalysisStore } from "../storage/local-store";
import { sourceVideoPath, frameImagePath, framesDirPath, VIDEO_ANALYSIS_ROOT } from "../storage/paths";
import type { VideoAnalysisStore } from "../storage/types";
import { sha256 } from "../utils/hash";
import { VideoAnalysisWorker } from "../worker/executor";

class VideoAnalysisApplicationService {
  private readonly store: VideoAnalysisStore;
  private readonly worker: VideoAnalysisWorker;
  private readonly jobsById = new Map<string, PersistedVideoAnalysisJob>();
  private readonly jobsByFingerprint = new Map<
    string,
    PersistedVideoAnalysisJob
  >();

  constructor(store?: VideoAnalysisStore) {
    this.store = store ?? new LocalVideoAnalysisStore();
    this.worker = new VideoAnalysisWorker(this.store);
  }

  private providerFor(
    config: VideoAnalysisProviderConfig,
  ): VideoAnalysisProvider {
    if (config.provider === "local-evidence")
      throw new Error("Evidence mode does not use a generative provider");
    return config.provider === "local-openai"
      ? new LocalOpenAiVideoAnalysisProvider(config)
      : new LmStudioVideoAnalysisProvider(config);
  }

  private toPublicJob(job: PersistedVideoAnalysisJob): VideoAnalysisJob {
    const { providerConfig: _providerConfig, ...publicJob } = job;
    return publicJob;
  }

  private remember(job: PersistedVideoAnalysisJob): PersistedVideoAnalysisJob {
    this.jobsById.set(job.jobId, job);
    this.jobsByFingerprint.set(job.fingerprint, job);
    return job;
  }

  private async persist(
    job: PersistedVideoAnalysisJob,
  ): Promise<PersistedVideoAnalysisJob> {
    this.remember(job);
    await this.store.saveJob(job);
    return job;
  }

  private async loadByFingerprint(
    fingerprint: string,
  ): Promise<PersistedVideoAnalysisJob | null> {
    const mem = this.jobsByFingerprint.get(fingerprint);
    if (mem) return mem;
    const disk = await this.store.loadJobByFingerprint(fingerprint);
    return disk ? this.remember(disk) : null;
  }

  private async loadById(
    jobId: string,
  ): Promise<PersistedVideoAnalysisJob | null> {
    const mem = this.jobsById.get(jobId);
    if (mem) return mem;
    const disk = await this.store.loadJobById(jobId);
    return disk ? this.remember(disk) : null;
  }

  async createJob(input: {
    readonly sourceFileName: string;
    readonly videoBuffer: Buffer;
    readonly clientFingerprint?: string | null;
    readonly forceRefresh?: boolean;
    readonly providerConfig: VideoAnalysisProviderConfig;
  }): Promise<VideoAnalysisJob> {
    await this.store.ensureRoot();
    if (
      (input.providerConfig.provider === "local-evidence") !==
      evidenceModeEnabled()
    ) {
      throw new VideoAnalysisError(
        "BAD_REQUEST",
        400,
        "Analysis provider does not match the selected server profile",
      );
    }
    const fingerprint = sha256(input.videoBuffer);
    if (
      input.clientFingerprint &&
      input.clientFingerprint.length > 0 &&
      input.clientFingerprint !== fingerprint
    ) {
      throw new VideoAnalysisError(
        "BAD_REQUEST",
        400,
        "Client fingerprint did not match uploaded video bytes",
      );
    }

    const existing = await this.loadByFingerprint(fingerprint);
    if (input.forceRefresh && existing) {
      this.jobsById.delete(existing.jobId);
      this.jobsByFingerprint.delete(existing.fingerprint);
      await this.worker.removeArtifacts(existing.fingerprint);
    } else if (existing) {
      const cacheSource = this.worker.isRunning(existing.jobId)
        ? "memory"
        : "disk";
      const cached = {
        ...existing,
        cache: {
          fingerprint,
          cacheHit: true,
          source: cacheSource,
        },
      } satisfies PersistedVideoAnalysisJob;
      return this.toPublicJob(await this.persist(cached));
    }

    await this.store.writeSourceVideo(
      fingerprint,
      input.sourceFileName,
      input.videoBuffer,
    );
    const job: PersistedVideoAnalysisJob = {
      ok: true,
      jobId: randomUUID(),
      fingerprint,
      sourceFileName: input.sourceFileName,
      status: "queued",
      progress: createProgress("queued"),
      provider: input.providerConfig.provider,
      cache: {
        fingerprint,
        cacheHit: false,
        source: "upload",
      },
      providerConfig: input.providerConfig,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    await this.persist(job);

    void this.worker.start(job, async () => {
      await this.runJob(
        job.jobId,
        input.videoBuffer.length,
        input.providerConfig,
      );
    });

    return this.toPublicJob(job);
  }

  private async runJob(
    jobId: string,
    sourceByteLength: number,
    providerConfig: VideoAnalysisProviderConfig,
  ): Promise<void> {
    const current = await this.loadById(jobId);
    if (!current) return;
    try {
      const evidenceMode = providerConfig.provider === "local-evidence";
      const provider = evidenceMode ? null : this.providerFor(providerConfig);
      let job = await this.persist({
        ...current,
        status: "extracting",
        progress: createProgress("extracting"),
        updatedAt: new Date().toISOString(),
      });

      const manifest =
        (await this.store.readManifest(job.fingerprint)) ??
        (await extractVideoFrames({
          fingerprint: job.fingerprint,
          sourceFileName: job.sourceFileName,
          sourceByteLength,
          sourcePath: sourceVideoPath(job.fingerprint, job.sourceFileName),
          store: this.store,
          evidenceMode,
        }));

      job = await this.persist({
        ...job,
        status: "analyzing",
        progress: createProgress("analyzing", manifest.frameCount, 0),
        updatedAt: new Date().toISOString(),
      });

      const onFrameComplete = async (
        completed: number,
        total: number,
        failedFrameIndices: readonly number[] = [],
      ) => {
        const fresh = await this.loadById(jobId);
        if (!fresh) return;
        await this.persist({
          ...fresh,
          status: "analyzing",
          progress: {
            ...withProgressFrameCount(createProgress("analyzing", total, completed), completed, total),
            failedFrameIndices,
          },
          updatedAt: new Date().toISOString(),
        });
      };
      const shared = {
        fingerprint: job.fingerprint,
        manifest,
        store: this.store,
        onFrameComplete,
      };
      const { frames, failedFrameIndices } = evidenceMode
        ? { frames: await analyzeEvidenceFrames(shared), failedFrameIndices: [] }
        : await analyzeFrames({ ...shared, provider: provider!, concurrency: 1 });

      job = await this.persist({
        ...job,
        status: "summarizing",
        progress: {
          ...createProgress("summarizing", manifest.frameCount, frames.length),
          failedFrameIndices,
        },
        updatedAt: new Date().toISOString(),
      });

      if (!frames.length) throw new Error("No frame produced validated observations.");
      const timeline = evidenceMode ? buildEvidenceTimeline(frames) : buildTimeline(frames);
      await this.store.saveTimeline(job.fingerprint, timeline);
      const generated = evidenceMode
        ? summarizeEvidence(frames)
        : await provider!.summarizeTimeline(timeline);
      const coverageNote = failedFrameIndices.length
        ? "Partial analysis: " + frames.length + "/" + manifest.frameCount + " sampled frames have validated observations; failed frame indices: " + failedFrameIndices.join(", ") + ". Missing samples are unknown, not evidence of absence."
        : "";
      const summary = coverageNote
        ? { ...generated, timelineText: coverageNote + "\n\n" + generated.timelineText, summaryText: coverageNote + "\n\n" + generated.summaryText }
        : generated;
      await this.store.saveSummary(job.fingerprint, summary);
      if (provider)
        await ensureRetrievalArtifacts({
          fingerprint: job.fingerprint,
          timeline,
          store: this.store,
          provider,
        }).catch((error: unknown) => {
          console.warn(
            `[video-analysis] retrieval bootstrap failed for ${job.fingerprint}`,
            error,
          );
        });

      await this.persist({
        ...job,
        status: "completed",
        progress: {
          ...createProgress("completed", manifest.frameCount, frames.length),
          failedFrameIndices,
        },
        summary,
        updatedAt: new Date().toISOString(),
      });
    } catch (error) {
      const failed = await this.loadById(jobId);
      if (!failed) return;
      await this.persist({
        ...failed,
        status: "error",
        progress: {
          ...failed.progress,
          stage: "error",
        },
        updatedAt: new Date().toISOString(),
        error:
          error instanceof Error
            ? error.message
            : "Unknown video analysis error",
      });
    }
  }

  async getJobStatus(input: {
    readonly jobId?: string | null;
    readonly fingerprint?: string | null;
  }): Promise<VideoAnalysisJob | null> {
    if (input.jobId) {
      const job = await this.loadById(input.jobId);
      return job ? this.toPublicJob(job) : null;
    }
    if (input.fingerprint) {
      const job = await this.loadByFingerprint(input.fingerprint);
      return job ? this.toPublicJob(job) : null;
    }
    return null;
  }

  async clearJob(jobId: string): Promise<VideoAnalysisJob | null> {
    const job = await this.loadById(jobId);
    if (!job) return null;
    this.jobsById.delete(job.jobId);
    this.jobsByFingerprint.delete(job.fingerprint);
    await this.worker.removeArtifacts(job.fingerprint);
    return this.toPublicJob(job);
  }

  async answerQuestion(input: {
    readonly jobId: string;
    readonly question: string;
    readonly messages: readonly VideoAnalysisChatMessage[];
    readonly timeRange?: { readonly start: string; readonly end: string };
  }): Promise<{ readonly answer: string; readonly modelKey: string }> {
    const job = await this.loadById(input.jobId);
    if (!job) {
      throw new VideoAnalysisError(
        "NOT_FOUND",
        404,
        "Video analysis job not found",
      );
    }
    const summary = await this.store.readSummary(job.fingerprint);
    if (!summary) {
      throw new VideoAnalysisError(
        "BAD_REQUEST",
        400,
        "Video analysis summary is not ready yet",
      );
    }
    if (job.providerConfig.provider === "local-evidence") {
      return answerEvidence({
        frames: await this.store.readFrameArtifacts(job.fingerprint),
        question: input.question,
        timeRange: input.timeRange,
      });
    }
    const timeline = await this.store.readTimeline(job.fingerprint);
    const provider = this.providerFor(job.providerConfig);
    const queryContext = await resolveVideoQueryContext({
      job,
      store: this.store,
      provider,
      summary,
      timeline,
      request: {
        question: input.question,
        conversation: input.messages,
        timeRange: input.timeRange,
      },
    });
    const answer = await answerChatQuestion({
      provider,
      question: input.question,
      messages: input.messages,
      queryContext,
    });
    const failed = job.progress.failedFrameIndices ?? [];
    return failed.length
      ? { ...answer, answer: "Partial sampled coverage: " + job.progress.completedFrames + "/" + job.progress.totalFrames + " frames analyzed. Missing samples are unknown, not evidence of absence.\n\n" + answer.answer }
      : answer;
  }

  async answerSelectedRecordings(input: {
    readonly jobIds: readonly string[];
    readonly question: string;
    readonly timeRange?: { readonly start: string; readonly end: string };
  }) {
    const range = resolveTimeRange(input.timeRange, input.question);
    const all = [];
    for (const jobId of [...new Set(input.jobIds)]) {
      const job = await this.loadById(jobId);
      if (!job) throw new VideoAnalysisError("NOT_FOUND", 404, "A selected recording was not found");
      if (job.status !== "completed") throw new VideoAnalysisError("BAD_REQUEST", 400, "All selected recordings must finish analysis first");
      const [frames, manifest] = await Promise.all([
        this.store.readFrameArtifacts(job.fingerprint), this.store.readManifest(job.fingerprint),
      ]);
      all.push({job,frames,manifest});
    }
    return retrieveMultiEvidence({recordings:all,question:input.question,range});
  }

  async getRecordingSampleImage(jobId: string, frameIndex: number): Promise<ArrayBuffer> {
    const job = await this.loadById(jobId);
    if (!job || job.status !== "completed") throw new VideoAnalysisError("NOT_FOUND",404,"Recording not found");
    const manifest = await this.store.readManifest(job.fingerprint);
    if (!manifest?.frames.some(f=>f.frameIndex===frameIndex)) throw new VideoAnalysisError("NOT_FOUND",404,"Sample not found");
    const expected = frameImagePath(job.fingerprint,frameIndex+1);
    try {
      const [root,directory,file] = await Promise.all([realpath(VIDEO_ANALYSIS_ROOT),realpath(framesDirPath(job.fingerprint)),realpath(expected)]);
      if (path.relative(root,directory)!==path.join(job.fingerprint,"frames") || path.dirname(file)!==directory || path.basename(file)!==path.basename(expected)) throw new Error("Invalid file");
      const info=await stat(file);
      if (!info.isFile() || info.size>2*1024*1024) throw new Error("Invalid sample size");
      const bytes=await readFile(file);
      if (!bytes.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]))) throw new Error("Not a PNG");
      return Uint8Array.from(bytes).buffer;
    } catch {
      throw new VideoAnalysisError("NOT_FOUND",404,"Sample image unavailable");
    }
  }

  async listCompletedRecordings() {
    const jobs = await this.store.listJobs();
    return jobs.filter(job=>job.status==="completed").map(job=>({
      jobId:job.jobId,sourceFileName:job.sourceFileName,updatedAt:job.updatedAt,
      completedFrames:job.progress.completedFrames,totalFrames:job.progress.totalFrames,
    })).sort((a,b)=>b.updatedAt.localeCompare(a.updatedAt));
  }

  async getArtifacts(jobId: string): Promise<{
    readonly job: VideoAnalysisJob;
    readonly frames: readonly VideoAnalysisFrameArtifact[];
    readonly timeline: readonly VideoAnalysisTimelineEntry[];
    readonly summary: VideoAnalysisSummaryArtifact | null;
  }> {
    const job = await this.loadById(jobId);
    if (!job) {
      throw new VideoAnalysisError(
        "NOT_FOUND",
        404,
        "Video analysis job not found",
      );
    }
    const [frames, timeline, summary] = await Promise.all([
      this.store.readFrameArtifacts(job.fingerprint),
      this.store.readTimeline(job.fingerprint),
      this.store.readSummary(job.fingerprint),
    ]);
    return { job: this.toPublicJob(job), frames, timeline, summary };
  }
}

export const videoAnalysisService = new VideoAnalysisApplicationService();
