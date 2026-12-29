# CamX2 v2 — local Docker build

CamX2 is a locally hosted video workflow: the existing live grid, monitor, recorded-video analysis, and query/chat interfaces. This branch preserves the v2 code and adds a reproducible startup path; it is not a public surveillance service.

## Run

Install Docker with Compose, then from this folder:
```bash
docker compose up --build -d
```
Open **http://localhost:3000**. Stop with `docker compose down` (keeps local analysis cache). `docker compose logs -f camx2` shows the application log. Set `CAMX2_PORT` in a local .env if 3000 is occupied.

The build checks the two original v2 model files (YOLO11n and RF-DETR Seg Nano) against their pinned source SHA-256, downloading them from the same public GitHub repository only when missing. If download is blocked, the UI starts with an explicit missing-model status; `CAMX2_FETCH_MODELS=0 docker compose build` skips downloads on purpose. Models are not redistributable by virtue of this source repository's MIT license; check the original model licenses before distribution. The container runs CPU by default, including Linux ARM64. No GPU acceleration or physical-device performance promises.

### What works without a separate model server
- UI, settings, local device discovery, explicitly selected camera/video sources, local ONNX detectors **when weights are present**.
- Generated silent four-second test pattern: download it on the home page and choose it using the existing local-video control. No real footage is bundled.
- Local file relay: put authorized recordings in `media/`, mount is read-only; use `/media/filename.mp4` in source settings. Paths outside the directory and network relay requests are denied by default.
- Browser camera access requires explicit user action; device discovery itself doesn't open streams. Monitoring starts stopped. Use only cameras and recordings you are authorized to use.

### Recorded analysis and chat need LM Studio
The original frame-caption, query, embedding, and summary workflow expects LM Studio. This is the native LM Studio SDK (WebSocket, image preparation, structured responses and embeddings), not a generic OpenAI-compatible provider. A different container backend is not a drop-in replacement. Run your existing local LM Studio server and load the models selected in the app's model configuration. Docker's default URL is `http://host.docker.internal:1234`; local non-Docker development uses `http://127.0.0.1:1234`. The LM Studio host endpoint must be reachable from Docker, not exposed publicly. Change `LMSTUDIO_BASE_URL` before building if needed. For token-protected LM Studio set LM_API_TOKEN in your private .env (never commit it). The application does not secretly download or claim to run these LLMs. It will report provider errors when unavailable.

If LM Studio is already installed, use the existing downloaded models:
1. On your Windows ARM64 host, open the LM Studio Developer tab or run `lms ls` and `lms server start --port 1234`.
2. Identify the downloaded vision, summary/chat and embedding models. The original defaults are `lfm-ucf-400m`, `lfm-2.5-ucf-1.6b`, `google/gemma-4-e4b`, and `nomic-embed-text-v1.5`; these are identifiers, not guaranteed downloadable weights. Use `lms load --estimate-only <actual-model-key>` before loading on a 16 GB laptop. Exact weights, quantization and context determine RAM; no automatic multi-GB downloads are made.
3. In CamX2, open Settings → Model Configuration, set the endpoint to `http://host.docker.internal:1234`, click **Check Connection**, select the loaded models and save. If the container cannot reach the localhost-bound server, bind LM Studio only to an appropriate Docker-reachable host interface, enable token authentication and restrict the firewall to that interface. Do not expose its API to the public network. No CORS setting is needed for server-to-server requests.
4. Upload the included synthetic test clip first. Analyze/Query completes only when the configured vision, summary and embedding backend is actually available.

Primary docs: [LM Studio ARM64 Windows download](https://lmstudio.ai/download?arch=arm64&os=win32), [server configuration/authentication](https://lmstudio.ai/docs/cli/serve/server-start), [model memory estimates and identifiers](https://lmstudio.ai/docs/cli/local-models/load), [native SDK and REST capabilities](https://lmstudio.ai/docs/developer). An optional fully bundled VLM is intentionally not preselected: the original user-specific model weights are not available in this repository, and there is no verified Docker runtime/model on this cloud host.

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
