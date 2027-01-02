// Explicit, non-generative recorded-video mode. No live source or identity features.
import type { VideoAnalysisProviderConfig } from "@/types/video-analysis";
export const EVIDENCE_MODEL_KEY = "sample-evidence-v1-yolo26";
export const EVIDENCE_MAX_SAMPLES = 300;
export function evidenceModeEnabled(): boolean {
  return process.env.CAMX2_EVIDENCE_MODE === "1";
}
export function evidenceProviderConfig(): VideoAnalysisProviderConfig {
  return {
    provider: "local-evidence",
    baseUrl: "local-evidence://offline",
    apiToken: "",
    frameModelKey: EVIDENCE_MODEL_KEY,
    summaryModelKey: EVIDENCE_MODEL_KEY,
    embeddingModelKey: "none",
  };
}
