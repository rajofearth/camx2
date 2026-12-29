# Reproduce the public live-detector geometry experiment

The CamX2 live worker must preserve camera aspect ratio. This change only updates YOLO11 preprocessing to the same aspect-preserving letterbox as YOLO26, then restores boxes to source coordinates after existing class-aware NMS. It doesn't change weights, thresholds, labels, RF-DETR, live scheduling, video-analysis logic, or public licensing. No model download or camera access is performed by the experiment script.

## Actual observed evidence

On a shared EPYC 7763 x64 cloud machine (not Snapdragon), four warmups, ONNX Runtime 1.23.2 CPU 2 intra/1 inter threads, batch1, original model hashes pinned in script, common confidence ≥0.5. In the 30.96s dog clip, 309 eligible frames offered at 10 FPS, latest-frame-only and one in flight. Predecoded JPEG input; preprocessing + inference + existing postprocess + serialized response timed, video decode/camera/transport/UI excluded. Fixed quality samples separately drawn at 1 second; hand count before model evaluation, no mAP or IoU claim.

| Detector | Actual FPS | P95 source age | Exact dog count / 31 samples | Any dog detected / 31 |
|---|---:|---:|---:|---:|
| YOLO11 existing stretch | 1.32 | 1940ms | 0 | 0 |
| YOLO11 aspect-corrected | 3.26 | 624ms | 6 | 8 |
| YOLO26 | 0.86 | 1908ms | 3 | 8 |
| RF-DETR Seg Nano | 1.01 | 1838ms | 18 | 25 |
| YOLOX Nano (offline experimental adapter, not integrated) | 5.98 | 517ms | 6 | 17 |

Timing varied sharply between runs on shared CPU; speed change cannot be attributed to geometry and is not Snapdragon performance. The quality improvement uses the same exact model and frames. After integrating the correction in production source, a separate 31-frame native ONNX run reproduced all earlier corrected detection lists exactly, including source-coordinate boxes and confidence values. YOLO11 still has poor accuracy on this difficult overlapping-poodle footage.

Second 39.2-second real ferry clip, 39 fixed one-second samples, no paced performance claims: exact one-boat count RF-DETR 39/39; YOLO11 corrected 26/39 and boat present 39/39; YOLO26 32/39 exact/present; offline YOLOX 28/39 exact, 39/39 boat present. Other models risk false positives on the pier/lighthouse. Retain existing default; do not switch architecture from a small test. YOLOX adapter was a separate experiment, not included in CamX2 production. Check exact model/license before any distribution.

## Public sources, not distributed in repository

* [Two poodles playing.ogv](https://commons.wikimedia.org/wiki/File:Two_poodles_playing.ogv), Living in Monrovia (A W), [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/), original SHA256 `415f4b733b12b7976365a4dc8a747b55af054a145a85440b670c667b113d6606`; duration 30.964267s. Hand-labeled visible dog counts 2 at t=0..29 and 1 at t=30. Partial/overlap around t0,2,5,7,8,10,11,25–28.
* [M/T Mljet enters Trpanj](https://commons.wikimedia.org/wiki/File:MT_Mljet_ulazi_u_Trpanj_115053.webm), Quahadi, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), original SHA1 `12d8fdc3f66869a4916484e33f605cc717a81b0e`; duration 39.2s. One dominant ferry per sample at t0..38, camera clips vessel near 4–5,19,32 seconds. None of these video files or derived images are tracked here.

Download the original files only if you intend to run the benchmark. Preserve attribution and license on any derivative. Extract mute JPEG frames locally into a directory outside the repository:

```sh
mkdir -p /tmp/camx2-dogs /tmp/camx2-ferry
ffmpeg -threads 2 -i /path/to/Two_poodles_playing.ogv -an -vf 'fps=10,scale=640:-2' -q:v 3 /tmp/camx2-dogs/%04d.jpg
ffmpeg -threads 2 -i /path/to/MT_Mljet_ulazi_u_Trpanj_115053.webm -an -vf 'fps=1,scale=640:-2' -q:v 3 /tmp/camx2-ferry/%04d.jpg
```

From CamX2 repo with existing dependencies and exact verified local weights in `CAMX2_MODEL_DIR` (defaults `public/models`), run the supplied script. No model files included, and a wrong/missing hash fails immediately. Output file must not already exist. Run sequentially on idle machine:

```sh
node --import tsx experiments/live-detector/replay.ts yolo-stretch /tmp/camx2-dogs 10 30.9 10 /tmp/yolo-stretch.json
node --import tsx experiments/live-detector/replay.ts yolo /tmp/camx2-dogs 10 30.9 10 /tmp/yolo-letterbox.json
node --import tsx experiments/live-detector/replay.ts yolo26 /tmp/camx2-dogs 10 30.9 10 /tmp/yolo26.json
node --import tsx experiments/live-detector/replay.ts rfdetr /tmp/camx2-dogs 10 30.9 10 /tmp/rfdetr.json
node --import tsx experiments/live-detector/replay.ts yolo /tmp/camx2-ferry 1 39.2 1 /tmp/yolo-ferry.json fixed
```

`fixed` runs only fixed-frame quality samples. In JSON, `fixed[*].detections` carries source-coordinate boxes, class/name and confidence; `live` shows actual completion count, age, skipped eligible frames and sampled process RSS. Evaluate dog and boat counts against the public clip's manual labels. The script only uses local files; do not supply private recordings unless you have appropriate authority. No public surveillance workflow or changes to camera access are introduced.
