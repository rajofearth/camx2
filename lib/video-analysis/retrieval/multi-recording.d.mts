import type { VideoAnalysisFrameArtifact, VideoAnalysisStage } from "@/types/video-analysis";

export interface RecordedQuery {
  readonly recordingIds: readonly string[];
  readonly intent: "colors" | "brightness" | "pixel-change" | "candidates" | "overview";
  readonly ranges?: readonly { recordingId: string; startMs: number; endMs: number }[];
  readonly candidateLabel?: string;
  readonly maxSamplesPerRecording?: number;
}
export interface RecordedEvidenceSource {
  readonly recordingId: string;
  readonly sourceName: string;
  readonly status: VideoAnalysisStage;
  readonly frames: readonly VideoAnalysisFrameArtifact[];
}
export type RecordedEvidenceResult =
  | { readonly ok: false; readonly status: number; readonly message: string }
  | {
    readonly ok: true;
    readonly answerStatus: "supported" | "partial" | "insufficient";
    readonly statements: readonly { recordingId: string; text: string; citationIds: readonly string[] }[];
    readonly citations: readonly {
      id: string; recordingId: string; sourceName: string; frameIndex: number; startMs: number; endMs: number;
      evidenceType: "sample-observation"; modelVersion: string;
    }[];
    readonly coverage: readonly {
      recordingId: string; sourceName: string; totalSampleCount: number; selectedSampleCount: number;
      matchingSampleCount: number; displayedSampleCount: number; detectorUnavailableSamples: number;
      requestedRange: { startMs: number; endMs: number } | null;
      firstSampleMs: number | null; lastSampleMs: number | null; coverageType: "discrete-samples";
      status: "complete" | "not-ready";
    }[];
    readonly limitations: readonly string[];
  };
export function queryRecordedEvidence(request: RecordedQuery, recordings: readonly RecordedEvidenceSource[]): RecordedEvidenceResult;
