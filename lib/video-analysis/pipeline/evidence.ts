import { readFile } from "node:fs/promises";
import sharp from "sharp";
import type {
  VideoAnalysisFrameArtifact,
  VideoAnalysisSummaryArtifact,
  VideoAnalysisTimelineEntry,
  VideoSampleObservation,
} from "@/types/video-analysis";
import { YOLO_COCO_CLASSES } from "@/app/lib/coco";
import {
  getInputName,
  getOutputNames,
  getSession,
} from "@/app/api/detect/_lib/model";
import { preprocess } from "@/app/api/detect/_lib/preprocess";
import { postprocessYolo26 } from "@/app/api/detect/_lib/postprocess";
import type { VideoAnalysisStore, VideoFrameManifest } from "../storage/types";
import {
  EVIDENCE_MAX_SAMPLES,
  EVIDENCE_MODEL_KEY,
} from "../providers/evidence-mode";
import { parseTimestampToMs, resolveTimeRange } from "../retrieval/time-range";

const THUMB_SIZE = 32;
const MIN_CONFIDENCE = 0.5;
const COLOR_LABELS = [
  "black",
  "gray",
  "white",
  "red",
  "orange",
  "yellow",
  "green",
  "cyan",
  "blue",
  "purple",
  "pink",
] as const;
type Color = (typeof COLOR_LABELS)[number];
const round1 = (n: number) => Math.round(n * 10) / 10;
function colorName(r: number, g: number, b: number): Color {
  const mx = Math.max(r, g, b),
    mn = Math.min(r, g, b),
    d = mx - mn;
  if (mx < 35) return "black";
  if (d < 25 || d / mx < 0.18) return mx > 215 ? "white" : "gray";
  let h =
    mx === r
      ? 60 * ((g - b) / d)
      : mx === g
        ? 60 * ((b - r) / d + 2)
        : 60 * ((r - g) / d + 4);
  if (h < 0) h += 360;
  return h < 15 || h >= 345
    ? "red"
    : h < 45
      ? "orange"
      : h < 70
        ? "yellow"
        : h < 165
          ? "green"
          : h < 195
            ? "cyan"
            : h < 255
              ? "blue"
              : h < 290
                ? "purple"
                : "pink";
}
export function observePixels(
  rgb: Buffer,
  previous?: Buffer,
): Pick<
  VideoSampleObservation,
  "colors" | "meanBrightnessPercent" | "changedPixelPercent"
