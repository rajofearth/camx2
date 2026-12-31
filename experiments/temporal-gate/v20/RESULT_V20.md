# V20 actual local-region CCTV test — no usable improvement

All ten planned clips completed (four genuinely new source clips, one existing fit-empty and five existing inner-dev reprocessed). 90,026 full decoded frames, 6,002 source timestamp samples, 8,570 local ROI embeddings, 5,299 sample frames carrying at least one ROI, 4,001 frames with retained detector proposal; 144 labelled activity intervals across the ten (115 new). No raw data or temporary visual review sheets remain. Exact sources and PTS in per-source evidence. Existing six sources are not counted again toward corpus scale.

Unique cumulative corpus: 27 clips, 212,918 full decoded original visual frames, 14,188 distinct verified encoded timestamp samples, 372 retained activity event intervals; 2,401 unique samples / 36,010 decoded frames / 115 events added by V20. 14,188 is ~2.36% of 600k target. Local crops are extra representation vectors, not new unique source frames.

Actual V20 stage cumulative 1,025,084,358 downloaded bytes (331,181,396 bytes new unique source, rest reprocessed); 355.13s transfer, 250.40s full PTS probe, 250.09s NanoDet, 752.76s CLIP, 1,081.16s combined decode/ingest, peak 292,212KiB. Reused exact cached global embeddings on six old sources; all matched same sampled PTS. Max PTS audit difference .0000003s on nine rerun sources; first source explicitly checked within 2ms (not separately logged max). Cache 13,985,429 bytes. Detector proposal count is not object detection recall/precision. Visual checks show: empty lounge 0 detector frames /601 and 22 motion fallback crops; provider-empty outdoor parked-car scene 345 detector frames /600, 815 ROI crops; roadway captures actual moving vehicles but wind/tree/shadow motion and stationary parked cars can dominate; distant lobby people easily missed (G421 only 3 detector proposal frames /600). No identity inference, no face detection, no plates, no persistent track IDs.

## Iterative development comparison, fixed thresholds

Same prior frozen five MEVA inner-dev camera/day clips, no official sealed source or previous independent challenge. Only five fit sources (three labelled activity and two provider-empty contrasts) and 58 fit source/query instances; 586 positive frame rows, 189 annotated opposite-action hard contrast rows. OOF query presence calibration by complete fit source (58 OOF rows), fixed presence .8 / saliency .5. Provider-empty is weak negative evidence, not independently verified blanket absence.

| Representation | Positive top1 point hits | Ungated IoU>=.5 | Gated IoU>=.5 | Positive candidates | Provider-empty candidates |
|---|---:|---:|---:|---:|---:|
| Raw global CLIP | 1/16 | n/a | n/a | n/a | n/a |
| Raw local ROI max | 1/16 | n/a | n/a | n/a | n/a |
| Raw detector-only ROI | 1/16 | n/a | n/a | n/a | n/a |
| Raw motion-only ROI | 0/16 | n/a | n/a | n/a | n/a |
| Learned global temporal + OOF gate | 1/16 | 0/16 | 0/16 | 0/16 | 0/15 |
| Learned local/motion temporal + OOF gate | 1/16 | 0/16 | 0/16 | 0/16 | 0/15 |

Global/scene hit one talking event, raw detector ROI one vehicle right-turn, local learned one vehicle drop-off: different hit, not improved rate. Global presence posterior max .7695 and local .7900, both below .8. No threshold shopping to turn this into a claimed gain. All positives rejected, so zero provider-empty candidates is not useful accuracy. More spatial crops alone do not supply atomic action semantics or reliable temporal boundaries, and the extra compute burden is measured. No production promotion.

Next: preserve verified CCTV corpus scale and move to true temporal representation (e.g. permissively licensed small video backbone, action-supervised region sequences, multi-scale small-object detection with explicit matched negative pairs). Use new annotation-rich CCTV training sources and reserved new independent development families; do not repeatedly tune the same inner-dev. MEVA KPF activity/local region supervision can be distilled without identity recognition or tracking identifiers retained, but teacher region geometry must never act as an inference oracle. Keep separate source domains and official heldout.
