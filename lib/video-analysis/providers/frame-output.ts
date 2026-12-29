import { frameAnalysisResponseSchema } from "../contracts/schemas";

export class InvalidFrameOutput extends Error {
  constructor() {
    super("Frame model returned invalid structured output.");
    this.name = "InvalidFrameOutput";
  }
}

export function parseFrameOutput(rawText: string | undefined) {
  try {
    if (!rawText?.trim()) throw new InvalidFrameOutput();
    return frameAnalysisResponseSchema.parse(JSON.parse(rawText));
  } catch {
    throw new InvalidFrameOutput();
  }
}
