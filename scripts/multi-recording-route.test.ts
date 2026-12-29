import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { test } from "node:test";
import type { PersistedVideoAnalysisJob } from "@/lib/video-analysis/domain/internal";
import type { VideoAnalysisFrameArtifact, VideoAnalysisStage, VideoAnalysisProviderConfig } from "@/types/video-analysis";

test("actual route with validated isolated on-disk artifacts", async t => {
const root = await mkdtemp(path.join(tmpdir(), "camx2-multi-evidence-qa-"));
process.env.CAMX2_EVIDENCE_MODE = "1";
process.env.CAMX2_DATA_DIR = root;
const { LocalVideoAnalysisStore } = await import("@/lib/video-analysis/storage/local-store");
const { POST } = await import("@/app/api/video-analysis/query/route");
const store = new LocalVideoAnalysisStore();
const a = "10000000-0000-4000-8000-000000000001";
const b = "10000000-0000-4000-8000-000000000002";
const pending = "10000000-0000-4000-8000-000000000003";
const other = "10000000-0000-4000-8000-000000000004";
const unknown = "10000000-0000-4000-8000-000000000005";
const corrupt = "10000000-0000-4000-8000-000000000006";

async function seed(id: string, hex: string, color: string, status: VideoAnalysisStage = "completed", provider: VideoAnalysisProviderConfig["provider"] = "local-evidence") {
  const fingerprint = hex.repeat(64);
  const job: PersistedVideoAnalysisJob = {
    ok: true, jobId: id, fingerprint, sourceFileName: `C:\\SYNTHETIC_SENTINEL\\${color}.webm`,
    status, progress: { stage: status, totalFrames: 3, completedFrames: status === "completed" ? 3 : 1, completionRatio: status === "completed" ? 1 : 1/3 },
    provider, providerConfig: { provider, baseUrl: "local-evidence://offline", apiToken: "", frameModelKey: "synthetic-test", summaryModelKey: "synthetic-test", embeddingModelKey: "none" },
    cache: { fingerprint, cacheHit: false, source: "upload" },
    createdAt: "2026-01-01T00:00:00.000Z", updatedAt: "2026-01-01T00:00:00.000Z",
  };
  await store.saveJob(job);
  const pts = [0, 1000, 2133.5];
  for (let i = 0; i < (status === "completed" ? 3 : 1); i++) {
    const f: VideoAnalysisFrameArtifact = {
      frameIndex: i, timestampMs: pts[i], timestampLabel: String(pts[i]), sceneSummary: "Synthetic QA only",
      visibleObjects: [], events: [], continuityNotes: [], rawText: "SYNTHETIC_RAW_SENTINEL",
      modelKey: "synthetic-test", latencyMs: 0, imagePath: "/SYNTHETIC_SENTINEL/frame.png", width: 320, height: 180,
      observation: { version: 1, colors: [{ label: color, percent: 100 }], meanBrightnessPercent: 50,
        changedPixelPercent: i === 0 ? null : 0, detector: color === "blue" ? "yolo26" : "unavailable",
        candidates: color === "blue" && i === 0 ? [{ label: "orange", count: 2, confidence: .82 }] : [] },
    };
    await store.saveFrameArtifact(fingerprint, f);
  }
}
await seed(a, "a", "red");
await seed(b, "b", "blue");
await seed(pending, "c", "yellow", "analyzing");
await seed(other, "d", "purple", "completed", "local-openai");
await seed(corrupt, "e", "black");
await store.saveFrameArtifact("e".repeat(64), { frameIndex: 0 } as VideoAnalysisFrameArtifact);

const base = { recordingIds: [a, b], intent: "colors" };
function req(body: unknown, headers: Record<string, string> = {}) {
  return new Request("http://127.0.0.1/api/video-analysis/query", {
    method: "POST", headers: { host: "127.0.0.1", "content-type": "application/json", ...headers },
    body: typeof body === "string" ? body : JSON.stringify(body),
  });
}
async function query(body: unknown, headers?: Record<string, string>) {
  const response = await POST(req(body, headers));
  const raw = await response.text();
  assert.ok(!raw.includes("SYNTHETIC_SENTINEL") && !raw.includes("SYNTHETIC_RAW_SENTINEL") && !raw.includes(root), "private sentinel leaked");
  return { status: response.status, body: JSON.parse(raw) };
}
  try {
    await t.test("two serverside recordings with collision-free citations", async () => {
      const r = await query(base); assert.equal(r.status, 200); assert.equal(r.body.answerStatus, "supported");
      assert.equal(r.body.citations.length, 6); assert.equal(new Set(r.body.citations.map((c: {id: string}) => c.id)).size, 6);
    });
    await t.test("range preserves exact fractional PTS and excludes other recording", async () => {
      const r = await query({ recordingIds: [a], intent: "overview", ranges: [{ recordingId: a, startMs: 2133, endMs: 2134 }] });
      assert.equal(r.status, 200); assert.equal(r.body.citations.length, 1); assert.equal(r.body.citations[0].startMs, 2133.5); assert.equal(r.body.citations[0].recordingId, a);
      assert.equal(r.body.citations[0].sourceName, "red.webm");
    });
    await t.test("missing evidence and incomplete recording abstain", async () => {
      const r = await query({ recordingIds: [a, pending], intent: "overview", ranges: [{ recordingId: a, startMs: 700, endMs: 700 }] });
      assert.equal(r.body.answerStatus, "insufficient"); assert.equal(r.body.citations.length, 0); assert.equal(r.body.coverage[1].displayedSampleCount, 0);
    });
    await t.test("tentative candidate only; detector absence is not object absence", async () => {
      const r = await query({ ...base, intent: "candidates", candidateLabel: "orange" });
      assert.equal(r.body.answerStatus, "partial"); assert.equal(r.body.citations.length, 1); assert.match(r.body.statements[0].text, /not proof of absence/i);
    });
    await t.test("bad host, cross origin, cross site", async () => {
      for (const headers of [{ host: "example.com" }, { origin: "https://example.com" }, { "sec-fetch-site": "cross-site" }] as Record<string, string>[]) {
        assert.equal((await query(base, headers)).status, 403);
      }
    });
    await t.test("feature is disabled by default", async () => {
      process.env.CAMX2_EVIDENCE_MODE = "0";
      try { assert.equal((await query(base)).status, 403); } finally { process.env.CAMX2_EVIDENCE_MODE = "1"; }
    });
    await t.test("strict schema, invalid ID, unknown inputs, invalid range", async () => {
      for (const invalid of [{...base, frames: []}, {...base, recordingIds: ["../../etc/passwd"]}, {...base, recordingIds:[a,a]}, {...base, intent: "identity"}, {...base, candidateLabel:"orange"}, {...base, ranges:[{recordingId: unknown,startMs:0,endMs:1}]}, {...base, ranges:[{recordingId:a,startMs:2,endMs:1}]}, {...base, maxSamplesPerRecording:7}, "{bad"]) {
        assert.equal((await query(invalid)).status, 400);
      }
    });
    await t.test("unknown job and wrong provider fail closed", async () => {
      assert.equal((await query({...base, recordingIds:[unknown]})).status, 404);
      assert.equal((await query({...base, recordingIds:[a,other]})).status, 409);
    });
    await t.test("oversized JSON with and without content-length, media type", async () => {
      assert.equal((await query(base, {"content-length":"20000"})).status, 413);
      assert.equal((await query(" ".repeat(17000))).status, 413);
      assert.equal((await query(base, {"content-type":"text/plain"})).status, 415);
    });
    await t.test("malformed stored artifact returns generic failure", async () => {
      const r=await query({...base, recordingIds:[corrupt]}); assert.equal(r.status,500); assert.match(r.body.message,/validated local recording evidence/);
    });
  } finally {
    await rm(root, { recursive: true, force: true });
  }
});
