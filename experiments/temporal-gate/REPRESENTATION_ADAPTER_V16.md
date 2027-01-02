# V16: actual native paired-video representation adapter
**Rejected for production; no generalized semantic superiority.** The independent [Liquid LFM3-VL-2B](https://huggingface.co/LiquidAI/LFM3-VL-2B) [GGUF](https://huggingface.co/LiquidAI/LFM3-VL-2B-GGUF) projector is used as a research representation, not as a language model generator. LFM Open License v1.0 has commercial limitations and redistribution/attribution requirements, see https://www.liquid.ai/lfm-license. Original native code uses public pinned llama.cpp b13855 [mtmd.h](https://github.com/ggml-org/llama.cpp/blob/b13855/tools/mtmd/mtmd.h), llama.h and ggml headers; no upstream implementation copied. GGUF hash and official runtime as documented in LFM3_NATIVE_SMOKE.md. External weights, raw frame bytes, output projections and learned LFM adapter/calibration parameters are not redistributed.

## Real representation
For each sealed V10 matched pair, retrieve identical four exact source PTS frames used by original CLIP fixed4. 320×180 RGB letterboxed as original CLIP source preprocessing. Mark frames mergeable/video and pass native mtmd_tokenize, then mtmd_encode_chunk and mtmd_get_output_embd; native video template id1, preferred2FPS reported from model, explicit known actual sample timestamps used instead of automatic frame sampling. Four real frames form exactly 2 native temporal chunks ×60 projected visual tokens of width2048; pool each chunk's tokens to a mean (two 2048D vectors per window). No LM context / decode or textual teacher output. Initial attempt vocab-only loader lacked model hidden dimension; full read-only mmap model plus explicit CPU backend fixed it. Prior CPU plugin was not loaded when binary lived outside runtime directory; explicit official library path fixes device availability.

30 development windows, 120 exact real source frames, 60 paired chunks. Actual CPU wall170.658s including16.834s init, peak2,147,860 KiB. Nine final challenge windows/36 real frames, 18 paired chunks, 47.023s incl7.676s init, peak2,147,316 KiB. Two CPU threads, variable shared cloud time. Exact per-pair timing, raw RGB and projection SHA metadata committed, not raw data. No new model weights downloaded beyond previously approved bundle, no laptop, paid compute or GPU.

## Fixed train-only supervised adapter comparison
The exact V10 development split has 20 matched positive/absent text query pairs from ten training groups, 10 matched pairs from five held-out development groups. Known positive event window supplied for both queries; task is same-window semantic discrimination, NOT full-video temporal localization. Original CLIP 512D vectors pooled into two temporal chunks; LFM native two 2048D projected chunk means. Both feature paths normalize chunks and concatenate mean and signed delta (CLIP 1024D, LFM 4096D). Identical ridge regression maps to normalized positive-minus-absent CLIP text embedding, fixed lambda1. Per-path single-feature probability calibrator fit on leave-training-group-out scores only, fixed classification threshold .5. Equal-average fusion fixed before scoring; no model/depth/threshold optimization. Three new unit tests. Adapter actually learns a mapping, not fine-tuning either visual foundation model.

| Development held-out known-window | true > absent rank | positive correctly classified | absent correctly rejected |
|---|---:|---:|---:|
| Raw original CLIP similarity |5/10|rank only|rank only|
| CLIP supervised adapter |7/10|6/10|9/10|
| LFM projected supervised adapter |7/10|6/10|9/10|
| Equal calibrated fusion |7/10|6/10|10/10|

Dev representation loading4.903s, fit/calibration .230s, peak249772 KiB (excluding actual projector). Learner improves rank on small development set vs raw CLIP, but LFM adapter itself not superior to comparable CLIP adapter. No selection based on development metrics.

## Final fresh-source challenge (sealed protocol)
The prior V15 new-source challenge clips remain unseen by training throughout. Same-window representation protocol digest 9e55072ddc5de34a27124c5551a8847f1d45f9674f71f582c490cf02b7cfc42e sealed before model scores: for each positive choose longest reviewed interval, select four evenly spaced actual available source PTS, match with sampled whole-source absent query in manifest order. Three independent source groups from prior V15 challenge, 9 matched windows (9 positive +9 sampled absent questions); same source labels approximately reviewed, not exhaustive negative verification. Only old 30 development pairs used to fit adapter/15-group leave-group-out calibration, no challenge features/labels train. Different task than V15 full-video localization, so cannot compare those metrics.

| Known-window challenge | true > absent rank | positives correctly classified | absent correctly rejected |
|---|---:|---:|---:|
| Raw original CLIP similarity |7/9|rank only|rank only|
| CLIP supervised adapter |4/9|2/9|7/9|
| LFM projected supervised adapter |4/9|0/9|8/9|
| Equal calibrated fusion |3/9|1/9|7/9|

Challenge row prep9.316s, actual fit on old development only .079s, peak267440 KiB (separate projection). Raw CLIP is stronger here; learned adapters overfit the old source distribution. No evidence the pooled LFM representation improves transfer with this supervision or that looping solves visual understanding. Even giving the positive window fails, so no production promotion. Challenge too small for 30/30 production gate, older reserved independent gate untouched. Do not train further on these challenge sets or claim comparison to Marlin.

## Reproduce
Official b13855 headers from include/llama.h, ggml/include/{ggml.h,ggml-backend.h,ggml-opt.h,ggml-cpu.h,ggml-alloc.h,gguf.h}, tools/mtmd/mtmd.h; official CPU release and GGUF hashes in LFM3_NATIVE_SMOKE.md. Place CPU shared libraries in sibling llama-b13855, compile original probe:

    g++ -std=c++17 -O2 -Iheaders -I. -o projected-pair lfm3_projected_pair.cpp -Lllama-b13855 -Wl,-rpath,"$PWD/llama-b13855" -lmtmd -lllama -lggml -lggml-base

Prepare exact raw RGB inputs using prepare_lfm3_pairs_v16.py and prepare_challenge_pairs_v16.py, pass probe weights/projector/manifest.tsv/output dir, run representation_adapter_v16.py (fixed development split) then representation_challenge_v16.py (all old development training, challenge eval only). Use verified silent inputs and exact indexed PTS, never reconstruct missing frames. Results, projection SHA metadata, protocol, timings and tests committed. For genuinely stronger data training, target at least 100 source-disjoint groups with five independently reviewed positive/absent windows per group, varied hard negative actions and explicit repeated/absent atomic spans. 500 teacher windows at observed 5.1s/pair visual projection alone ≈43 minutes CPU under favorable shared load, excluding source decoding/review; an engineering estimate, not a guarantee. A production-quality trainable visual model would require more supervised data and compute, not additional threshold searches.
