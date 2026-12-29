import assert from "node:assert/strict";
import { test } from "node:test";
import {
  observePixels,
  answerEvidence,
  buildEvidenceTimeline,
  summarizeEvidence,
} from "../lib/video-analysis/pipeline/evidence";
import type {
  VideoAnalysisFrameArtifact,
  VideoSampleObservation,
} from "../types/video-analysis";
const pixels = (r: number, g: number, b: number) =>
  Buffer.from(Array.from({ length: 32 * 32 }, () => [r, g, b]).flat());
function frame(
  ms: number,
  label: string,
  observation: VideoSampleObservation,
): VideoAnalysisFrameArtifact {
  return {
    frameIndex: ms,
    timestampMs: ms,
    timestampLabel: label,
    imagePath: "synthetic.png",
    width: 32,
    height: 32,
    sceneSummary: "Measured sample.",
    visibleObjects: [],
    events: [],
    continuityNotes: [],
    rawText: "{}",
    modelKey: "sample-evidence-v1",
    latencyMs: 0,
    observation,
  };
}
const red = pixels(255, 0, 0),
  blue = pixels(0, 0, 255);
const obs = (rgb: Buffer, prev?: Buffer): VideoSampleObservation => ({
  version: 1,
  ...observePixels(rgb, prev),
  detector: "yolo26",
  candidates: [],
});
const frames = [
  frame(0, "00:00.000", obs(red)),
  frame(1067, "00:01.067", obs(blue, red)),
  frame(2133, "00:02.133", obs(blue, blue)),
];
test("deterministic colors, brightness and sample pixel changes", () => {
  assert.equal(frames[0].observation!.colors[0].label, "red");
  assert.equal(frames[0].observation!.colors[0].percent, 100);
  assert.equal(frames[0].observation!.changedPixelPercent, null);
  assert.equal(frames[1].observation!.colors[0].label, "blue");
  assert.equal(frames[1].observation!.changedPixelPercent, 100);
  assert.equal(frames[2].observation!.changedPixelPercent, 0);
});
test("one evidence timeline row per actual sample, no events or extrapolation", () => {
  const tl = buildEvidenceTimeline(frames);
  assert.equal(tl.length, 3);
  assert.ok(
    tl.every(
      (x) => x.startTimestampMs === x.endTimestampMs && x.events.length === 0,
    ),
  );
  const s = summarizeEvidence(frames);
  assert.match(s.summaryText, /00:01\.067/);
  assert.match(s.summaryText, /not continuous/);
  assert.doesNotMatch(s.summaryText, /00:00\.500/);
});
test("query exact timestamp and range, unsupported time abstains", () => {
  const exact = answerEvidence({
    frames,
    question: "What colors at 00:01.067?",
  });
  assert.match(exact.answer, /blue 100%/);
  assert.doesNotMatch(exact.answer, /00:00\.000/);
  const absent = answerEvidence({ frames, question: "Colors at 00:00.500?" });
  assert.match(absent.answer, /No actual sampled frame/);
  const range = answerEvidence({
    frames,
    question: "What colors?",
    timeRange: { start: "00:00.900", end: "00:01.500" },
  });
  assert.match(range.answer, /00:01\.067/);
  assert.doesNotMatch(range.answer, /00:02\.133/);
});
test("identity, action and unobserved object claims abstain", () => {
  assert.match(
    answerEvidence({ frames, question: "Who is the person moving?" }).answer,
    /Not inferable/,
  );
  assert.match(
    answerEvidence({ frames, question: "Did anyone steal anything?" }).answer,
    /Not inferable/,
  );
  assert.match(
    answerEvidence({ frames, question: "Is there a cat?" }).answer,
    /not proof/,
  );
});
test("missing detector is honest, generic candidates remain tentative", () => {
  const missing = frame(0, "00:00.000", {
    ...obs(red),
    detector: "unavailable",
  });
  assert.match(
    answerEvidence({ frames: [missing], question: "Describe objects." }).answer,
    /Detector unavailable|detector unavailable/,
  );
  const candidate = frame(0, "00:00.000", {
    ...obs(red),
    candidates: [{ label: "orange", confidence: 0.8, count: 1 }],
  });
  assert.match(
    answerEvidence({ frames: [candidate], question: "Show orange objects." })
      .answer,
    /Tentative detector candidates/,
  );
});

test("color-name overlap is not an object claim; unavailable detector never implies negative observation", () => {
  const orange = frame(0, "00:00.000", {
    ...obs(pixels(255, 120, 0)),
    detector: "unavailable",
  });
  assert.match(
    answerEvidence({ frames: [orange], question: "Describe orange colors" })
      .answer,
    /orange 100%/,
  );
  assert.match(
    answerEvidence({ frames: [orange], question: "Is there a cat?" }).answer,
    /detector was unavailable/,
  );
  assert.match(
    answerEvidence({
      frames: [orange],
      question: "Colors",
      timeRange: { start: "Infinity:00:00", end: "00:00.000" },
    }).answer,
    /Invalid time range/,
  );
});
