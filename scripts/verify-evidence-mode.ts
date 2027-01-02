import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { NextRequest } from "next/server";
import { POST as upload } from "../app/api/video-analysis/jobs/route";
import { GET as status } from "../app/api/video-analysis/jobs/[jobId]/route";
import { GET as artifacts } from "../app/api/video-analysis/jobs/[jobId]/artifacts/route";
import { POST as chat } from "../app/api/video-analysis/jobs/[jobId]/chat/route";
import type {
  VideoAnalysisArtifactsResponse,
  VideoAnalysisJob,
} from "../types/video-analysis";
const host = "http://127.0.0.1:3000";
const request = (
  path: string,
  init?: ConstructorParameters<typeof NextRequest>[1],
) => {
  const headers = new Headers(init?.headers);
  headers.set("host", "127.0.0.1:3000");
  return new NextRequest(host + path, { ...init, headers });
};
if (process.env.CAMX2_EVIDENCE_MODE !== "1" || !process.env.CAMX2_DATA_DIR)
  throw Error("Explicit evidence mode and isolated test dir required");
async function run(path: string) {
  const started = performance.now(),
    name = path.split("/").at(-1)!,
    f = new FormData();
  f.set("video", new Blob([await readFile(path)], { type: "video/mp4" }), name);
  // A bogus client model config must never select arbitrary/external model in this mode.
  f.set(
    "model_config",
    JSON.stringify({
      baseUrl: "http://127.0.0.1:1",
      frameAnalysisModelKey: "wrong",
    }),
  );
  const r = await upload(
    request("/api/video-analysis/jobs", { method: "POST", body: f }),
  );
  assert.equal(r.status, 200);
  let job = (await r.json()) as VideoAnalysisJob;
  assert.equal(job.provider, "local-evidence");
  const ctx = { params: Promise.resolve({ jobId: job.jobId }) };
  const endpoint = "/api/video-analysis/jobs/" + job.jobId;
  while (!["completed", "error"].includes(job.status)) {
    if (performance.now() - started > 180000)
      throw Error("Evidence job timed out");
    await new Promise((ok) => setTimeout(ok, 250));
    const s = await status(request(endpoint), ctx);
    assert.equal(s.status, 200);
    job = await s.json();
  }
  const ms = Math.round(performance.now() - started);
  assert.equal(job.status, "completed", job.error);
  const ar = await artifacts(request(endpoint + "/artifacts"), ctx);
  assert.equal(ar.status, 200);
  const a = (await ar.json()) as VideoAnalysisArtifactsResponse;
  assert.equal(a.frames.length, job.progress.totalFrames);
  assert.ok(
    a.frames.every(
      (f) =>
        !!f.observation &&
        f.events.length === 0 &&
        !f.visibleObjects.some((x) => /person/i.test(x)),
    ),
  );
  assert.equal(a.timeline.length, a.frames.length);
  assert.ok(
    a.timeline.every(
      (t) => t.startTimestampMs === t.endTimestampMs && t.events.length === 0,
    ),
  );
  console.log(
    JSON.stringify({
      test: "actual recorded job",
      name,
      ms,
      provider: job.provider,
      progress: job.progress,
      frames: a.frames.map((f) => ({
        timestampMs: f.timestampMs,
        observation: f.observation,
        latencyMs: f.latencyMs,
      })),
      summary: a.summary,
    }),
  );
  async function ask(
    question: string,
    timeRange?: { start: string; end: string },
  ) {
    const t = performance.now(),
      res = await chat(
        request(endpoint + "/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, timeRange, messages: [] }),
        }),
        ctx,
      );
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.equal(data.ok, true);
    console.log(
      JSON.stringify({
        test: "actual query",
        name,
        question,
        timeRange,
        ms: Math.round(performance.now() - t),
        answer: data.answer,
      }),
    );
    return String(data.answer);
  }
  return { a, ask, job };
}
async function main() {
  const base = await run("public/demo/test-pattern.mp4");
  assert.equal(base.a.frames.length, 4);
  assert.ok(base.a.frames.every((f) => f.observation!.detector === "yolo26"));
  assert.match(await base.ask("Describe the colored pattern"), /Coarse colors/);
  assert.match(await base.ask("Who is moving?"), /Not inferable/);
  assert.match(
    await base.ask("Colors at 00:00.500?"),
    /No actual sampled frame/,
  );
  const change = await run(process.env.CAMX2_EVIDENCE_CHANGE_FIXTURE!);
  assert.deepEqual(
    change.a.frames.map((f) => f.timestampMs),
    [0, 1067, 2133],
  );
  assert.deepEqual(
    change.a.frames.map((f) => f.observation!.colors[0].label),
    ["red", "blue", "blue"],
  );
  assert.equal(change.a.frames[0].observation!.changedPixelPercent, null);
  assert.equal(change.a.frames[1].observation!.changedPixelPercent, 100);
  assert.equal(change.a.frames[2].observation!.changedPixelPercent, 0);
  assert.match(await change.ask("Describe colors at 00:01.067"), /blue 100%/);
  assert.match(
    await change.ask("What changed?", { start: "00:00.900", end: "00:01.500" }),
    /100% of thumbnail pixels/,
  );
  assert.match(
    await change.ask("What happened at 00:00.500?"),
    /No actual sampled frame/,
  );
  if (process.env.CAMX2_EVIDENCE_FRUIT_FIXTURE) {
    const real = await run(process.env.CAMX2_EVIDENCE_FRUIT_FIXTURE);
    assert.ok(
      real.a.frames.some((f) =>
        f.observation!.candidates.some((x) => x.label === "orange"),
      ),
    );
    assert.match(
      await real.ask("Show orange objects"),
      /Tentative detector candidates/,
    );
  }
  // An uploaded playlist must be rejected by the ordinary-container decoder whitelist.
  const bad = new FormData();
  bad.set(
    "video",
    new Blob(
      [
        "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nfile:///nonexistent-synthetic-only.ts\n#EXT-X-ENDLIST\n",
      ],
      { type: "video/mp4" },
    ),
    "synthetic-playlist.mp4",
  );
  const uploaded = await upload(
    request("/api/video-analysis/jobs", { method: "POST", body: bad }),
  );
  assert.equal(uploaded.status, 200);
  let rejected = (await uploaded.json()) as VideoAnalysisJob;
  const ctx = { params: Promise.resolve({ jobId: rejected.jobId }) },
    until = Date.now() + 20_000;
  while (
    !["completed", "error"].includes(rejected.status) &&
    Date.now() < until
  ) {
    await new Promise((ok) => setTimeout(ok, 100));
    rejected = await (
      await status(request("/api/video-analysis/jobs/" + rejected.jobId), ctx)
    ).json();
  }
  assert.equal(rejected.status, "error");
  console.log(
    JSON.stringify({
      test: "playlist denied",
      status: rejected.status,
      error: rejected.error,
    }),
  );
  console.log(
    "PASS real local evidence analysis, exact sampled timestamps, bounded query, positive generic detection and playlist denial.",
  );
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
