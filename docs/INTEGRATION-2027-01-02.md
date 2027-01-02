# Default-branch consolidation · 2 January 2027

## Integration approach

The default branch is `master`, originally `1dd8397843b06464be8d01620c55255559e4f301`. The original public v2 is `c7bfd9f78b0aeec3ff094596fe579496342237f1`; both diverged from v1 `9b26efb666121aa535b15fdc0ba384bfd3e33ddd`. The original master's distinct post-v1 changes were README edits and GPL-2.0 license text. The latter remains byte-identical.

- `080f810`: first-parent master, second-parent V27 cumulative branch, exact v2-derived tree initially. Carries V2, local AI and multi-recording evidence plus cumulative V3–V27 research. No default experimental detector/head.
- `06dc5fc`: merges independent live-letterbox / grounded-evidence / modern-models branch. Preserves existing invalid-output recovery and isolated captions in both generative modes; separates deterministic evidence-mode path while keeping shared progress and failure reporting.
- `6f27f62`: merges independent temporal-model-lab branch, preserving native model experiments and long-video indexed retrieval. The lab branch had reverted its own older comparison preview; the separately tested comparison workspace remains integrated from the cumulative branch.
- Final follow-up repairs the benchmark harness for the merged return contract and media preview metadata listeners, which previously bound before the video element existed. The actual browser test reproduced failed seek with no duration loaded; the fixed build demonstrated seeking and persisted query behavior.

No branch deleted, no force push, no raw research media or new weights added; original pointer files retained. The newest V27 fit-only snapshot is included at its exact source SHA, and no held data was opened. Research reports and measured outputs remain in their original paths for reproducibility; the [lab index](../experiments/README.md) adds navigation without changing experimental claims.

## Verification on the isolated Linux x64 cloud

- Node 24.24.0, pnpm 11.25.0; locked dependencies installed, TypeScript no-emit passed; 34/34 unit and contract tests passed; Next 16.5.3 built 28 static/dynamic page outputs. Six dynamic filesystem tracing warnings remain; no build error.
- Standalone server smoke (same entrypoint as container): all eight primary routes returned 200, range relay returned 206, external file/network/origin guards returned 400/400/403. Models absent returned explicit 503; nonexistent LM Studio endpoint caused failed job and rejected chat rather than fabricated completion. No camera API calls or browser exceptions.
- Actual YOLO11n (10,635,437 bytes), RF-DETR Seg Nano (122,610,239 bytes), and optional YOLO26n (9,941,957 bytes) downloaded through existing pinned URLs and verified by SHA-256. Each actual synthetic-frame endpoint returned 200 with in-bounds geometry. Counts 0, 1 tentative box, 0 respectively; not a semantic accuracy test. Model files are not newly committed; existing LFS pointers and pinned download logic remain.
- Evidence HTTP smoke with no detector: three exact timestamps 0,1067,2133 ms, red/blue/blue, changes null/100/0; missing detector explicitly not absence. 2.233 s synthetic job, queries 28–44 ms.
- Evidence HTTP smoke with verified YOLO26: same three exact sampled timestamps, colors and changes; 2.545 s job, queries 15–31 ms. Unsupported event, identity and unsampled times abstain. Actual browser upload, three timestamps, seek at 1.067 s, query and persistence after reload passed. Browser fixture is an original synthetic recording.
- Multi-recording comparison: 8/8 actual HTTP regressions plus browser checkbox selection, both source-frame citations, missing coverage, unselected recording exclusion. Contract fixtures use synthetic seed observations, not model-produced footage.
- Authentic application screenshot: [evidence workspace](media/evidence-workspace.png), [query](media/query-workspace.png) and [abstention](media/query-abstention.png). Captured against the production build, generated test pattern and red/blue fixture. No real camera or private files accessed.
- Raw recordings / private checkpoints excluded. Existing public model files are LFS pointers; no new model binaries are included. Simple credential-pattern scan found no matches; this is not a complete security audit.

### Simulated loading-yard display fixture

To make the public product preview relevant to a fixed-camera workflow without exposing personal footage, a deterministic original synthetic scene was generated with Pillow/NumPy: five one-second frames with a simulated moving van, parked vehicles, warehouse and painted pavement. The exact original generator is [create-simulated-yard.py](../scripts/create-simulated-yard.py); no generated video or raw frames are committed. The synthetic label is part of the source imagery.

```sh
python -m pip install Pillow numpy
CAMX2_YARD_RENDER=/tmp/camx2-yard python scripts/create-simulated-yard.py
ffmpeg -framerate 1 -i /tmp/camx2-yard/yard-%02d.png -vf fps=8 -c:v libx264 -pix_fmt yuv420p -an /tmp/camx2-yard/simulated-loading-yard.mp4
```

Actual fresh production evidence job with verified YOLO26n sampled all five times from 0 to 4 s; browser sought 2.000 s and asked the timestamp-specific question. Returned gray 93.7%, green 4.7%, brightness 32.9%, pixel change 3.7% (cause unknown); no above-threshold non-person detection candidates, explicitly not an absence claim. The [workspace](media/yard-workspace.png) and [query](media/yard-query.png) are genuine application screenshots. This proves the data/run/seek/query flow on this controlled synthetic fixture, not vehicle recognition or CCTV localization accuracy. The prior test-pattern capture remains above for reproduction.

No actual Docker daemon, physical device, full generative provider or model quality gate was run in this consolidation pass. Existing reports remain evidence of their respective runs, not new tests of those models. No paid compute.

## README design references

