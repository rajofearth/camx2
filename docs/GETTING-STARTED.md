# Local setup and operation

CamX2 is a locally hosted video workflow: the existing live grid, monitor, recorded-video analysis, and query/chat interfaces. The consolidated repository preserves the v2 workflow and adds reproducible startup paths; it is not a public surveillance service.

## Run

Install Docker with Compose, then from this folder:
```bash
docker compose up --build -d
```
Open **http://localhost:3000**. Stop with `docker compose down` (keeps local analysis cache). `docker compose logs -f camx2` shows the application log. Set `CAMX2_PORT` in a local .env if 3000 is occupied.

The build checks the two original v2 model files (YOLO11n and RF-DETR Seg Nano) against their pinned source SHA-256, downloading them from the same public GitHub repository only when missing. If download is blocked, the UI starts with an explicit missing-model status; `CAMX2_FETCH_MODELS=0 docker compose build` skips downloads on purpose. Model weights have their own licenses. Existing source metadata is inconsistent (package.json MIT but committed LICENSE GPL-2.0 text); original notices are preserved, and no model redistribution rights are inferred. The container runs CPU by default, including Linux ARM64. No GPU acceleration or physical-device performance promises.

### Optional YOLO26n general object detector

The original YOLO11n and RF-DETR Seg Nano remain unchanged/default choices. The new YOLO26n candidate is opt-in:
```bash
CAMX2_FETCH_YOLO26=1 docker compose up --build -d
```
For non-Docker setup, `CAMX2_FETCH_YOLO26=1 node scripts/hydrate-models.mjs`. It checks the official [Ultralytics assets v8.4.0 release](https://github.com/ultralytics/assets/releases/tag/v8.4.0) artifact size and SHA-256. The health indicator identifies whether the optional model is verified; selecting it without a verified artifact returns an explicit error, never silently falls back. Select the previous model to revert. The model uses an exact fixed 640px input and NMS-free 300-row output with a separate letterbox decoder. Weights remain subject to [Ultralytics AGPL-3.0/Enterprise licensing](https://www.ultralytics.com/license); do not redistribute or assume compatibility with the repository's license. Cloud synthetic comparison is in [model comparison](MODERN-MODELS-2026.md); no physical Windows ARM64 speed or accuracy guarantee.

### What works without a separate model server
- UI, settings, local device discovery, explicitly selected camera/video sources, local ONNX detectors **when weights are present**.
- Generated silent four-second test pattern: download it on the home page and choose it using the existing local-video control. No real footage is bundled.
- Local file relay: put authorized recordings in `media/`, mount is read-only; use `/media/filename.mp4` in source settings. Paths outside the directory and network relay requests are denied by default.
- Browser camera access requires explicit user action; device discovery itself doesn't open streams. Monitoring starts stopped. Use only cameras and recordings you are authorized to use.

### Recommended low-overhead recorded evidence mode

For factual sampled observations and fast bounded queries without VLM narration or embedding models:

```bash
docker compose -f compose.yaml -f compose.evidence.yaml up --build -d
```

Use the existing Analysis and Query screens. The profile samples actual decoder timestamps, measures coarse colors and adjacent-sample pixel differences, and optionally reports tentative non-person generic YOLO26 candidates (not confirmed object counts or events). Queries cover only actual sampled frames; unsupported questions abstain. No identity, activity, or confirmed absence inference. Up to 300 samples, no claim of continuous coverage. Separate local cache; no extra LLM services. See [grounding tests and model decisions](GROUNDED-EVIDENCE-2026.md). The Compose configuration and native equivalent are tested; actual Docker engine launch remains unverified.

### Recorded analysis and chat without LM Studio (optional CPU local-AI overlay)

```bash
docker compose -f compose.yaml -f compose.local-ai.yaml up --build -d
```

Open **http://localhost:3000/analysis**. First build downloads 416,235,360 bytes (~397 MiB) of vision, projector and embedding weights, plus the normal detector assets and Linux container layers. No paid API, camera access, or separate desktop model app is required for recorded analysis/query. This overlay does not replace the older live watch or legacy verification LM Studio SDK paths. Recorded-analysis model settings are selected by the server; the browser's saved LM Studio settings remain intact.

- Vision/summary: LiquidAI LFM2.5-VL-450M Q4_K_M (229,313,568 B) + Q8_0 projector (102,815,168 B).
- Retrieval: Nomic Embed Text v1.5 Q4_K_M (84,106,624 B), actual 768D embeddings with document/query prefixes.
- Both native CPU services use checksum-pinned official llama.cpp b13792 (commit 4ce0974e7), with Linux amd64 and arm64 artifacts. The native Linux x64 pipeline has been tested, not ARM64 or a Docker daemon.
- Memory caps are 3 GiB vision and 1 GiB embeddings, not total system memory usage. A 16 GB host must budget Windows, Docker VM, and the app too. CPU thread count is four + two. Actual inference time varies.
- [LFM Open License v1.0](https://huggingface.co/LiquidAI/LFM2.5-VL-450M-GGUF/blob/1abed04b6fe71314d8c446a1371c03d7c332266d/LICENSE) includes a commercial revenue threshold; review model terms before distributing images or commercial use. See [Nomic model](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5-GGUF/tree/0188c9bf409793f810680a5a431e7b899c46104c) and [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b13792). No weights are redistributed in the source archive.
- Small-model outputs can be inaccurate even on ordinary images. This is a functional baseline, not an accuracy guarantee. The user's [custom fine-tune](https://huggingface.co/rajofearth/lfm-ucf-gguf) has experimental vision compatibility and requires 1.585 GB for Q4 plus F16 projector; it is not the default or verified here.
- The inference services are unexposed, non-root, memory-limited and on an internal network. Health checks gate app startup. Separate volume `camx2-local-ai-data` prevents reuse of old LM Studio embeddings.

To stop while retaining the local-AI cache:
```bash
docker compose -f compose.yaml -f compose.local-ai.yaml down
```

### Recorded analysis with existing LM Studio
The original frame-caption, query, embedding, and summary workflow expects LM Studio. This is the native LM Studio SDK (WebSocket, image preparation, structured responses and embeddings), not a generic OpenAI-compatible provider. A different container backend is not a drop-in replacement. Run your existing local LM Studio server and load the models selected in the app's model configuration. Docker's default URL is `http://host.docker.internal:1234`; local non-Docker development uses `http://127.0.0.1:1234`. The LM Studio host endpoint must be reachable from Docker, not exposed publicly. Change `LMSTUDIO_BASE_URL` before building if needed. For token-protected LM Studio set LM_API_TOKEN in your private .env (never commit it). The application does not secretly download or claim to run these LLMs. It will report provider errors when unavailable.

If LM Studio is already installed, use the existing downloaded models:
1. On your Windows ARM64 host, open the LM Studio Developer tab or run `lms ls` and `lms server start --port 1234`.
2. Identify the downloaded vision, summary/chat and embedding models. The original defaults are `lfm-ucf-400m`, `lfm-2.5-ucf-1.6b`, `google/gemma-4-e4b`, and `nomic-embed-text-v1.5`; these are identifiers, not guaranteed downloadable weights. Use `lms load --estimate-only <actual-model-key>` before loading on a 16 GB laptop. Exact weights, quantization and context determine RAM; no automatic multi-GB downloads are made.
3. In CamX2, open Settings → Model Configuration, set the endpoint to `http://host.docker.internal:1234`, click **Check Connection**, select the loaded models and save. If the container cannot reach the localhost-bound server, bind LM Studio only to an appropriate Docker-reachable host interface, enable token authentication and restrict the firewall to that interface. Do not expose its API to the public network. No CORS setting is needed for server-to-server requests.
4. Upload the included synthetic test clip first. Analyze/Query completes only when the configured vision, summary and embedding backend is actually available.

Primary docs: [LM Studio ARM64 Windows download](https://lmstudio.ai/download?arch=arm64&os=win32), [server configuration/authentication](https://lmstudio.ai/docs/cli/serve/server-start), [model memory estimates and identifiers](https://lmstudio.ai/docs/cli/local-models/load), [native SDK and REST capabilities](https://lmstudio.ai/docs/developer). The optional local-AI overlay above is separately selected; the original custom weights are not part of it.

## Local data and safety
- The Compose service publishes only to loopback, has no device mappings, runs non-root with dropped capabilities and a read-only root filesystem.
- Recorded analysis cache persists in the Docker volume `camx2-data`. Removing the volume removes that cache; ordinary shutdown preserves it. Raw verification debugging is disabled unless explicitly configured. New job records omit model API tokens from disk; reconfigure server token after a restart if required.
- Health: `GET /api/health` checks FFmpeg, FFprobe, writable storage and model-file presence. This does not imply an LM Studio connection.
- Not designed for public/LAN deployment; no multi-user authentication is added.

## Development and verification
```bash
pnpm install --frozen-lockfile --ignore-scripts
pnpm exec tsc --noEmit
pnpm test
pnpm build
node scripts/smoke-standalone.mjs
```
Local FFmpeg/FFprobe are required. `node --import tsx scripts/verify-local-extraction.ts` tests the real frame extraction on synthetic footage without LM Studio.
The standalone smoke uses the same server.js entrypoint plus static/public copies declared in the Dockerfile.
