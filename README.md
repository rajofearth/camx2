# CamX2

**Local video intelligence. Go from footage to evidence, without sending every frame to a cloud API.**

CamX2 combines a live camera workspace with recorded-video analysis and timestamped evidence retrieval. It is built around a simple distinction: finding a candidate is not the same as proving an event.

[Quick start](#quick-start) · [How it works](#how-it-works) · [Research and results](#research-and-results) · [Full setup guide](docs/GETTING-STARTED.md)

![Actual CamX2 recording analysis: real motorway footage at 16 seconds, complete evidence pipeline with 25 decoded samples, and tentative truck and car detector candidates](docs/media/road-workspace.png)

*Real footage, real analysis. CamX2 sampled a 24.5-second motorway recording at 25 exact timestamps. At 00:16, YOLO26n returned two truck boxes and two car boxes, not verified vehicle counts. Video: [Kathinka Engels / Sounds of Changes](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), resized and muted; [source and reproduction](docs/REAL-FOOTAGE-DEMO.md).*

## One workspace, two workflows

| Live streams | Recorded footage |
| :--- | :--- |
| Explicitly select a local camera or video, run ONNX detections, and view bounding boxes or supported segmentation masks. | Upload an authorized recording, cache sampled frame observations, and ask questions about the available footage. |
| Start monitoring in the grid or the consolidated operations view. | Seek sampled timestamps; compare previously analyzed recordings with source-frame citations. |

**Keep the original model workflow.** The default v2 path remains the local LM Studio provider with the original YOLO11n and RF-DETR Seg Nano detectors. Optional local CPU inference and deterministic evidence profiles are independently selectable; the temporal research models are not deployed in the application.

## Quick start

Requires Docker with Compose; the image includes Node.js 24 and FFmpeg. Localhost only.

```sh
git clone https://github.com/rajofearth/camx2.git
cd camx2
docker compose up --build -d
```

Open **http://localhost:3000**. The home page includes a generated, silent [test clip](public/demo/test-pattern.mp4) that you can use without accessing a real camera. For standard recorded-video captions and chat, configure a running local LM Studio instance in Model Configuration.

Choose a separate profile if you don't want to run LM Studio:

| Profile | Command | What it does |
| --- | --- | --- |
| Original v2 | `docker compose up --build -d` | Live ONNX detectors, local LM Studio caption/query workflow |
| Local AI | `docker compose -f compose.yaml -f compose.local-ai.yaml up --build -d` | Optional CPU vision + embedding services; ~397 MiB extra weights |
| Recorded evidence | `docker compose -f compose.yaml -f compose.evidence.yaml up --build -d` | Actual sampled PTS, color/brightness/change measurements, bounded queries; no LLM |

The runtime can start without detector weights and reports that state explicitly. First builds may download checksum-pinned weights; model licenses apply separately. Native development, model setup, environment variables, data persistence and stop commands are in the [setup guide](docs/GETTING-STARTED.md). Docker configuration and the standalone equivalent have been tested; an actual Docker-engine launch is not claimed.

## How it works

```mermaid
flowchart LR
    A[Authorized local stream] --> B[ONNX detector]
    B --> C[Live grid / monitor]
    D[Recorded video] --> E[FFmpeg frame sampling]
    E --> F[Local analysis provider]
    F --> G[(Cached observations)]
    G --> H[Timeline and query]
    G --> I[Compare recordings]
    I --> J[Source-frame citations]
    G -. opt-in experiments .-> K[Temporal research lab]
```

- **Live:** selectable original-detector sessions, source-coordinate geometry, CPU fallback and explicit startup. The optional YOLO26n profile is separately verified and does not change the default.
- **Recorded:** isolated frame captions, bounded structured-output recovery, and visible partial coverage instead of inventing missing observations.
- **Evidence:** deterministic source-timestamp sampling and coarse pixel measures; cap 300 samples. Unsupported questions abstain. It is not continuous action tracking.
- **Compare recordings (preview):** bounded retrieval across selected cached recordings; links open the corresponding analyzed PNG frame. Model descriptions remain candidate observations.
- **Local-first:** loopback-only Compose deployment, read-only recording relay, separate cache volumes and no raw verification debugging by default. Use only sources you are authorized to access.

Routes: `/` live grid · `/monitor` operations overview · `/analysis` recorded upload · `/analysis/query` query · `/chat` recording comparison · `/settings` configuration.

[Grounded evidence implementation and tests](docs/GROUNDED-EVIDENCE-2026.md) · [Multiple-recording workspace](docs/multi-recording-evidence.md) · [Model and detector choices](docs/MODERN-MODELS-2026.md)

## Verified application behavior

The consolidated standalone build passed **34/34** unit and contract tests, all eight main HTTP routes, and actual browser checks with camera access disabled. With checksum-verified model files, the original YOLO11n / RF-DETR and optional YOLO26n returned real inference responses. The optional evidence profile analyzed **24.5 s of real fixed-view traffic footage in 12.45 s** on the shared Linux x64 CPU, including extraction and analysis of 25 exact timestamps. The browser sought to 00:16, retrieved actual truck and car detector candidates, and declined to infer what happened at unsampled 00:16.500. This is a single real-video pipeline run, not a CCTV benchmark or verified event accuracy.

[Inspect the actual vehicle query and unsampled-time abstention](docs/media/road-query.png) · [Real footage source and test details](docs/REAL-FOOTAGE-DEMO.md) · [Integration report and exact branch provenance](docs/INTEGRATION-2027-01-02.md)

## Research and results

The research program targets accurate activity localization in fixed-camera footage on modest hardware. It separates decoding and feature extraction from retrieval, then evaluates motion, spatial action maps, temporal heads, shared latent loops and multi-scale sequence context.

| Measured result | What it demonstrates |
| :--- | :--- |
| **3.26 s** to decode, resize and run streaming MoViNet on a 32.1 s source (Windows ARM64 CPU, two threads) | Bounded native visual inference; excludes indexing and query. [Native measurements](experiments/temporal-gate/MOVINET_NATIVE_ARM64.md) |
| **63.79 s** cold ingest, **35.3 ms** median cached query on a 618.12 s licensed video (x64 CPU, four threads) | Experimental candidate retrieval rather than confirmed event localization. [Long-video report](experiments/long-video-index/README.md) |
| **96/96** fit clips, **108,034** real sampled timestamps (V27, 2 Jan 2027) | Full original fit cohort completed; 20 held clips remain sealed. No independent recognition result or product promotion. [Pinned full-fit report](https://github.com/rajofearth/camx2/blob/5e3fb5b64d59f3e2a89d32cb29b7953bf5fffacf/experiments/temporal-gate/v27/RESULT_96_FIT.md) |
| **20** previously studied fit clips (V28: 12 training, 8 calibration) | Matched MoViNet representation ablation: AP50 .106→.136, AP70 .027→.025; grouped AP50 confidence interval includes zero. Fit-only exploratory evidence, not independent validation. [Pinned matched report](https://github.com/rajofearth/camx2/blob/d517806d7f54a63af4084e89818b4e6a573756df/experiments/temporal-gate/v27/RESULT_V28_MATCHED.md) |

These measurements refer to separate experiments, not an end-to-end speed comparison. Project reports retain the actual test conditions, unsuccessful baselines, source provenance and reproduction instructions. In V26, the spatial action model reached **0/8** held query spans at IoU ≥ 0.5; this failure is why V27 and V28 remain research candidates rather than automatic upgrades.

[Explore the temporal research lab and pinned updates (V1–V28)](experiments/README.md) · [Read the native runtime experiments](experiments/temporal-models/README.md)

## Develop and verify

Node.js 24, pnpm 11.25.0 and system FFmpeg/FFprobe.

```sh
pnpm install --frozen-lockfile --ignore-scripts
CAMX2_FETCH_MODELS=1 node scripts/hydrate-models.mjs
pnpm exec tsc --noEmit
pnpm test
pnpm build
node scripts/smoke-standalone.mjs
```

Run `pnpm dev` for the editable local app. The full setup guide describes optional providers, model downloads, and environment configuration. No raw research footage or new model weights are included.

### Scope and licensing

CamX2 is a local prototype, not an incident-certification system or a public surveillance service. Model outputs can be wrong; missing samples are unknown and candidate descriptions are not proof. Live monitoring requires explicit source selection. No public multi-user deployment is configured.

The repository preserves its committed [GPL-2.0 license text](LICENSE); existing package metadata says MIT, an inconsistency requiring owner clarification. Original notices are retained. Model and dataset terms are described in their own source documentation and are not granted by the repository's license.
