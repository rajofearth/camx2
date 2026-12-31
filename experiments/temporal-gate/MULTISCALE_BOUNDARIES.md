# Source-time variable-length localization (V9, development only)
## Key outcome
Fixed 2-second windows impose a hard upper overlap limit for longer events. This branch uses actual sampled timestamps to build different-duration proposals, then trains a compact interval-quality scorer and nested query-level gate. **No production approval.** All results are from the already consumed 21 licensed ≥30s recordings in 14 provisional groups. No independent reserved source accessed and no default changes. See EXPANDED_ATOMIC.md and the pinned manifest for exact source/license/review provenance; sampled absence cases are not exhaustive proof.

### Temporal boundary model
Frozen protocol SHA-256 `beede491f340da9215c531c87034aaadff4de4f94fb82fc3038e71e181104e65`. For each actual frame timestamp, propose 0.5/1/2/4/8/16/32s lengths with end at the next observed source PTS or verified playback duration; duplicates removed. Use 12 fixed features: frozen CLIP cosine distribution, first/last scores, context contrast, visual change and span length. Train a 13-coefficient logistic head (including bias) with half-overlap positives, weak-overlap negatives, ambiguity excluded; source-group held-out fit and NMS. 139,389 query-proposal pairs, 51.50s features and 27.03s CPU fitting/scoring, peak 260,852 KiB.

Oracle proposal coverage means *if someone picked the best proposal knowing the answer*: 164/164 labeled intervals have IoU ≥.5, mean best possible .82685. This is coverage, not semantic model accuracy.

| Method | Positives with candidate IoU ≥.3 (out of 97) | Event mean IoU | Group macro IoU | Sampled absence candidates (out of 63) |
|---|---:|---:|---:|---:|
| Earlier fixed2 forward pointwise | 21 | .11694 | .11457 | 26 |
| Variable spans raw mean | 7 | .05456 | .05049 | 52 |
| Variable spans learned quality | 57 | .34585 | .42088 | 63 |
| Learned quality + nested gate .5 diagnostic | 37 | .23345 | .22304 | 28 |
| Learned quality + primary conservative .8 gate | 0 | .00000 | .00000 | 0 |
| Learned quality + .95 diagnostic | 0 | .00000 | .00000 | 0 |

The localizer now covers length variation, but its multiple comparisons inflate false candidates. The .5 query gate helps partially, at the cost of desired candidates; primary .8 gate abstains on every query. Do not select a threshold from development results. No acceptable operating point. Pre-gate ranking top1 18/97, top3 34/97 (ranking not changed by abstention), earlier fixed2 forward pointwise 10/97 and 26/97.

**One actual box-closing development example.** DeepMind Perception Test CC BY 4.0 clip video_10243 (30.804659s), published query obstructed closure, sampled visual review shows plush toy blocks the box lid. Ground truth 20.157880–29.235600s. Fixed2's best candidate 22.027167–26.032106s (IoU .441183; two other candidates). Learned variable-span top-ranked candidate 20.825685–28.835564s (IoU .882367; nine other candidates). This is a single held-source fold diagnostic, not a verified event prediction: .5 gate rejected this query entirely. Any public use must include the negative/abstention trade-off, not imply production or parity with Marlin.

### Presence gate
Frozen separate SHA-256 `27b0b3b35bbefccecba0a72fc0fd955c4213919bfa6d35ac8e1ba71ca18c6a08`. Outer held group excluded, inner OOF query features generated using double group exclusions (91 unique pair heads); 14 outer fits, 13 score/distribution/boundary features + bias, no text identity. The primary .8 and fixed .5/.95 diagnostics are predeclared. Fit/scoring 75.97s CPU, feature preparation 32.09s, peak 262,448 KiB. At .5, 67/97 positives and 28/63 negatives passed; 37 positives had qualifying candidate overlap. .8/.95 passed zero queries. Candidate output only; suppression does not prove absence.

## Pretrained X-CLIP diagnostic
Frozen SHA `9a38673eaa976084362af1f30c0f6757d3111c7f55f4076d08b2f976098c4101`. Source official Microsoft X-CLIP model [MIT](https://huggingface.co/microsoft/xclip-base-patch16-kinetics-600), pinned e4921c41fc296102aae210d43d4127c5e3e51928. Third-party static ONNX export [MIT](https://huggingface.co/imbcmdth/xclip-onnx), pinned 649f3c91b59cd24be316dc505e26eacf5cd00801; exact model hashes verified, 753,309,908 bytes combined. Export uses projected pooled feature towers, not full video-conditioned text prompts. Three prechosen consumed footage sources, actual fixed4 PTS, 51 two-second windows (26 complete8, 25 explicitly last-frame padded as fixed-model inputs; never invented source PTS). Official ImageNet mean/std and bilinear preprocessing, matching prior decoded canvas and exact source PTS. 
- All-window CLIP top1 3/14, top3 3/14; X-CLIP forward 2/14, 5/14, reverse 2/14, 5/14.
- Native complete8-only CLIP 1/14, 3/14; X-CLIP forward 3/14, 5/14, reversed 3/14, 5/14.
- Actual per-clip total wall 148.80s / 192.78s / 251.74s for 32.1 / 33.362 / 35.467 seconds footage, total 593.32s; includes forward/reverse and decode, text, separate model initialization; concurrent cloud contention varies. Peak 933,012 KiB. Absence max scores overlap positives; no threshold or verified presence; reverse no weaker. Too slow and weak for default or trusted teacher. No pretrained graph or embeddings published.

## Additional corpus ingress: HABIT
Official [HABIT](https://huggingface.co/datasets/configinc/HABIT) (CC BY 4.0, Config/KAIST, [paper](https://arxiv.org/abs/2606.31682)), pinned bae97d251907743f8fb6db7e70c61d361df4dc1e. Sample config explicitly train 0:60, frame-level robot/human active-subtask indices sourced from each operator's pedal boundary markings. Four selected distinct scenarios/recording units (gift packing, cable organization, PCB inspection, beverage dispenser); source video 51.3,56.3,42.1,79.1 seconds. Exact 2,288 native PTS and annotation index matches, 34 active-subtask runs, max error 3.05 microseconds. Exocentric view often blocked by participant; retrieved matching front camera and verified exact same alignment. Use one camera only per source, do not duplicate groups. Labels represent active task stages including waits/occlusion, not necessarily visible exact action onset; visual scene review confirms front view clearer, do not train unreviewed labels. No HABIT source included in the V9 fit or evaluated as independent data. Probe and importer include metadata/label text only, no motion streams or footage. 

49 regression tests. Next practical work: add reviewed HABIT front-view event cores, source-diverse first-party annotation expansion, separate query-level semantic verifier with strong visual teacher. Marlin-2B gated and not accessed; no benchmark parity claim. 
