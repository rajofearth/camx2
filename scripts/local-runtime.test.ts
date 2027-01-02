import assert from "node:assert/strict";
import test from "node:test";
import { mkdtemp, writeFile, symlink, rm, mkdir } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { resolveAccessibleCameraSource } from "../app/lib/camera-stream-server";
import { modelAvailable } from "../app/lib/local-runtime";
import { jobDir } from "../lib/video-analysis/storage/paths";

test("camera relay only opens real video files under its media root", async () => {
  const root = await mkdtemp(join(tmpdir(),"camx2-test-"));
  try {
    const media = join(root,"media"); await mkdir(media);
    await writeFile(join(media,"clip.mp4"),"synthetic test");
    await writeFile(join(root,"outside.mp4"),"synthetic test");
    await symlink(join(root,"outside.mp4"),join(media,"escape.mp4"));
    process.env.CAMX2_MEDIA_ROOT = media;
    process.env.CAMX2_ENABLE_NETWORK_RELAY = "0";
    assert.equal((await resolveAccessibleCameraSource(join(media,"clip.mp4"))).kind,"file");
    await assert.rejects(resolveAccessibleCameraSource(join(root,"outside.mp4")));
    await assert.rejects(resolveAccessibleCameraSource(join(media,"escape.mp4")));
    await assert.rejects(resolveAccessibleCameraSource("rtsp://example.invalid/a"));
    await assert.rejects(resolveAccessibleCameraSource("http://example.invalid/a.mp4"));
  } finally { await rm(root,{recursive:true,force:true}); }
});
test("model readiness rejects pointers and missing files", async () => {
  const root = await mkdtemp(join(tmpdir(),"camx2-model-test-"));
  try {
    process.env.CAMX2_MODEL_DIR = root;
    await writeFile(join(root,"pointer.onnx"),"version https://git-lfs.github.com/spec/v1");
    assert.equal(await modelAvailable("pointer.onnx"),false);
    assert.equal(await modelAvailable("absent.onnx"),false);
  } finally { await rm(root,{recursive:true,force:true}); }
});
test("video cache cannot traverse outside the job root", () => {
  assert.throws(() => jobDir("../escape"), /Invalid video fingerprint/);
  assert.throws(() => jobDir("not-a-fingerprint"));
  assert.ok(jobDir("a".repeat(64)).endsWith("a".repeat(64)));
});

test("local API guards origin and large request before parsing", async () => {
  const { guardLocalRequest } = await import("../app/lib/local-api");
  const url="http://localhost:3000/api/health";
  assert.equal(guardLocalRequest(new Request(url,{headers:{host:"localhost:3000",origin:"http://localhost:3000"}})),null);
  assert.equal(guardLocalRequest(new Request(url,{headers:{host:"evil.invalid",origin:"http://evil.invalid"}}))?.status,403);
  assert.equal(guardLocalRequest(new Request(url,{headers:{host:"localhost:3000",origin:"https://evil.invalid"}}))?.status,403);
  assert.equal(guardLocalRequest(new Request(url,{headers:{host:"localhost:3000","content-length":String(131*1024*1024)}}))?.status,413);
});
