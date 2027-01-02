# CamX2 temporal gate — opt-in experiment, not a production model

Two independently evaluated trainable temporal heads over a frozen, quantized CLIP image/text encoder. These **do not verify presence, absence, counts, event identity or exact event boundaries**. They are research candidate generators. No app route automatically calls these models; using `query.py --experimental --variant ...` is required. Do not promote unless a stronger independent semantic evaluation clears the quality gate.

## Measured results

CPU-only (shared x64 cloud, 2 ONNX encoder threads, no paid API), actual 1-second source-PTS samples, batch 8. Downloads excluded. Indices and raw footage are not distributed. The two held-out test sets are independent of their respective training set by original source SHA; V1's revealed test videos are explicitly moved into V2 development, never counted as V2 holdout.

| Head | Train source videos | Held-out source videos | Holdout positive query hits (IoU ≥ .30) | Absent queries with any candidate | Mean best event IoU | Train time |
|---|---:|---:|---:|---:|---:|---:|
| V1: 9 trained coefficients, cosine + short temporal statistics | 2 | 2 | 3/5 | 0/6 | .2946 | .015s |
| V1 train-only tuned cosine threshold | 2 | 2 | 3/5 | 0/6 | .2940 | — |
| V2: separate learned query gate and relative segment head | 4 | 2 (new) | 4/7 | 0/6 | .3302 | .109s |
| V2 train-only tuned cosine threshold | 4 | 2 (new) | 5/7 | 0/6 | .3384 | — |

These results reject both heads as defaults: frame-level CLIP often scores an entire clip highly for action queries. V2 loses to the baseline on this holdout. Zero candidate returns on twelve distinct absent queries **does not establish general calibration or proof of absence**. The tiny trained heads are not foundation model finetuning and are not comparable to large video-language models. Train procedure, parameters, exact annotations and full per-query results are retained for reproducibility. `ingest-metrics/` contains cold measurements: 31s dogs 10.42s; 43s espresso 10.16s; 50s cropped NASA 6.06s; 96s hot chocolate 9.01s; 103s drill 10.47s; 146s factory 14.85s. Median warm text embedding + feature construction 52.9ms (V1), 84.6ms (V2); these exclude model loading and second-pass visual verification. Query example across two new clips rejects the helicopter query for both but over-localizes the drill bucket query; source choice is right, temporal boundary remains wrong.

Positive query hit means at least one annotated event for the query has IoU≥.30 with a proposed span. Mean best event IoU averages all positive annotated intervals, treating misses as zero. Predictions are not unique event assignments. Labels predate scoring, approximate ±2s except prior NASA reviewed crop; individual manual annotations are not consensus ground truth. Time intervals clip playback, not physical real-world time.

## Reproduce on CPU