> {
  if (rgb.length !== THUMB_SIZE * THUMB_SIZE * 3)
    throw Error("Invalid sampled pixel buffer");
  if (previous && previous.length !== rgb.length)
    throw Error("Invalid preceding sampled pixel buffer");
  const counts = new Map<Color, number>();
  let brightness = 0,
    changed = 0;
  const n = rgb.length / 3;
  for (let i = 0; i < rgb.length; i += 3) {
    const r = rgb[i],
      g = rgb[i + 1],
      b = rgb[i + 2],
      name = colorName(r, g, b);
    counts.set(name, (counts.get(name) ?? 0) + 1);
    brightness += 0.2126 * r + 0.7152 * g + 0.0722 * b;
    if (
      previous &&
      (Math.abs(r - previous[i]) +
        Math.abs(g - previous[i + 1]) +
        Math.abs(b - previous[i + 2])) /
        3 >
        20
    )
      changed++;
  }
  const colors = [...counts]
    .map(([label, count]) => ({ label, percent: round1((100 * count) / n) }))
    .filter((x) => x.percent >= 2)
    .sort((a, b) => b.percent - a.percent || a.label.localeCompare(b.label))
    .slice(0, 6);
  return {
    colors,
    meanBrightnessPercent: round1((100 * brightness) / (n * 255)),
    changedPixelPercent: previous ? round1((100 * changed) / n) : null,
  };
}
async function genericCandidates(
  image: Buffer,
): Promise<VideoSampleObservation["candidates"]> {
  const { tensor, image: geometry } = await preprocess(image, "yolo26");
  const session = await getSession("yolo26");
  const output = await session.run({
    [getInputName(session, "yolo26")]: tensor,
  });
  const result = output[getOutputNames(session, "yolo26").output];
  if (!result) throw Error("Missing detector output");
  const found = new Map<
    string,
    { label: string; confidence: number; count: number }
  >();
  for (const d of postprocessYolo26(result, geometry)) {
    // Only generic non-person objects. No face/plate/identity or tracking associations.
    const label = YOLO_COCO_CLASSES[d.class];
    if (!label || label === "person" || d.confidence < MIN_CONFIDENCE) continue;
    const old = found.get(label);
    found.set(label, {
      label,
      confidence: Math.max(old?.confidence ?? 0, d.confidence),
      count: (old?.count ?? 0) + 1,
    });
  }
  return [...found.values()]
    .sort(
      (a, b) => b.confidence - a.confidence || a.label.localeCompare(b.label),
    )
    .slice(0, 16);
}
function colorText(o: VideoSampleObservation): string {
  return o.colors.length
    ? o.colors.map((c) => `${c.label} ${c.percent}%`).join(", ")
    : "No dominant coarse color bin";
}
function candidateText(o: VideoSampleObservation): string {
  if (o.detector === "unavailable")
    return "Generic detector unavailable; no object inference";
  return o.candidates.length
    ? "Tentative detector candidates: " +
        o.candidates
          .map(
            (c) =>
              `${c.label} (${c.count} box${c.count === 1 ? "" : "es"}, max model confidence ${Math.round(c.confidence * 100)}%)`,
          )
          .join("; ")
    : "No non-person detector candidate above threshold; absence not established";
}
const changeText = (o: VideoSampleObservation) =>
  o.changedPixelPercent === null
    ? "First sampled frame; no preceding comparison"
    : `${o.changedPixelPercent}% of thumbnail pixels differ from the preceding sample above the fixed threshold; cause unknown`;
