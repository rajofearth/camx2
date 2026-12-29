import { InvalidFrameOutput } from "./frame-output";
import type { VideoAnalysisProviderConfig } from "@/types/video-analysis";

type Message = {role: "system" | "user" | "assistant"; content: string; images?: readonly string[]};
type Options = {temperature: number; maxTokens: number; structured?: {type: "json"; jsonSchema: object}; contextOverflowPolicy?: "rollingWindow"};
const timeoutMs = 180_000;

/** Only deployment-configured endpoints; never accepts model URLs or credentials from uploads. */
export class LocalOpenAiClient {
  private readonly vision: string;
  private readonly embedding: string;
  constructor(config: VideoAnalysisProviderConfig) {
    if (process.env.CAMX2_LOCAL_AI !== "1") throw new Error("Local AI profile is not enabled");
    this.vision = (process.env.CAMX2_VLM_URL ?? "http://vlm:8080").replace(/\/$/, "");
    this.embedding = (process.env.CAMX2_EMBED_URL ?? "http://embedding:8080").replace(/\/$/, "");
    if (config.baseUrl !== this.vision) throw new Error("Local AI configuration changed; reanalyze the video");
  }
  private async post(base: string, path: string, body: object): Promise<unknown> {
    const result = await fetch(base + path, {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify(body), redirect: "error", signal: AbortSignal.timeout(timeoutMs),
    });
    if (!result.ok) throw new Error(`Local model ${path} returned HTTP ${result.status}`);
    return result.json();
  }
  readonly files = {
    prepareImageBase64: async (_file: string, b64: string) => {
      if (b64.length > 12 * 1024 * 1024) throw new Error("Frame exceeds local model image limit");
      return "data:image/png;base64," + b64;
    }
  };
  readonly llm = {model: async (model: string) => ({
    respond: async (messages: readonly Message[], options: Options) => {
      const response = await this.post(this.vision, "/v1/chat/completions", {
        model,
        messages: messages.map(m => ({role: m.role, content: m.images?.length
          ? [{type:"text", text:m.content}, ...m.images.map(url => ({type:"image_url", image_url:{url}}))]
          : m.content})),
        temperature: options.temperature, max_tokens: options.maxTokens,
        ...(options.structured ? {response_format: {type:"json_schema", json_schema:{name:"frame_analysis",strict:true,schema:options.structured.jsonSchema}}} : {}),
      }) as {choices?: {message?: {content?: string}; finish_reason?: string}[]};
      if (options.structured && response.choices?.[0]?.finish_reason === "length") throw new InvalidFrameOutput();
      const content = response.choices?.[0]?.message?.content;
      if (typeof content !== "string" || !content.trim()) {
        if (options.structured) throw new InvalidFrameOutput();
        throw new Error("Local model returned no completion");
      }
      return {content};
    }
  })};
  readonly embeddingModel = {model: async (model: string) => ({
    embed: async (inputs: readonly string[]) => {
      const output: {embedding: number[]}[] = [];
      // llama.cpp has a bounded context and batch; avoid concatenating the whole timeline.
      for (const input of inputs) {
        const response = await this.post(this.embedding, "/v1/embeddings", {model, input, encoding_format:"float"}) as {data?: {embedding?: number[]}[]};
        const vector = response.data?.[0]?.embedding;
        if (!Array.isArray(vector) || vector.length !== 768 || vector.some(x => typeof x !== "number" || !Number.isFinite(x))) throw new Error("Local model returned an invalid embedding");
        output.push({embedding: vector});
      }
      return output;
    }
  })};
}