Use Python 3.12, FFmpeg/ffprobe, NumPy, Pillow, scikit-learn, onnxruntime==1.23.2 and tokenizers==0.22.1. Model loader and frame decoding adapted from CamX2's previous `cloud/temporal-model-lab` experiment, using actual emitted FFmpeg PTS. No torch dependency. Model assets:
- [Xenova CLIP ViT-B/32 (MIT), exact revision](https://huggingface.co/Xenova/clip-vit-base-patch32/tree/6ef1ebc8b0766a7a8d11b146462c99cdf74dd22d), derived from OpenAI CLIP.
- `onnx/vision_model_quantized.onnx` SHA256 `583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299`, `onnx/text_model_quantized.onnx` SHA256 `73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a`, `tokenizer.json` SHA256 `f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd`. Put these three files in a private `$CAMX2_GATE_ROOT/models/` directory. Digest checks on loading vision, text and tokenizer.

Source downloads and licenses (see `labels*.json` for exact original hashes and annotation details):
- [Brigitte Norman, industrial chocolate production, CC BY 3.0](https://commons.wikimedia.org/wiki/File:Industrial_production_in_a_chocolate_factory.webm) → chocolate.webm.
- [NASA/JPL-Caltech/ASU/MSSS, Ingenuity's first flight, official NASA](https://science.nasa.gov/photojournal/perseverances-mastcam-z-video-of-ingenuitys-first-full-flight/) → nasa.mp4; original download [PIA24521.mp4](https://assets.science.nasa.gov/content/dam/science/psd/photojournal/pia/pia24/pia24521/PIA24521.mp4).
- [Living in Monrovia (A W), Two poodles playing, CC BY-SA 2.0](https://commons.wikimedia.org/wiki/File:Two_poodles_playing.ogv) → dogs.ogv.
- [Scott Schiller, Morning Espresso Routine, CC BY 2.0](https://commons.wikimedia.org/wiki/File:Morning_Espresso_Routine_(abridged_version).webm) → espresso.webm.
- [User:Drall, Deep foundation drilling, CC0 1.0](https://commons.wikimedia.org/wiki/File:Deep_foundation_drilling_-_cut_simple.webm) → drill.webm.
- [Blackfootin, Drinking Chocolate, CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Drinking_Chocolate.webm) → drink.webm.

Check original hashes in annotations. Strip audio without video re-encoding for non-NASA sources. For NASA use the fixed prior benchmark crop (400x400 at x440 y300) and silent H264; actual transformed SHA and silent source hashes are in V2 labels and ingest reports. No clips, snapshots, soundtrack or large weights are included. Preserve CC licenses and attribution for any locally derived media.

```sh
export CAMX2_GATE_ROOT=/path/to/private/lab
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
# from the repository root; input originals are in $CAMX2_GATE_ROOT/videos
mkdir -p "$CAMX2_GATE_ROOT/silent" "$CAMX2_GATE_ROOT/indices"
for file in chocolate.webm dogs.ogv espresso.webm drill.webm drink.webm; do
  ffmpeg -i "$CAMX2_GATE_ROOT/videos/$file" -map 0:v:0 -c:v copy -an "$CAMX2_GATE_ROOT/silent/$file"
done
ffmpeg -threads 1 -i "$CAMX2_GATE_ROOT/videos/nasa.mp4" -an -vf crop=400:400:440:300 -c:v libx264 -threads 2 -pix_fmt yuv420p "$CAMX2_GATE_ROOT/silent/nasa.mp4"
cd experiments/temporal-gate
for file in chocolate.webm nasa.mp4 dogs.ogv espresso.webm drill.webm drink.webm; do
  python temporal_gate.py ingest "$CAMX2_GATE_ROOT/silent/$file" "$CAMX2_GATE_ROOT/indices/$file.npz"
done
# Outputs to a new location, do not overwrite committed benchmark results.
python temporal_gate.py train labels.json "$CAMX2_GATE_ROOT/indices" "$CAMX2_GATE_ROOT/v1-results.json" "$CAMX2_GATE_ROOT/v1-model.json"
python temporal_gate_v2.py labels-v2.json "$CAMX2_GATE_ROOT/indices" "$CAMX2_GATE_ROOT/v2-results.json" "$CAMX2_GATE_ROOT/v2-model.json"
python -m unittest discover -p test_gate.py
python query.py --experimental --variant v2 --model model-v2.json --query 'helicopter hovering above desert' --range 10 25 "$CAMX2_GATE_ROOT/indices/drill.webm.npz" "$CAMX2_GATE_ROOT/indices/drink.webm.npz"
```

The exact transformed-content hash enforced by V2 can vary if encoder/container versions differ; if reproduction differs, don't edit the frozen benchmark hashes to pretend identity. Verify original source, record changed transform, create a distinctly labeled reproduction manifest and report divergence. `query.py` returns explicit insufficient evidence and candidate-only status, actual sample source PTS and approximate candidate ranges; no claims of verified event presence or absence.

## Next research gate

Single-image representations cannot disambiguate actions with nearly identical visual appearance (standing vs moving, before vs after). Next isolate motion/trajectory signals and multi-frame temporal visual features, train on additional source-disjoint annotated videos, lock a fresh holdout before scoring, compare with cosine and existing V1/V2. Aim for higher exact interval IoU, zero unsupported confident claims, and <clip-duration total CPU latency. Do not relabel a consumed holdout as fresh.