export async function analyzeEvidenceFrames(input: {
  fingerprint: string;
  manifest: VideoFrameManifest;
  store: VideoAnalysisStore;
  onFrameComplete?: (completed: number, total: number) => Promise<void> | void;
}): Promise<VideoAnalysisFrameArtifact[]> {
  const cached = await input.store.readFrameArtifacts(input.fingerprint);
  if (
    cached.length === input.manifest.frameCount &&
    cached.length > 0 &&
    cached.every((x) => x.observation?.version === 1)
  )
    return [...cached];
  let previous: Buffer | undefined;
  let detectorFailed = false;
  const frames: VideoAnalysisFrameArtifact[] = [];
  for (const frame of input.manifest.frames) {
    const t = Date.now(),
      image = await readFile(frame.imagePath);
    const rgb = await sharp(image, { limitInputPixels: 2_000_000 })
      .removeAlpha()
      .toColourspace("srgb")
      .resize(THUMB_SIZE, THUMB_SIZE, { fit: "fill" })
      .raw()
      .toBuffer();
    const metrics = observePixels(rgb, previous);
    previous = rgb;
    let detector: VideoSampleObservation["detector"] = "yolo26";
    let candidates: VideoSampleObservation["candidates"] = [];
    if (detectorFailed) detector = "unavailable";
    else
      try {
        candidates = await genericCandidates(image);
      } catch {
        detector = "unavailable";
        detectorFailed = true;
      }
    const observation: VideoSampleObservation = {
      version: 1,
      ...metrics,
      detector,
      candidates,
    };
    const sceneSummary = `Coarse sampled-image colors: ${colorText(observation)}. Mean brightness ${observation.meanBrightnessPercent}%. ${candidateText(observation)}.`;
    const artifact: VideoAnalysisFrameArtifact = {
      ...frame,
      sceneSummary,
      visibleObjects: candidates.map((c) => `Tentative ${c.label}`),
      events: [],
      continuityNotes: [
        changeText(observation),
        "Sample differences do not establish motion, actions, identity, or events.",
      ],
      observation,
      rawText: JSON.stringify(observation),
      modelKey: EVIDENCE_MODEL_KEY,
      latencyMs: Date.now() - t,
    };
    await input.store.saveFrameArtifact(input.fingerprint, artifact);
    frames.push(artifact);
    await input.onFrameComplete?.(frames.length, input.manifest.frameCount);
  }
  return frames;
}
export function buildEvidenceTimeline(
  frames: readonly VideoAnalysisFrameArtifact[],
): VideoAnalysisTimelineEntry[] {
  // No merged continuous time interval; every row is a single decoder sample.
  return frames.map((f) => ({
    id: `sample-${f.frameIndex}`,
    startFrameIndex: f.frameIndex,
    endFrameIndex: f.frameIndex,
    startTimestampMs: f.timestampMs,
    endTimestampMs: f.timestampMs,
    startTimestampLabel: f.timestampLabel,
    endTimestampLabel: f.timestampLabel,
    summary: f.sceneSummary,
    visibleObjects: f.visibleObjects,
    events: [],
    continuityNotes: f.continuityNotes,
  }));
}
export function summarizeEvidence(
  frames: readonly VideoAnalysisFrameArtifact[],
): VideoAnalysisSummaryArtifact {
  const timelineText = frames
    .map(
      (f) =>
        `${f.timestampLabel}: ${f.sceneSummary} ${f.continuityNotes[0] ?? ""}`,
    )
    .join("\n");
  const selected = frames.slice(0, 8);
  const summaryText = [
    `Evidence-only inspection: ${frames.length} actual decoder sample${frames.length === 1 ? "" : "s"}, nominally at least one second apart. Timestamps refer to sampled frames, not continuous footage.`,
    ...selected.map(
      (f) =>
        `[${f.timestampLabel}] ${f.sceneSummary} ${f.continuityNotes[0] ?? ""}.`,
    ),
    ...(frames.length > selected.length
      ? [
          `Showing the first ${selected.length} observations here; the timeline holds all sampled observations.`,
        ]
      : []),
    ...(frames.length >= EVIDENCE_MAX_SAMPLES
      ? [
          `The ${EVIDENCE_MAX_SAMPLES}-sample limit was reached; later footage may not have been examined.`,
        ]
      : []),
    "Color and pixel-change measurements are descriptive. Detector candidates are uncertain; no action, identity, absence, or incident conclusion is established.",
  ].join("\n\n");
  return {
    timelineText,
    summaryText,
    rawText: summaryText,
    modelKey: EVIDENCE_MODEL_KEY,
  };
}
const words = (s: string) => new Set(s.toLowerCase().match(/[a-z]+/g) ?? []);
const knownLabels = YOLO_COCO_CLASSES.filter((x) => x !== "person");
function containsPhrase(haystack: string, needle: string) {
  return new RegExp(
    `(?:^|[^a-z])${needle.replace(/[.*+?^$${}()|[\]\\]/g, "\\$&")}(?:s)?(?:$|[^a-z])`,
    "i",
  ).test(haystack);
}
export function answerEvidence(input: {
  frames: readonly VideoAnalysisFrameArtifact[];
  question: string;
  timeRange?: { start: string; end: string };
}): { answer: string; modelKey: string } {
  const result = (answer: string) => ({ answer, modelKey: EVIDENCE_MODEL_KEY });
  const q = input.question.trim().toLowerCase(),
    tokens = words(q);
  if (!q || q.length > 4096)
    return result(
      "Please ask a short question about sampled colors, pixel change, or generic detector candidates.",
    );
  if (
    /\b(who|identify|identity|face|person|people|man|woman|suspect|crime|stole|steal|attack|intention|intent|why|cause|license plate|number plate|tracking|track)\b/.test(
      q,
    )
  )
    return result(
      "Not inferable from this evidence. This mode does not identify people, infer causes/actions, track subjects, or verify incidents.",
    );
  const validTime = /^(?:\d{1,2}:)?\d{2}:\d{2}(?:\.\d{1,3})?$/;
  if (
    input.timeRange &&
    (!validTime.test(input.timeRange.start.trim()) ||
      !validTime.test(input.timeRange.end.trim()))
  )
    return result("Invalid time range. Use mm:ss or hh:mm:ss.");
  let range = resolveTimeRange(input.timeRange, q);
  const matches = q.match(/\b(?:\d{1,2}:)?\d{2}:\d{2}(?:\.\d{1,3})?\b/g) ?? [];
  if (!range && matches.length) {
    if (matches.length !== 1)
      return result(
        "The requested times are ambiguous; specify one exact sampled timestamp or a valid range.",
      );
    const t = parseTimestampToMs(matches[0]);
    if (t === null) return result("Invalid time. Use mm:ss or hh:mm:ss.");
    range = { startMs: t, endMs: t };
  }
  const frames = input.frames.filter(
    (f) =>
      !!f.observation &&
      (!range ||
        (f.timestampMs >= range.startMs && f.timestampMs <= range.endMs)),
  );
  if (!frames.length)
    return result(
      "No actual sampled frame is available in that requested time window. Nothing is inferred for unsampled times.",
    );
  const explicitColor = [
    "color",
    "colors",
    "colour",
    "colours",
    "brightness",
    "bright",
    "dark",
    "pattern",
    "striped",
    "stripe",
  ].some((x) => tokens.has(x));
  const colors = explicitColor || COLOR_LABELS.some((x) => tokens.has(x));
  const changes = [
    "change",
    "changes",
    "changed",
    "changing",
    "difference",
    "differences",
    "movement",
    "motion",
    "moving",
  ].some((x) => tokens.has(x));
  const objectIntent = [
    "object",
    "objects",
    "detector",
    "detect",
    "detected",
    "detections",
    "item",
    "items",
    "fruit",
  ].some((x) => tokens.has(x));
  const specific = knownLabels.filter(
    (label) =>
      containsPhrase(q, label) &&
      !(
        explicitColor &&
        !objectIntent &&
        COLOR_LABELS.some((c) => c === label)
      ),
  );
  const objects = specific.length > 0 || objectIntent;
  const overview = [
    "describe",
    "summary",
    "summarize",
    "overview",
    "visible",
    "see",
    "observations",
  ].some((x) => tokens.has(x));
  if (!colors && !changes && !objects && !overview)
    return result(
      "Not inferable from the sampled evidence. Ask about colors, brightness, pixel differences, or generic detector candidates at a sampled time. Actions and events are not verified.",
    );
  const filtered = specific.length
    ? frames.filter((f) =>
        f.observation!.candidates.some((c) =>
          specific.includes(c.label as (typeof knownLabels)[number]),
        ),
      )
    : frames;
  if (specific.length && !filtered.length) {
    if (frames.some((f) => f.observation!.detector === "unavailable"))
      return result(
        "The generic detector was unavailable for some or all selected samples. No reliable object conclusion or absence can be established.",
      );
    return result(
      "No matching tentative detector candidate in the selected sampled frames. This is not proof that an object was absent, especially between samples.",
    );
  }
  const shown = filtered.slice(0, 6);
  const lines = shown.map((f) => {
    const o = f.observation!,
      segments: string[] = [];
    if (colors || overview)
      segments.push(
        `Coarse colors: ${colorText(o)}; brightness ${o.meanBrightnessPercent}%.`,
      );
    if (changes || overview) segments.push(changeText(o) + ".");
    if (objects || overview) segments.push(candidateText(o) + ".");
    return `[${f.timestampLabel}] ${segments.join(" ")}`;
  });
  return result(
    [
      `Observed ${filtered.length} matching sampled frame${filtered.length === 1 ? "" : "s"}; showing ${shown.length}.`,
      ...lines,
      "Only sampled pixels and tentative generic detections are reported. No claim about between-sample activity, tracks, actions, or confirmed absence.",
    ].join("\n"),
  );
}
