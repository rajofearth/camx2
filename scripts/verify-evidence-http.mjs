import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
const base = process.env.CAMX2_TEST_BASE,
  fixture = process.env.CAMX2_EVIDENCE_CHANGE_FIXTURE;
if (!base || !/^http:\/\/127\.0\.0\.1:\d+$/.test(base) || !fixture)
  throw Error("Explicit local synthetic QA required");
const expectDetector = process.env.CAMX2_TEST_NO_DETECTOR !== "1";
const health = await (await fetch(base + "/api/health")).json();
assert.equal(health.ready, true);
assert.deepEqual(health.evidenceMode, {
  detector: expectDetector,
  generative: false,
});
const form = new FormData();
form.set(
  "video",
  new Blob([await readFile(fixture)], { type: "video/mp4" }),
  "red-blue-synthetic.mp4",
);
let t = Date.now(),
  r = await fetch(base + "/api/video-analysis/jobs", {
    method: "POST",
    body: form,
  });
assert.equal(r.status, 200);
let job = await r.json(),
  end = base + "/api/video-analysis/jobs/" + job.jobId;
while (!["completed", "error"].includes(job.status)) {
  if (Date.now() - t > 120000) throw Error("Job timeout");
  await new Promise((r) => setTimeout(r, 250));
  job = await (await fetch(end)).json();
}
assert.equal(job.status, "completed", job.error);
assert.equal(job.provider, "local-evidence");
const a = await (await fetch(end + "/artifacts")).json();
assert.deepEqual(
  a.frames.map((x) => x.timestampMs),
  [0, 1067, 2133],
);
assert.deepEqual(
  a.frames.map((x) => x.observation.colors[0].label),
  ["red", "blue", "blue"],
);
assert.deepEqual(
  a.frames.map((x) => x.observation.changedPixelPercent),
  [null, 100, 0],
);
assert.ok(
  a.frames.every(
    (x) =>
      x.observation.detector === (expectDetector ? "yolo26" : "unavailable"),
  ),
);
console.log(
  JSON.stringify({
    production: true,
    detector: expectDetector,
    jobMs: Date.now() - t,
    frames: a.frames.map((f) => ({
      timestampMs: f.timestampMs,
      observation: f.observation,
    })),
  }),
);
for (const [question, expected] of [
  ["Describe colors at 00:01.067", /blue 100%/],
  ["What happened at 00:00.500?", /No actual sampled frame/],
  ["Who was moving?", /Not inferable/],
  [
    "Show cat objects",
    expectDetector
      ? /No matching tentative detector candidate/
      : /unavailable/i,
  ],
]) {
  const started = Date.now(),
    resp = await fetch(end + "/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, messages: [] }),
    });
  assert.equal(resp.status, 200);
  const x = await resp.json();
  assert.equal(x.ok, true);
  console.log(
    JSON.stringify({ question, ms: Date.now() - started, answer: x.answer }),
  );
  assert.match(x.answer, expected);
}
console.log(
  "PASS production standalone HTTP exact evidence, abstention, detector state.",
);
