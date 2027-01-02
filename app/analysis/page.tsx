"use client";

import Link from "next/link";
import type React from "react";
import { useEffect, useMemo, useRef, useState } from "react";
import { AnalysisVideoPlayer } from "@/components/analysis/analysis-video-player";
import { useAnalysisSession } from "@/components/analysis/video-watch-session";
import type { VideoAnalysisArtifactsResponse } from "@/types/video-analysis";

// ─── Pipeline step definition ────────────────────────────────────────────────

type StepStatus = "complete" | "active" | "pending" | "error";

interface PipelineStep {
  id: string;
  icon: string;
  label: string;
  stat?: string;
  status: StepStatus;
}

function buildPipelineSteps(
  uploadPhase: string,
  analyzedFrames: number,
  totalFrames: number,
  hasError: boolean,
  evidenceMode: boolean,
): PipelineStep[] {
  const completed = (step: string) => {
    const order = [
      "uploading",
      "extracting",
      "analyzing",
      "summarizing",
      "completed",
    ];
    const currentIdx = order.indexOf(uploadPhase);
    const stepIdx = order.indexOf(step);
    if (uploadPhase === "completed") return true;
    return currentIdx > stepIdx;
  };

  const isCurrent = (step: string) =>
    uploadPhase === step ||
    (step === "uploading" && uploadPhase === "checking_cache");

  const status = (step: string): StepStatus => {
    if (hasError && isCurrent(step)) return "error";
    if (completed(step)) return "complete";
    if (isCurrent(step)) return "active";
    return "pending";
  };

  return [
    {
      id: "uploading",
      icon: "check_circle",
      label: "Pre-process Payload",
      stat: status("uploading") === "complete" ? "100%" : "--",
      status: status("uploading"),
    },
    {
      id: "extracting",
      icon: "check_circle",
      label: "Frame Extraction",
      stat: status("extracting") === "complete" ? "done" : "--",
      status: status("extracting"),
    },
    {
      id: "analyzing",
      icon: "radar",
      label: "Frame analysis",
      stat:
        uploadPhase === "analyzing"
          ? `${Math.round((analyzedFrames / Math.max(totalFrames, 1)) * 100)}%`
          : status("analyzing") === "complete"
            ? "100%"
            : "--",
      status: status("analyzing"),
    },
    {
      id: "combining",
      icon: "memory",
      label: evidenceMode ? "Summarize Samples" : "Model Summary",
      stat:
        status("summarizing") === "complete" || uploadPhase === "completed"
          ? "done"
          : "--",
      status: status("summarizing"),
    },
    {
      id: "report",
      icon: "summarize",
      label: "Post-process & Report",
      stat: uploadPhase === "completed" ? "done" : "--",
      status: uploadPhase === "completed" ? "complete" : "pending",
    },
  ];
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function AnalysisPage(): React.JSX.Element {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const {
    analyzedFrames,
    attachVideo,
    buildHref,
    clearCache,
    isCacheActionPending,
    job,
    phaseLabel,
    runFreshAnalysis,
    selectedVideoName,
    selectedVideoUrl,
    totalFrames,
    uploadPhase,
    error,
  } = useAnalysisSession();

  const evidenceMode = job?.provider === "local-evidence";
  const [artifactData, setArtifactData] =
    useState<VideoAnalysisArtifactsResponse | null>(null);
  const [artifactFailure, setArtifactFailure] = useState<string | null>(null);
  const [seekRequest, setSeekRequest] = useState<{
    ms: number;
    sequence: number;
  } | null>(null);
  useEffect(() => {
    setArtifactData(null);
    setArtifactFailure(null);
    setSeekRequest(null);
    if (!job || job.status !== "completed") return;
    const controller = new AbortController();
    const id = job.jobId;
    fetch(`/api/video-analysis/jobs/${id}/artifacts`, {
      cache: "no-store",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw Error("Could not load recorded observations");
        const data = (await response.json()) as VideoAnalysisArtifactsResponse;
        if (!data.ok || data.job.jobId !== id || !Array.isArray(data.frames))
          throw Error("Observation response does not match recording");
        if (!controller.signal.aborted) setArtifactData(data);
      })
      .catch((error) => {
        if (!controller.signal.aborted)
          setArtifactFailure(
            error instanceof Error
              ? error.message
              : "Could not load observations",
          );
      });
    return () => controller.abort();
  }, [job?.jobId, job?.status]);
  const frames =
    artifactData?.job.jobId === job?.jobId ? (artifactData?.frames ?? []) : [];
  const exportObservations = () => {
    if (!job || !frames.length) return;
    const content = {
      provider: job.provider,
      source: job.sourceFileName,
      summary: job.summary?.summaryText,
      frames: frames.map(
        ({
          timestampMs,
          timestampLabel,
          sceneSummary,
          visibleObjects,
          events,
          continuityNotes,
          observation,
          modelKey,
        }) => ({
          timestampMs,
          timestampLabel,
          sceneSummary,
          visibleObjects,
          events,
          continuityNotes,
          observation,
          modelKey,
        }),
      ),
    };
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(content, null, 2)], {
        type: "application/json",
      }),
    );
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "camx2-observations.json";
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const pipelineSteps = useMemo(
    () =>
      buildPipelineSteps(
        uploadPhase,
        analyzedFrames,
        totalFrames,
        uploadPhase === "error",
        evidenceMode,
      ),
    [analyzedFrames, totalFrames, uploadPhase, evidenceMode],
  );

  const seqLabel = job?.jobId?.slice(0, 7).toUpperCase() ?? "NO RECORDING";
  const cameraLabel = job?.sourceFileName ?? "No video selected";

  return (
    <div className="flex h-full min-h-0 overflow-hidden p-2 gap-2">
      {/* ── Left aside: Upload + Pipeline ──────────────────────────── */}
      <aside className="w-72 flex flex-col gap-2 shrink-0">
        {/* Source Payload card */}
        <div className="bg-op-surface border border-op-border rounded-sm p-4 flex flex-col gap-3">
          <div className="font-mono text-xs text-foreground uppercase tracking-wider mb-1">
            Source Payload
          </div>

          {/* Drop zone */}
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="border border-dashed border-op-border-active hover:border-op-silver transition-colors bg-op-base p-6 flex flex-col items-center justify-center text-center gap-2 cursor-pointer h-32 rounded-sm"
          >
            <span className="material-symbols-outlined text-op-text-sec text-[28px]">
              upload_file
            </span>
            <span className="text-xs text-op-text-sec">
              {selectedVideoName ? (
                <span className="text-op-silver">{selectedVideoName}</span>
              ) : (
                <>
                  Drag &amp; drop video payload
                  <br />
                  or{" "}
                  <span className="text-foreground underline underline-offset-2">
                    browse directory
                  </span>
                </>
              )}
            </span>
          </button>

          <div className="flex justify-between items-center text-[10px] font-mono text-op-text-sec">
            <span>MAX: 128 MiB</span>
            <span>H.264/H.265</span>
          </div>

          {/* Action buttons – only shown when a job exists */}
          {(job || selectedVideoUrl) && (
            <div className="flex flex-wrap gap-2 pt-1 border-t border-op-border">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="text-[10px] font-mono text-op-text-sec hover:text-foreground uppercase tracking-wider transition-colors"
              >
                Replace
              </button>
              <span className="text-op-border">|</span>
              <button
                type="button"
                onClick={() => {
                  void runFreshAnalysis();
                }}
                disabled={isCacheActionPending || !selectedVideoUrl}
                className="text-[10px] font-mono text-op-text-sec hover:text-foreground uppercase tracking-wider transition-colors disabled:opacity-40"
              >
                Fresh Run
              </button>
              <span className="text-op-border">|</span>
              <button
                type="button"
                onClick={() => {
                  void clearCache();
                }}
                disabled={isCacheActionPending || !job}
                className="text-[10px] font-mono text-op-text-sec hover:text-op-critical uppercase tracking-wider transition-colors disabled:opacity-40"
              >
                Clear Cache
              </button>
            </div>
          )}
        </div>

        {/* Analysis Pipeline card */}
        <div className="flex-1 bg-op-surface border border-op-border rounded-sm p-4 flex flex-col overflow-hidden">
          <div className="flex justify-between items-center mb-4">
            <span className="font-mono text-xs text-foreground uppercase tracking-wider">
              Analysis Pipeline
            </span>
            <span className="px-2 py-0.5 bg-op-base border border-op-border-active text-[10px] font-mono text-op-text-sec rounded-sm">
              {seqLabel}
            </span>
          </div>

          <div className="flex-1 overflow-y-auto pr-2">
            <ul className="flex flex-col font-mono text-xs">
              {pipelineSteps.map((step, idx) => {
                const isLast = idx === pipelineSteps.length - 1;
                const isActive = step.status === "active";
                const isComplete = step.status === "complete";

                const rowColor = isActive
                  ? "text-foreground"
                  : isComplete
                    ? "text-op-silver"
                    : "text-op-text-sec";

                const iconColor = isActive
                  ? "text-foreground"
                  : isComplete
                    ? "text-op-silver"
                    : "text-op-text-sec";

                return (
                  <li key={step.id} className="flex flex-col relative">
                    {isActive && (
                      <div className="absolute -left-4 top-0 bottom-0 w-1 bg-op-silver" />
                    )}
                    <div
                      className={`flex items-center gap-3 py-2 ${rowColor} ${
                        isActive
                          ? "bg-op-elevated px-2 -mx-2 rounded-sm border border-op-border"
                          : ""
                      }`}
                    >
                      <span
                        className={`material-symbols-outlined text-[16px] ${iconColor} ${isActive ? "animate-pulse" : ""}`}
                        style={
                          isComplete
                            ? { fontVariationSettings: '"FILL" 1' }
                            : undefined
                        }
                      >
                        {step.icon}
                      </span>
                      <span className={isActive ? "font-medium" : ""}>
                        {step.label}
                      </span>
                      <span
                        className={`ml-auto text-[10px] ${isComplete ? "text-op-silver" : "text-op-text-sec"}`}
                      >
                        {step.stat}
                      </span>
                    </div>
                    {!isLast && (
                      <div
                        className={`h-4 border-l ml-1.75 ${
                          isComplete
                            ? "border-op-border-active"
                            : "border-op-border"
                        }`}
                      />
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </aside>

      {/* ── Right section: Viewer + Bottom Row ─────────────────────── */}
      <section className="flex-1 flex flex-col gap-2 min-w-0">
        {/* Error banner */}
        {error && (
          <div className="border border-op-critical bg-op-critical/10 px-4 py-2 font-mono text-xs text-foreground rounded-sm">
            {error}
          </div>
        )}

        {/* Viewer & Scrubber – flex-[3] */}
        <div className="flex-3 bg-op-surface border border-op-border rounded-sm relative overflow-hidden flex flex-col min-h-0">
          <AnalysisVideoPlayer
            src={selectedVideoUrl}
            title={cameraLabel.toUpperCase()}
            statusLabel={selectedVideoUrl ? "LOCAL FILE" : "NO FILE"}
            sampleTimesMs={
              evidenceMode ? frames.map((frame) => frame.timestampMs) : []
            }
            seekRequest={evidenceMode ? seekRequest : null}
          />

          {/* Summary strip */}
          {job?.summary && (
            <div className="border-t border-op-border bg-op-elevated px-4 py-3 shrink-0 max-h-48 overflow-y-auto">
              <div className="flex items-center justify-between mb-1">
                <span className="font-mono text-[10px] text-op-text-sec uppercase tracking-widest">
                  {evidenceMode
                    ? "Sampled evidence"
                    : "Unverified model summary"}
                </span>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-[10px] text-op-text-sec">
                    {job.cache.cacheHit
                      ? `Cache hit (${job.cache.source})`
                      : "Fresh run"}
                  </span>
                  <Link
                    href={buildHref("/analysis/query")}
                    className="flex items-center gap-1 font-mono text-[10px] text-op-silver hover:text-foreground transition-colors uppercase tracking-wider"
                  >
                    <span className="material-symbols-outlined text-[12px]">
                      psychology
                    </span>
                    {evidenceMode ? "Query observations" : "Query model"}
                  </Link>
                </div>
              </div>
              <p className="text-sm leading-6 text-op-silver whitespace-pre-wrap">
                {job.summary.summaryText}
              </p>
            </div>
          )}

          {/* Header action row */}
          <div className="absolute top-[calc(var(--player-header-h,2rem)+1px)] right-0 z-20 hidden">
            {/* kept for potential use */}
          </div>
        </div>

        <div className="flex-2 flex flex-col bg-op-surface border border-op-border rounded-sm overflow-hidden min-h-0">
          <div className="h-10 border-b border-op-border bg-op-elevated px-4 flex items-center justify-between shrink-0">
            <span className="font-mono text-xs text-foreground uppercase tracking-widest">
              {evidenceMode ? "Sample observations" : "Frame descriptions"}
            </span>
            <button
              type="button"
              disabled={!frames.length}
              onClick={exportObservations}
              className="bg-foreground text-op-base px-3 py-1.5 text-[10px] font-mono font-bold uppercase rounded-sm disabled:opacity-35"
            >
              Export observations
            </button>
          </div>
          <div className="px-4 py-2 border-b border-op-border text-xs text-op-text-sec">
            {evidenceMode
              ? "Actual sampled decoder timestamps. Colors and pixel differences are measured; object candidates are tentative, not incidents."
              : "Model descriptions may be inaccurate. No identity, event, or confidence is independently confirmed here."}
          </div>
          <div className="flex-1 overflow-y-auto">
            {!frames.length && (
              <p className="p-4 text-sm text-op-text-sec" role="status">
                {artifactFailure ??
                  (job?.status === "completed"
                    ? "Loading actual observations…"
                    : job
                      ? phaseLabel
                      : "Upload a local recording to see observations.")}
              </p>
            )}
            {frames.map((frame) => (
              <div
                key={frame.frameIndex}
                className="grid grid-cols-[7rem_1fr] gap-3 px-4 py-3 border-b border-op-border text-xs items-start"
              >
                <div className="font-mono text-op-silver">
                  <button
                    type="button"
                    disabled={!evidenceMode || !selectedVideoUrl}
                    className="text-left hover:text-foreground disabled:cursor-default"
                    onClick={() =>
                      setSeekRequest((old) => ({
                        ms: frame.timestampMs,
                        sequence: (old?.sequence ?? 0) + 1,
                      }))
                    }
                    aria-label={`Seek to sampled frame ${frame.timestampLabel}`}
                  >
                    {frame.timestampLabel}
                  </button>
                  <div className="text-op-text-sec mt-1">
                    Sample {frame.frameIndex + 1}
                  </div>
                </div>
                <div className="min-w-0">
                  <p className="text-op-silver leading-relaxed">
                    {frame.sceneSummary}
                  </p>
                  {frame.observation && (
                    <div className="flex flex-wrap gap-2 mt-2">
                      {frame.observation.colors.map((c) => (
                        <span
                          key={c.label}
                          className="border border-op-border px-2 py-1 rounded-sm font-mono text-op-text-sec"
                        >
                          {c.label} {c.percent}%
                        </span>
                      ))}
                      <span className="border border-op-border px-2 py-1 rounded-sm font-mono text-op-text-sec">
                        Change{" "}
                        {frame.observation.changedPixelPercent === null
                          ? "—"
                          : `${frame.observation.changedPixelPercent}%`}
                      </span>
                    </div>
                  )}
                  <p className="text-op-text-sec mt-2">
                    {frame.continuityNotes[0]}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Open AI Query CTA — visible when analysis is done */}
      {uploadPhase === "completed" && (
        <Link
          href={buildHref("/analysis/query")}
          className="fixed bottom-6 right-6 z-50 flex items-center gap-2 bg-op-silver text-op-base px-4 py-2.5 font-mono text-xs font-bold uppercase tracking-wider hover:bg-foreground transition-colors duration-75 shadow-lg"
        >
          <span className="material-symbols-outlined text-[16px]">
            psychology
          </span>
          {evidenceMode ? "Query observations" : "Query model"}
          <span className="material-symbols-outlined text-[14px]">
            arrow_forward
          </span>
        </Link>
      )}

      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        accept="video/*"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) void attachVideo(file);
        }}
      />
    </div>
  );
}
