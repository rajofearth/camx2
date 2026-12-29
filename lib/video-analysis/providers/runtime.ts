import { evidenceModeEnabled, evidenceProviderConfig } from "./evidence-mode";
import {
  DEFAULT_MODEL_CONFIGURATION,
  parseModelConfigurationJson,
} from "@/app/lib/model-configuration-shared";
import type { VideoAnalysisProviderConfig } from "@/types/video-analysis";

export function defaultProviderConfig(): VideoAnalysisProviderConfig {
  if (evidenceModeEnabled()) return evidenceProviderConfig();
  if (process.env.CAMX2_LOCAL_AI === "1") {
    return {
      provider: "local-openai",
      baseUrl: (process.env.CAMX2_VLM_URL ?? "http://vlm:8080").replace(
        /\/$/,
        "",
      ),
      apiToken: "",
      frameModelKey: "lfm2.5-vl-450m-q4",
      summaryModelKey: "lfm2.5-vl-450m-q4",
      embeddingModelKey: "nomic-embed-text-v1.5-q4",
    };
  }
  return {
    provider: "lmstudio",
    baseUrl:
      process.env.LMSTUDIO_BASE_URL ?? DEFAULT_MODEL_CONFIGURATION.baseUrl,
    apiToken: process.env.LM_API_TOKEN ?? "",
    frameModelKey: DEFAULT_MODEL_CONFIGURATION.frameAnalysisModelKey,
    summaryModelKey: DEFAULT_MODEL_CONFIGURATION.summaryChatModelKey,
    embeddingModelKey:
      process.env.LM_EMBEDDING_MODEL_KEY ??
      DEFAULT_MODEL_CONFIGURATION.embeddingModelKey,
  };
}

export function parseProviderConfigFromFormData(
  raw: FormDataEntryValue | null,
): VideoAnalysisProviderConfig {
  if (evidenceModeEnabled() || process.env.CAMX2_LOCAL_AI === "1")
    return defaultProviderConfig();
  if (typeof raw !== "string" || raw.trim() === "") {
    return defaultProviderConfig();
  }

  const config = parseModelConfigurationJson(raw);
  return {
    provider: "lmstudio",
    baseUrl: config.baseUrl,
    apiToken: config.apiToken,
    frameModelKey: config.frameAnalysisModelKey,
    summaryModelKey: config.summaryChatModelKey,
    embeddingModelKey:
      process.env.LM_EMBEDDING_MODEL_KEY ?? config.embeddingModelKey,
  };
}
