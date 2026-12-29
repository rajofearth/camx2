# Recorded-analysis grounding gate (29 Dec 2026)

## Decision
A real detector is useful for hypotheses, but a language model cannot establish a verified event by narrating sampled frames. The previous actual local-AI gate completed a 1 s clip in 168.667 s, invented a pixelated moving figure and timestamp 00:00.500 although only 00:00 was sampled, then the query timed out at 180 s. Do not call that grounding or deploy for automated incident judgments.

The new opt-in **evidence mode** does not use a language or embedding model. Same recorded-video upload, job, artifacts and query APIs, with a distinct local cache namespace and Docker volume. It decodes actual source sample timestamps relative to the first decoded frame using FFmpeg setpts/select/showinfo, samples at least a second apart, preserves full frame aspect ratio up to 640 px, and caps at 300 samples. Evidence decoding accepts ordinary MOV/MP4, Matroska/WebM, AVI and MPEG-TS containers with local file/pipe protocols only (not uploaded playlists); probe 15 s, extraction 120 s timeout. Later footage may not be examined if the cap is reached; it is not continuous coverage. Coarse pixel observations are measured on a 32×32 RGB thumbnail: coarse color bins, mean luminance and percentage of pixels whose RGB mean absolute channel difference exceeds 20 from the preceding sample. These are not optical flow or subject tracking; illumination, camera movement, cuts and actual contents can all change pixels.

Optional checksum-pinned YOLO26n estimates generic non-person object candidates with model confidence >=0.5. Counts are boxes, not verified object counts; confidence is not an independently calibrated probability. No face/identity/plate, item association or incident detection is added. Model missing or failing leaves explicit detector-unavailable observations, not a fabricated negative. No paths, persons, events, actions or identity are inferred by the new query mode. Questions outside measured fields explicitly abstain; timestamp or time range gates only actual sampled frames. No generated answer text or semantic search pretending to know unsupported facts.

Run explicitly:
```sh
docker compose -f compose.yaml -f compose.evidence.yaml up --build -d
```
No VLM or embedding servers. The app remains loopback-only and uses prior read-only/cap-drop constraints. For native self-hosting, set CAMX2_EVIDENCE_MODE=1 and use the separately configured data root. Evidence profile wins over legacy runtime provider configuration; uploads cannot supply a model URL. Do not mix caches: video-analysis-evidence-v1 separate from video-analysis; preserve existing legacy VLM and LM Studio choices. Existing Docker daemon availability is a separate blocked gate; compose config is validated, actual container launch not asserted.

