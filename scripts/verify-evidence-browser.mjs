import assert from "node:assert/strict";
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");
const base = process.env.CAMX2_TEST_BASE;
const fixture = process.env.CAMX2_EVIDENCE_CHANGE_FIXTURE;
const out = process.env.CAMX2_TEST_EVIDENCE_DIR;
if (!base || !/^http:\/\/127\.0\.0\.1:\d+$/.test(base) || !fixture || !out)
  throw Error(
    "Explicit isolated loopback, synthetic fixture and evidence directory required",
  );
const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
try {
  const context = await browser.newContext({
    viewport: { width: 1366, height: 900 },
    acceptDownloads: true,
  });
  // No real camera/microphone or outside requests in this recorded-file test.
  await context.addInitScript(() => {
    if (navigator.mediaDevices) {
      navigator.mediaDevices.getUserMedia = async () => {
        throw Error("Hardware access prohibited in synthetic test");
      };
      navigator.mediaDevices.enumerateDevices = async () => [];
    }
  });
  await context.route("**/*", (route) => {
    const url = route.request().url();
    return url.startsWith(base + "/") ||
      url.startsWith("data:") ||
      url.startsWith("blob:")
      ? route.continue()
      : route.abort();
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(base + "/analysis", {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  await page.locator("input[type=file]").waitFor({ state: "attached" });
  await page.screenshot({ path: out + "/browser-idle.png" });
  assert.doesNotMatch(
    await page.locator("body").innerText(),
    /PERSON\s*94%|UNAUTHORIZED\s*88%|restricted door/i,
  );
  await page.locator("input[type=file]").setInputFiles(fixture);
  const start = Date.now();
  const sample = page.getByRole("button", {
    name: "Seek to sampled frame 00:01.067",
    exact: true,
  });
  await sample.waitFor({ timeout: 180000 });
  assert.equal(
    await page.getByRole("button", { name: /Seek to sampled frame/ }).count(),
    3,
  );
  assert.match(await page.locator("body").innerText(), /red 100%/);
  assert.match(await page.locator("body").innerText(), /blue 100%/);
  assert.doesNotMatch(
    await page.locator("body").innerText(),
    /PERSON\s*94%|UNAUTHORIZED\s*88%|restricted door/i,
  );
  await sample.click();
  await page.waitForFunction(
    () =>
      Array.from(document.querySelectorAll("video")).some(
        (v) => Math.abs(v.currentTime - 1.067) < 0.12,
      ),
    {},
    { timeout: 10000 },
  );
  console.log(
    "PASS actual upload, 3 exact PTS samples, red to blue, seek",
    Date.now() - start,
    "ms",
  );
  await page.screenshot({
    path: out + "/browser-analysis.png",
    fullPage: true,
  });
  await page
    .getByRole("link", { name: /Query observations/ })
    .last()
    .click();
  const input = page.getByPlaceholder(
    "Ask about sampled colors, changes, objects or times…",
  );
  await input.waitFor({ timeout: 20000 });
  await input.fill("Describe colors at 00:01.067");
  await input.press("Control+Enter");
  await page
    .getByText(/Observed 1 matching sampled frame/)
    .waitFor({ timeout: 30000 });
  assert.match(await page.locator("body").innerText(), /blue 100%/);
  await input.fill("What happened at 00:00.500?");
  await input.press("Control+Enter");
  await page
    .getByText(/No actual sampled frame is available/)
    .waitFor({ timeout: 30000 });
  await page.screenshot({ path: out + "/browser-query.png", fullPage: true });
  console.log(
    "PASS actual grounded browser query and unsampled time abstention",
  );
  await page.reload({ waitUntil: "domcontentloaded" });
  await input.waitFor({ timeout: 30000 });
  await page.waitForFunction(
    () =>
      !document.querySelector('input[placeholder^="Ask about sampled"]')
        .disabled,
    {},
    { timeout: 20000 },
  );
  await input.fill("Describe colors at 00:01.067");
  await input.press("Control+Enter");
  await page
    .getByText(/Observed 1 matching sampled frame/)
    .waitFor({ timeout: 30000 });
  console.log("PASS persisted analysis query after reload");
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
