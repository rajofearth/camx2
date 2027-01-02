# V10: matched-window vision-language semantic verifier
**Rejected for production.** The 30 balanced positive/absent query pairs were frozen from V9b development footage before model scoring (protocol d2d61c8557c1d5769ac67526b0328457a2503a225ab65e29fbf3e902b38ba918). Two pairs per conservative source group; 10 groups/20 pairs for development training, 5 groups/10 pairs for development holdout. Same four exact actual frame timestamps for positive and negative query per pair. Negatives are previously visually sampled, whole-source absent labels, not exhaustive annotation. No new or independent reserved test source used. Same query/frames for CLIP and SmolVLM, no threshold tuning on development holdout.

## Model
Official Apache-2.0 [SmolVLM2-256M-Video-Instruct](https://huggingface.co/HuggingFaceTB/SmolVLM2-256M-Video-Instruct) pinned 9cda5c165b28c68a52e9bb542d2b89f0f6963709. Official int8 vision export failed initialization (CPU ORT ConvInteger patch embedding unsupported), so used publisher Q4 vision (63,784,944 bytes) plus int8 decoder (137,553,254 bytes) and embedding (28,385,824 bytes). All graph and tokenizer SHA checked. No upstream weights republished. Native source timestamps checked by FFmpeg showinfo, no audio, at most four frames per pair. Publisher global image token structure (4x64 tokens) and 512x512 square resize with 0.5/0.5 RGB normalization. Lanczos FFmpeg resize is approximate implementation parity rather than full PyTorch processor parity; direct ordered image prompt displays source PTS explicitly. First-token Yes/No logit margin used for diagnostic ranking; greedy token tracked separately, never parsed as evidence. The exact model status, errors and fusion parameters are inspectable in code/results. Total downloads ~328MB including unusable int8 vision and tokenizer, no paid compute.

## Results (all development)
| method | held-out pair consistency | positives correctly classified | negatives correctly classified | balanced accuracy |
|---|---:|---:|---:|---:|
| CLIP mean cosine + train-only logistic | 5/10 | 5/10 | 3/10 | 40% |
| SmolVLM raw Yes–No margin | 6/10 | 9/10 | 1/10 | 50% |
| CLIP+VLM learned two-feature logistic | 5/10 | 6/10 | 4/10 | 50% |

Literal greedy output produced Yes on only 2/10 positive answers, No on 0/10 negative answers, and an unrelated first token for 17/20 queries; scores do not represent a compliant yes/no classifier. Train-only fusion scored 14/20 positives, 13/20 negatives, 11/20 paired ranking in training; the learned weight signs are both negative and generalization is poor. Some queries ask about dynamics that four frames cannot establish. Do not infer production accuracy, calibrated rejection, or semantic superiority over Marlin. No new threshold and no effect on V9b's primary abstaining gate.

## CPU runtime
30 pairs, 120 actual frame timestamps, 60 decoder calls, zero measured PTS difference. 783.320s wall, 3.908s initialization; 265.569s exact decoding, 447.952s vision (14.932s/pair), 65.523s decoder (1.092s/query). Peak RSS 1,540,688 KiB. No phone/laptop/GPU test. Repeated identical window vision already reused for the two text queries within a pair, but no cross-request disk caching. This is too slow and unreliable as a default verifier.

## Reproduce
Use V9b index/model setup for paired baseline, then pinned public ONNX graphs and tokenizers. First regenerate/verify verifier-pairs.json from the V9b manifest using verifier_pair_protocol.py, then verifier_clip_baseline.py; run smolvlm_verifier_v10.py with sealed pair and baseline JSONs, local publisher model directory, original and expanded silent-video directories, output JSON. Syntax follows --help. Three new unit tests cover deterministic source-group split, metrics and missing source fail closed. Only diagnostic JSON, code and labels are distributed. Raw footage, frames, pretrained graphs and cached embeddings are not in the branch.
