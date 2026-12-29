# Whole-video model lab (separate from production CamX2)
This is a research/benchmark harness, not a production provider or surveillance feature. Only the specified silent public scientific video is accepted by the offline runner. No user camera, identity, real people or private footage. Keep the actual raw model output separately from the human reference; do not present an overlapping span as verified semantics.

## Fixture and timing
Original NASA photojournal PIA24521: [source and attribution](https://science.nasa.gov/photojournal/perseverances-mastcam-z-video-of-ingenuitys-first-full-flight/), credit NASA/JPL-Caltech/ASU/MSSS. [Official MP4](https://assets.science.nasa.gov/content/dam/science/psd/photojournal/pia/pia24/pia24521/PIA24521.mp4). Original silent video 50.148789 s, SHA256 in JSON. This playback differs from physical 39.1-second flight. Reference intervals annotated manually from 1-second full-frame and half-second detail contact sheets before model requests. The crop is fixed, not tracking; verify all phases present.
```sh
curl --fail --location 'https://assets.science.nasa.gov/content/dam/science/psd/photojournal/pia/pia24/pia24521/PIA24521.mp4' -o source-nasa.mp4
ffmpeg -i source-nasa.mp4 -an -vf 'crop=400:400:440:300,scale=800:800:flags=lanczos' -fps_mode vfr -c:v libx264 -preset ultrafast -crf 23 -threads 2 -movflags +faststart nasa-50s-full-detail.mp4
```
Encoding versions may alter bytes; generate with the source-tested FFmpeg and verify SHA against `nasa-ground-truth.json`; the exact benchmark file is available from the experiment's archived proof. Reference events (playback s, uncertainty about ±1 s): preflight 0–15.5, climb 15.5–18, hover 18–37.75, descent 37.75–39.75, grounded afterward 39.75–50.033058.

## Exact requested model access tests
- [Marlin-2B model card](https://huggingface.co/NemoStation/Marlin-2B), pinned fd111fca4fc7897876fb0d7e9df22ca5ac8ab965. Apache-2.0, gated auto (original weights require user acceptance). HF metadata reports 5,443,733,054 B BF16 files; derives Qwen3.5-2B with specialized scene/event + span grounding. Card's benchmark claims are not our results. Convenience API caption/find parses timestamped output; timestamp-aware processing matters. Apple MLX branch is not Windows ARM64; no verified equivalent GGUF/CPU/NPU runtime here.
- [Requested Marlin Space](https://huggingface.co/spaces/HappyPablo/marlin-2b-video-understanding), exact 2880ff3c32d1251dab15b7daa2cdfd0a3a3fbbbc. Source references original NemoStation model, public health confirmed loaded, public documented API /analyze accepts local video uploaded explicitly. Anonymous upload 50.033s benchmark successful. Actual caption request failed at 21s because ZeroGPU asked 166s and only 90s remained; one separately preplanned temporal Find failed at 21s, 112s requested vs 90s. No caption/span returned, no quality/IoU score, no new token/login/quota workaround. Hosted GPU timing would include queue and network, not Snapdragon.
- [Mage-VL model card](https://huggingface.co/microsoft/Mage-VL), pinned d88b153285f1633a61b2f693c59c8576693af185. Apache-2.0, codec-aware importance and temporal context, plus gating; publisher claims >75% visual-token reduction / up to 3.5× on its own hardware, not our benchmark. Actual weight metadata: 4,741,793,792 params, 9,483,741,656 BF16 bytes, plus separate 1,073,494,728 B gate file. The exact [Microsoft demo](https://huggingface.co/spaces/microsoft/mage-vl-demo) at 43ba5f34fcd957abb2c97fc385a0c969edbd41d7 is running ZeroGPU on public server-selected example clips only; current source has noninteractive example video and all actions private, public API info empty. Cannot submit benchmark there. Official offline path uses CUDA demo, Transformers custom code, codec-video-prep for HEVC/H264. This cloud only has ~9.3 GiB available RAM, 8.9 GB free disk and no GPU/PyTorch, so unquantized model weights alone exceed usable capacity; no exact validated CPU/ARM64 quant runtime. Do not count advertised speedup as device data.

## Later authorized local GPU run
Obtain exact reviewed local originals under the developer's appropriate license/access terms; no download or credentials are handled by this script. Review custom source at exact pinned revisions, place snapshots on sufficient storage, isolate OS egress and run with compatible CUDA, PyTorch, Transformers, Accelerate and codec dependencies documented by model cards. For Mage traditional codec branch: `codec-video-prep`, OpenCV, FFmpeg/FFprobe. Use local model dir and official inference.py; this wrapper does not execute arbitrary remote repository instructions. Explicitly select one local clip; no generic directory walk, live camera, uploads, background service or automatic fallback.
```sh
python run_local.py mage --snapshot /path/to/reviewed/mage-snapshot --video nasa-50s-full-detail.mp4 --mode caption --output mage-caption.json --reviewed-code
python run_local.py marlin --snapshot /path/to/reviewed/marlin-snapshot --video nasa-50s-full-detail.mp4 --mode find --output marlin-find.json --reviewed-code
```
Weight checksum gate and clip checksum gate are exact; custom source review remains operator responsibility; HF offline environment is not an OS sandbox. CUDA runtime invocation isn't verified on this cloud; command harness is authored and parser/scorer tested only. No auto deployment.

Score only actual model results, mapped manually to reference phase IDs using reviewed raw predictions:
```json
{"status":"completed","events":[{"match":"hover","start_s":18,"end_s":37.75,"claim":"Example of schema only, NOT model output"}]}
```
```sh
python score.py nasa-ground-truth.json reviewed-predictions.json
python -m unittest test_score.py
```
Reports semantic recall separately from temporal recall at IoU 0.3/0.5, matched boundary error and unmatched/duplicate/invalid predictions. Do not map hallucinations to nearest timestamp. If a run fails or is blocked, use status quota_denied/error; no score is emitted. The five hand-reviewed phases are narrow one-clip observations, not general accuracy or evidence of causal reasoning.

## Actual local quantization follow-up (same 50-second clip)
Original experiment's data and prior source remain untouched. Public community GGUFs were verified by exact artifact SHA and tested only on cloud x86-64. No runtime claim on Snapdragon/Windows ARM64. Conversion source declaration is not independent numerical tensor parity proof.

### Marlin
- Public [SkyContact Marlin Q8](https://huggingface.co/SkyContact/Marlin-2B-GGUF), exact revision 651bb99605322d6ab865343631cb63e88bc73b41, 2,668,427,360 B SHA f4b749013e2047cdbace4cacea65fbe15dd5c8f29e91c1646a9c7effee461810 verified.
- Historical [SkyVision.cpp](https://github.com/SkYContact/SkyVision.cpp) 8e13ccc8238cb334265e1a333aba8a5e528fba1f, dated seconds before quant publication; ggml a05c9922613c6a2230dbb1d0de679519ecafb4f0. New HEAD relies on a missing `marlin.skills` bit and would wrongly dispatch older quant as generic Qwen3.5. CPU build passed after four missing standard header fixes; full patch and build proof archived. Only historical CPU/CUDA dispatch observed, no Vulkan/QNN support demonstrated.
- Official exact authorized tokenizer 19,989,325 bytes hash 06b9509352d2af50381ab2247e083b80d32d5c0aba91c272ca9ff729b6a0e523; user granted model access but separate authorized tokenizer download not completed, no token transfer. Public Qwen base tokenizer has another SHA and size, not substituted. **No local Marlin inference performed**, no answer/quality/latency score. Do not characterize compile or weight download as model inference. Legacy engine uniform sampled timing uses discrete MRoPE temporal steps, not explicit source seconds; temporal accuracy requires real test.
- `run_marlin_native.py` is an exact-build lab harness; it hashes the known fixture, tokenizer, weights AND compiled binary. Reproducing on another CPU/build requires independent binary verification and update of its expected hash, not blind overrides.

### Mage
- Public [Enochxyn base Mage-VL GGUF](https://huggingface.co/Enochxyn/Mage-VL-GGUF), exact revision 85637103b8778a2ed4ce9727121269f4c0d5ed27 declares PRIMARY=d88b153285f1633a61b2f693c59c8576693af185, the original Microsoft base, not Cowork. Q4_K_M backbone 2,716,065,280 B SHA186ae3e71af456c39a95abaaa9ead94344171d4b0b77c81c1aec199d051c2fdc; Q8 projector354,315,680 B SHA4469605229013ccdb7b899096a99d873f5e78e6591d38e2b526126b12a11cc7f, both verified.
- Genuine official llama.cpp b13792 (4ce0974e7 Linux x86_64), existing `llama-mtmd-cli`, 4 CPU threads, context8192, max256 output, temp0. Exact clip, 0.5fps (25 frames over entire clip), timestamp interval1000ms. Ordinary frame-sampling backend, NOT official codec-native preparation or streaming gate.
- Actual **default image-budget** test: hard timeout600.392s, process exit124, six visual chunks completed of25; no caption generated. Peak child RSS6,370,368 KiB (6.08 GiB); CPU2234.776s user+12.724s system. First visual encode76.707s. Default full video not practical on this CPU.
- Actual **requested64–128 visual tokens** retry: same video and sample rate, hard timeout360.244s exit124, four visual chunks complete of25; no caption. Peak child RSS6,360,416 KiB (6.07 GiB); CPU1309.63s user+15.909s system. Native CLI did not emit actual visual-token counts, so we cannot assert the requested image cap also took effect on video. No IoU/event accuracy score for either failed run. No third trial.

### Baselines measured on same clip
CamX2 evidence standalone 49/49 exact sampled PTS, first0,last49.983s; 67.4s end-to-end, 27–87ms queries. 0 object candidates and 0 semantic events; honest abstention, not motion recognition. LFM2.5 Q4 five independently chosen phase frames (5,16.5,25,38.5,45s) at 480px, previous context, max180 tokens: 4/5 valid JSON, wrong ground status at all three physical flight phase frames, malformed at postflight; summary repeated wrong ground. Approx185.16s captions+summary, 696MiB sampled peak process RSS. No generated time ranges. This is a sparse model comparison, not full event recall on arbitrary videos.

Native runner files preserve the exact lab scripts; copy them into a scratch directory alongside the known public clip and GGUFs. Mage runner expects existing verified llama binaries in sibling `camx2-gate-ai/llama/`; Marlin runner expects locally compiled historical engine under `skyvision-src/build-historical/`. No user data. Running requires exact checked model files and explicit local paths. Neither is integrated into production CamX2 or deployed.