- [Frigate](https://github.com/blakeblackshear/frigate) emphasizes what can run locally, constraints and real screenshots. Adapted its product-first navigation, not its assets or branding.
- [ONNX Runtime](https://github.com/microsoft/onnxruntime) separates getting started, resources and implementation/platform notes. Adapted layered documentation and short entry point.
- [Immich](https://github.com/immich-app/immich) places purpose and demo links ahead of technical detail. Adapted clear start paths and profile table. No copied design assets or code.

## Exact frozen public branch tips

Each tip below is an ancestor of the integrated candidate. The ongoing V27 training branch is unchanged and may advance independently; this is a snapshot, not a live sync.

| Branch | Commit |
| --- | --- |
| `cloud/adaptive-halting-v15` | `1a9914968d45481d5b72560de9afa211a0c528c0` |
| `cloud/adaptive-sampling-v5` | `2274e6bea3459806f26abcd494ee74b34ef0c392` |
| `cloud/atomic-preference-v8` | `04ecc4e7fc636701dc984519f173655e32d75120` |
| `cloud/cached-multiscale-v27` | `17c7746ce8fef81a00068e34cfcf87da50332230` |
| `cloud/cctv-action-v21` | `29a11d3c50105c9fd0b9d1685a1d360c5973dd43` |
| `cloud/cctv-corpus-v19` | `634117ca6dea355731cd99f230729a53a2e2a283` |
| `cloud/cctv-fit-diagnostic-v23` | `44c227f9968522bc84e1bc58882631d1b23ac871` |
| `cloud/cctv-motion-sequence-v24` | `ac94bacf8054c9e1df6b559bda7f124ccbd2cb97` |
| `cloud/cctv-physical-flow-v25` | `d02f8448606a88a46b8953ff00169bc8da15b706` |
| `cloud/cctv-region-v20` | `9afd48250d800aa65d53b1426a80687298cea8a6` |
| `cloud/cctv-scale-v22` | `d0285bd3bfe9ee6785d79b42a5e24558e617bfa3` |
| `cloud/crossfit-distilled-v13` | `9120f055bdcd49cd8baae2e7b0aa094db0e73ddd` |
| `cloud/diverse-source-v18` | `1b581f15382564ffe052b75b1e2dcb4b4482b42b` |
| `cloud/docker-v2` | `16757688bfa4148efc6bc134d2fb218bcfccfaeb` |
| `cloud/expanded-atomic-corpus-v8b` | `0ce8a61e6302ee6ada15382801f584f6b2179e0c` |
| `cloud/grounded-evidence` | `48fdf2a959df0d7cd3496b093fe3ff2a959ece29` |
| `cloud/habit-span-model-v9b` | `cc8a71527780d784dacef6f5a91cd54df189c865` |
| `cloud/lfm3-native-video-smoke` | `4d55e8dc36064b6bb87ae14e35a63de0e54d7af8` |
| `cloud/live-letterbox-fix` | `5e39807a5c6396e49bebb328dab672d74574ed4b` |
| `cloud/local-ai-v2` | `7ef4daafa381b4735c620a5f981a2876f618fb11` |
| `cloud/looped-latents-v14` | `af0b34ff98e5cc27ab22b1aeb66a7bba6bc3f254` |
| `cloud/modern-models` | `50ff23b98375cc362735e4b7c602be6a96c0cf2c` |
| `cloud/movinet-pooled-alignment-v7` | `a65fa2f37392624be68c8f74d5ead91c2b3ece1a` |
| `cloud/movinet-video-backbone-v6` | `204890b8f9c73577576589c882fab1febb731f3f` |
| `cloud/multiscale-localization-v9` | `ddb41ae83e5107026f519f49877f949a26ed349f` |
| `cloud/multivideo-evidence-v1` | `b91f5939ecf2e1838e088249bfc0032b6f4ef86d` |
| `cloud/native-arm64-sampling-smoke` | `d5433e3fb31f6c5bcf4ce6c9f861fc4fbbf7abad` |
| `cloud/native-representation-v16` | `95ed78389f51e467a6cc2a260458b2500b5f2d09` |
| `cloud/negative-aware-saliency-v11` | `f3dd234b0370c59d172b6455e092554b6ad89358` |
| `cloud/perception-corpus-v4` | `916142c3d449d870c5236d5adee91ac138a107f5` |
| `cloud/perception-dense-sampling-pilot` | `7705057b717f8e22997480d024a3a53343c67b80` |
| `cloud/scaled-action-corpus-v17` | `52f4183bd08de3a59a205fd95cf06401b23b465c` |
| `cloud/smolvlm-verifier-v10` | `423759b5f4b9b8c645d791c2f4d8963471db403d` |
| `cloud/spatial-action-map-v26` | `80f81ec277807ec388b21629e02292f6bf6fb17d` |
| `cloud/temporal-encoder-v4-starter` | `d94968d2e689e7ad69f942fc9df983db868a38a7` |
| `cloud/temporal-fusion-v3` | `6bea85f4940e73435972a59ba16306c0bde55ac3` |
| `cloud/temporal-model-lab` | `9256fd26bb3cb89210e641f134c8b34cca8d41e0` |
| `cloud/unified-causal-v12` | `8b985e9b9419382510e1f77c4668f11e4778a483` |
| `cloud/verified-window-cache-v11b` | `ea00cc25467f21b0f92cdb84ea53d082ca60feb2` |
| `master` | `1dd8397843b06464be8d01620c55255559e4f301` |
| `v1` | `9b26efb666121aa535b15fdc0ba384bfd3e33ddd` |
| `v2` | `c7bfd9f78b0aeec3ff094596fe579496342237f1` |
