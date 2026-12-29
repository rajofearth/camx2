# CamX2 long-video index experiment

Retrieval is not generation. Index a long recording once, then query compact semantic keyframe vectors. This is an experimental candidate generator, not an event detector or a verified semantic answer. Do not enable a production default.

## Provenance and ground truth

- Marc Plomp / Natuur Digitaal / Stichting Natuurbeelden, **Fuut met jongen** (2010), Netherlands Institute for Sound and Vision. [Source](https://commons.wikimedia.org/wiki/File:Fuut_met_jongen-4961577.webm) ([CC BY-SA 3.0 NL](https://creativecommons.org/licenses/by-sa/3.0/nl/deed.en)). [Original file](https://upload.wikimedia.org/wikipedia/commons/c/c9/Fuut_met_jongen-4961577.webm), published SHA1 `fea6b1a086e1efb5d172abb0a15fd84d6aa260ba` verified. 618.162s container, real archival bird footage with camera cuts, not a continuous single-camera site.
- `ffmpeg -i grebe-original.webm -map 0:v:0 -c:v copy -an grebe-video-only.webm` removes the audio, no re-encoding, silent video duration 618.120s, SHA256 `5b96a2deef53240ef36894e57e763913751904886517ff49ce53dc2e2adb47ca`. Video derivative remains CC BY-SA 3.0 NL with above attribution.
- `labels.json` predeclared before inference, SHA256 `1b593bf0e33daae973a51dcee52b31a61359897d41c1cb72780d4d2de0a5d6c3`: manual full-video review of 124 frames at 5s cadence, 5 distinct visual-scene positive queries and 3 absent-object queries. ±2.5s approximate boundaries; not independent annotator consensus or action-level labels. Contact sheets included as adapted CC BY-SA 3.0 NL media. Original Fish4Knowledge web form did not provide usable camera selection and no matching manual ground-truth clip obtained; AURA clips ≤60s and direct Zenodo requests returned HTTP403.
- [Xenova CLIP ViT-B/32 ONNX](https://huggingface.co/Xenova/clip-vit-base-patch32/tree/6ef1ebc8b0766a7a8d11b146462c99cdf74dd22d), MIT, conversion of [OpenAI CLIP ViT-B/32](https://huggingface.co/openai/clip-vit-base-patch32), exact int8 ONNX publisher digests validated. Vision 89.1MB SHA256 `583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299`; text 64.5MB SHA256 `73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a`. Tokenizer SHA256 `f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd`, preprocessor SHA256 `6f638fb9401a6d6296feff533ee7efe657b787c49f954f82f5906b36ef2a1b1f`; not re-quantized or original CLIP floating-point parity.
- No private footage, no sensitive identity or location inference, offline only. Do not publish partner datasets, individual recordings, or weights with source.

## Pipeline

Sequential FFmpeg decode once, sample source PTS at minimum 1s intervals using select and showinfo; raw frames are paired with exact emitted PTS sequence. Every ~5s encode one regular keyframe, plus extra high mean grayscale pixel difference at ≥1.9s separation and ≤24 per rolling minute bucket. Shot reason is a coarse threshold, not validated shot segmentation. Resize to 320x180 preserving display AR, standard CLIP resize/crop and normalization thereafter. Produce normalized 512-dimensional semantic embeddings in batches of 8, store float16 compressed index, PTS, trace IDs, semantic model version, selection reason, video fingerprint and coverage. No label information in index. Decode every compressed frame to sample exactly, but run transformer on keyframes only.

Query embeds text once then cosine rank against vectors, diversify using a 10s suppression radius, return up to 5 ten-second candidate snippets with source IDs/PTS and scores. **Always mark candidates as requiring verification**; no calibrated absence/presence assertion. This is image-semantic retrieval, not temporal reasoning; an action can be missed, especially outside the sparse sampling grid. A second pass should decode only selected local spans for actual temporal verification and abstain if ambiguous. Speculative decoding alone would not remove repeated visual prefill; cached index attacks upstream bottleneck. No claimed sublinear ingest or extrapolated hour-long latency.

## Reproduce

Python 3.12, FFmpeg, CPU ONNX Runtime 1.23.2, tokenizers 0.22.1, NumPy + Pillow. No torch dependency.

```sh
python -m pip install --target deps onnxruntime==1.23.2 tokenizers==0.22.1
# Download exact pinned model files into models/ and verify published hashes.
# Download source, confirm SHA1, strip audio as described above.
PYTHONPATH=deps OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 timeout 480 python long_index.py ingest data/grebe-video-only.webm grebe-index.npz
PYTHONPATH=deps OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 timeout 60 python long_index.py evaluate grebe-index.npz labels.json
```

Benchmark cold ingest includes model hash, source hash, model load, full decode, embedding and compressed index write; excludes downloads. Warm query includes text tokenization+embedding+cosine retrieval, no model load or second-pass verification. Peak RSS reported for Python and FFmpeg child separately, not summed. Recall@K means at least one nonzero overlap of ten-second candidate snippets with a labeled interval; coverage is union of overlap / labeled duration. It is not model localization IoU. Absent queries still return ranked candidates, which are not affirmative semantic claims. Results reflect one video and 4 CPU encoder threads in shared cloud x64, not Snapdragon.

## Measured result

* 618.120s video / cold ingest 63.791s = 6.192s per minute, including 2.246s source/model validation and init; vision encoder batch calls totaled 40.743s.
* 619 PTS samples, 288 embeddings: 124 regular + 164 adaptive, 5.0s maximum indexed gap. Index 283,005 B (~276 KiB), not including source or model. Python peak 217,732 KiB and FFmpeg child peak 183,328 KiB (separate process measurements; not sum or simultaneous time).
* All 8 warm queries median 35.3ms, max 103.7ms; includes text encoding/cosine/ranking only, excludes source extraction or verification.
* Adaptive index top1 recall 60% (3/5), top5 recall 100% (5/5), mean labeled interval overlap coverage at top5 50.85%. This is candidate recall with nonzero overlap; not exact localization.
* Cached regular-only subset, 124 embeddings, same queries: top1 60%, top5 80% (4/5), mean coverage 47.12%. Post-hoc ablation, no separate cold ingest; timings not controlled. Extra motion frames rescued one of five positives.
* All 3 absent queries still yielded candidates. Highest negative scores 0.249, 0.262, 0.276 vs positive top scores 0.294–0.324; do not fit a threshold on this small test. No certified presence/absence. All results carry requires_verification.
* Seven pure numeric contract tests PASS. Actual index + query native execution exited 0. No production integration/default, no full semantic verification, no multi-hour or Snapdragon benchmark.
