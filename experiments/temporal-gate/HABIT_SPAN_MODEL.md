# V9b: HABIT expansion and experimental timestamp query
**Rejected for default promotion.** This is an experimental candidate locator, not a presence detector or a VLM. All results below are development-only, using group-disjoint folds; the independent reserved test corpus remained untouched. Do not interpret scores as calibrated probability of visible evidence.

## Data
The V9 corpus of 21 videos/14 groups was expanded with four front-camera examples from publisher training recordings, all treated as ONE conservative HABIT lab group, never as four independent groups. Source: [HABIT, Config/KAIST](https://huggingface.co/datasets/configinc/HABIT), pinned revision bae97d251907743f8fb6db7e70c61d361df4dc1e, CC BY 4.0; paper https://arxiv.org/abs/2606.31682. No media or original pretrained weights here. Both views were aligned to their native 10 FPS PTS (2,288 frames across each view, maximum error 3.052 microseconds); only front footage was indexed. Front camera files contain no audio stream. Publisher pedal-annotated subtasks include waiting and are not exact motion spans. Visual cores were reviewed from sampled frames and manually labeled, with approximate ±1s boundaries, rather than copying whole stage intervals. Absences were checked by sampling visual frames at 1Hz; not an exhaustive verification. See habit_visual_reviews.json and habit-expanded-manifest.json for reviewed labels and source SHA.

The four front clips: 51.3/56.3/42.1/79.1s, 171/188/141/264 actual CLIP fixed4 timestamps (native rate quantizes to 3.333Hz); paired dense/adaptive extraction wall 17.724/16.222/15.148/27.896s, peak 211632 KiB. Dense-only used for scoring. Total 228.8s and 764 embeddings. No actual laptop load, GPU, paid compute or test video use.

## Results
Frozen feature columns, variable proposal lengths, NMS and thresholds from V9. 25 source recordings, 15 groups, 191 queries (116 positive and 75 sampled absent), 175653 query-proposal pairs. Oracle chooses from generated proposals using the labels; all 191 labeled events have at least .5 IoU, mean .82735. This is a candidate coverage ceiling, not actual accuracy. Group-disjoint rank scoring 28.012s preparation +12.265s CV, peak 261748 KiB. Learned rank top1 20/116 and top3 45/116, any qualifying merged candidate 77/116 (IoU >=.3), mean best event IoU .37116, macro group .43545; all 75/75 absent queries received candidates. Matched original 21 source subset macro .43297 vs V9 .42088, 60/97 vs 57/97 candidate hit; all 63/63 absent still receive candidates. Entire held-out HABIT group: 17/19 positives candidate hit, mean best event IoU .47016, raw cosine 1/19; 12/12 sampled absences incorrectly get candidates. This is not independent test accuracy and cannot justify semantic improvement or presence assertions.

Nested presence gate (105 pair heads): 27.440s preparation, 76.363s fit/scoring, peak 265832 KiB. These thresholds were not selected from new data:

| Gate | Positive candidate matches | False absent candidates | Macro group IoU |
|---|---:|---:|---:|
| Ungated | 77/116 | 75/75 | .43545 |
| .5 diagnostic | 51/116 | 34/75 | .28250 |
| .8 primary | 0/116 | 0/75 | 0 |
| .95 diagnostic | 0/116 | 0/75 | 0 |

The .5 gate accepts 71/116 positives (only 51 truly localize); .8 and .95 abstain on every query. The next improvement should train a semantic verifier using distinct source groups, rather than shifting the threshold. No held-out production quality claim.

## Candidate-only entry point
A train-all descriptor is included only for explicitly experimental candidate exploration. It uses 13 span and 14 presence coefficients including intercepts, and group-OOF features for fitting the presence head. Actual preparation 25.757s and fit 9.332s. Use the same pinned CLIP source and index provenance; up to eight distinct media hashes are supported. Cannot assert verified presence/absence. Strict requested time ranges require both proposal and actual timestamps to be inside the range.

    python query_span.py --experimental --model span-checkpoint.json --query "Robot lowers green circuit board into black tray" --source /path/habit_000030.mp4 /path/habit_000030.mp4.npz --range 20 42.1
    # Research-only, unverified candidate exploration:
    python query_span.py --experimental --explore-unverified --model span-checkpoint.json --query "Robot lowers green circuit board into black tray" --source /path/habit_000030.mp4 /path/habit_000030.mp4.npz --range 20 42.1

Actual training-source smoke (not a quality test): 74 source samples, 365 proposals; primary score .437505 returns insufficient evidence and zero candidates; explicit exploration top proposal 27.6–35.7s with listed actual frame PTS. See span-query-primary.json and span-query-explore.json. No browser integration or default changes. 52 local temporal experiment tests passed. Reproduce using original V9 dependency setup, dense indices and the sealed manifest/protocols with habit_proposal_trial.py and habit_presence_trial.py (same arguments as upstream span_proposals.py and presence_gate.py), then fit_span_checkpoint.py. The publisher train archive selection and checks are in habit_import.py and the probe JSON files.