## Model alternatives: facts, not automatic upgrades
- [SmolVLM2-256M model card](https://huggingface.co/HuggingFaceTB/SmolVLM2-256M-Video-Instruct) Apache-2.0; actual video/image/text interface, model card reports 1.38 GB GPU VRAM for video and explicitly warns outputs may be inaccurate. [Official llama.cpp-team conversion](https://huggingface.co/ggml-org/SmolVLM2-256M-Video-Instruct-GGUF/tree/a48f519adb9e5a5f262e3a5004fb9a88fcfca54e): Q4_K_M 131,234,304 bytes SHA256 159de7db92a9f5817c05ed2527fc7ca223939e7cca06589051fc34d5dca1cffa; Q8 projector 103,771,616 bytes SHA256 05d5751132244a6ebd64cba9b34898c0d874b2cb78159d758e1d4da3aad91581. Both downloaded independently and verified. 235,005,920 B vs prior compact LFM2.5 332,128,736 B; fewer weight bytes does not mean lower vision-token cost. Actual matched local CPU test results will be recorded separately.
- [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B): Apache-2.0, multimodal 0.8B; intended prototyping/task-specific research. Card specifically warns thinking mode can loop. A candidate only after exact GGUF/projector, non-thinking template, sample-based timestamp validation and measured CPU test. Not integrated or evaluated here.
- [Qwen3-VL-2B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct) and [official GGUF](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF): Apache-2.0, video temporal positional and timestamp alignment advertised. Promising quality tier, not proof on user's device and not a substitute for sample-level timestamp gates. Profile actual memory and output in isolation before enabling; no model downloaded in this iteration.
- [LFM3-VL-2B](https://huggingface.co/LiquidAI/LFM3-VL-2B) 1.92B, 164M vision encoder, built-in frame timestamp metadata. Weight license has usage requirements. Prior actual Q4+Q8 1.303 GB load succeeded but first structured caption timed out 180 s, so no quality claim or forced rollout.
- [MiniCPM-V 4.5](https://huggingface.co/openbmb/MiniCPM-V-4_5) 8B, 3D resampler uses temporal ids. The model-weight licence differs from Apache code; commercial registration described in card. Too heavyweight for default 16 GB Snapdragon; optional on appropriately equipped host only, not tested.
- [ONNX Runtime QNN](https://onnxruntime.ai/docs/execution-providers/QNN-ExecutionProvider) supports Windows ARM64 Qualcomm NPU, but appropriate QDQ quantization/ops/provider build needed. The existing tested Linux ONNX graph runs CPU, not claimed NPU. [llama.cpp multimodal docs](https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md) describe separate projector and model-specific dynamic image-token controls, not universal acceleration.

No new weights are vendored or redistributed. Original detector license notices and prior docs remain in place.

## Fresh source test (actual real pipeline)
- Original generated 4s abstract pattern: 4/4 actual samples 0,1000,2000,3000 ms, 5.385 s whole job. Color observations, no above-threshold non-person candidate. Actual query 14–29 ms. No unsupported time or identity answer.
- Generated red→blue VFR clip: 3/3 samples at actual PTS 0,1067,2133 ms. Red100%, blue100%, blue100%. Changed percentages null,100%,0%. 5.793 s job; query 4–35 ms. These are fixture ground-truth checks, not general vision accuracy.
- Public OpenCV fruits sample (no people), local one-second derived clip: 1/1 in 5.295 s; 3 tentative orange boxes, max86.8% model confidence, query 10 ms. Source SHA256 9c031d80a1c52da5eca790db896baffec6a7e52bf786cdb7bbfca5c7f880e6a1, not redistributed. Box labels are not a validated accuracy estimate.
- Different earlier shared-host time observations (LFM 168.667 s analysis, query 180 s timeout versus these evidence jobs) are not a controlled speed comparison, but demonstrate removal of the generation bottleneck.

Recorded analysis UI no longer overlays mock person/unauthorized boxes, invented event rows, mock face track crops, fake camera/recording count or model metrics. Actual sampled observation rows only. Recorded preview preserves original colors and markers show actual sampled positions (neutral, not alerts); evidence-mode row buttons seek to that actual time. Export includes observations without local image paths. Legacy model descriptions are marked unverified.

Physical Windows ARM64, Docker engine, broader domain accuracy and live camera workflows remain unverified; no real person/camera video used.

## Matched real multimodal model trial
Same native llama-server b13792 x64 CPU, 4 threads, context8192, 128 new-token cap, temperature0, same structured prompts/images. Shared host, sequential model runs, not a controlled hardware benchmark; peak process resident memory sampled from /proc during test, not total system memory.

| Model | Weight bytes (text + projector) | Abstract image | Public fruit image | Ordered red/blue frames | Peak RSS sampled |
|---|---:|---|---|---|---:|
| SmolVLM2-256M Q4 + Q8 |235,005,920|172.7s invalid JSON|70.0s repetitive/truncated JSON|180s timeout|780 MiB|
| LFM2.5-VL-450M Q4 |332,128,736|4.8s valid JSON|11.3s valid JSON|2.9s correct order, valid JSON|677 MiB|
| LFM3-VL-2B Q4 + Q8 |~1.303 GB|prior first structured caption timeout 180s|not tested in matched run|not tested|not measured here|
| TimeLens2-2B (prior temporal trial) |not measured here|not matched|not matched|prior 4s clip 60.5s, missed one second|not measured here|

SmolVLM2 is smaller on disk but failed all three structured queries; do not switch to it automatically. LFM2.5 remains a faster optional descriptive captioner, not a factual event verifier. The earlier whole-job LFM hallucination and query timeout remain evidence against relying on its output as fact. Qwen3.5-0.8B and Qwen3-VL-2B are untested candidates; larger temporal/GPU models require a separate budgeted evaluation. No NPU speed claim.

A fresh final source rerun after limiting input containers measured 4-frame abstract job 9.907s, three-frame VFR job 6.394s, one-frame fruit job 3.116s; the exact PTS/colors, 3 tentative orange boxes, all bounded queries and uploaded playlist rejection passed. Variance reflects shared CPU and is not a fixed throughput promise.

## Built production gate
- TypeScript no emit and 18/18 actual unit/contract tests passed. Next standalone production build (29 Dec) passed, and the existing native runtime packaging script copied the installed ORT 1.23.2 Linux x64 binding/shlib.
- Actual HTTP uploaded synthetic VFR clip to built standalone server: with YOLO26, 5.437 s end-to-end and 23–72 ms query responses; with completely empty model directory, 3.110 s and 51–112 ms. Exact sampled timestamps/colors/differences passed both. Missing model was reported as unavailable and not absence. No unsupported timestamp, event or identity inference.
- Official Compose v5.6.0 config parser accepted one service, loopback host binding, read-only root, separate evidence data volume and YOLO26 build opt-in. Docker engine/socket absent; this is configuration and native-equivalent runtime, **not** actual Docker container execution.
- A real headless Chromium browser launch was attempted but the installed launcher points to a missing browser. Publisher Playwright browser download was unavailable (403/ECONNRESET). Accordingly no rendered visual/browser interaction pass or screenshot claim. `scripts/verify-evidence-browser.mjs` remains a runnable isolated test when a real Chromium executable exists; `scripts/verify-evidence-http.mjs` is the passed production HTTP test.
- Test scripts need explicit isolated loopback and synthetic fixture environment; preserve test source and logs. On a host with Chromium, set CHROMIUM_PATH and run the browser test against same standalone local instance. No camera or microphone permitted in it.
