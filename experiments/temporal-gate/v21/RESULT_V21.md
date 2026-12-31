# V21 actual temporal region-supervised CCTV benchmark

All nine frozen sources completed after overnight cloud suspension and resume from five verified source caches. Six fit-existing sources and three new held-from-fit clips from a separate date and cameras; same MEVA facility, not external generalization. No sealed test accessed. True MoViNet-A0 streaming video features, no CLIP in the action head. Teacher-region supervision on fit only; no teacher geometry downloaded or used in dev. Raw video and transient geometry not retained.

| Actual metric | Fit | Fresh inner dev | Total |
|---|---:|---:|---:|
| Complete clips | 6 | 3 | 9 |
| Original decoded visual frames | 54,018 | 27,009 | 81,027 |
| Verified native ~5Hz sample PTS | 8,210 | 4,105 | 12,315 |
| 2s temporal windows at 1s stride | 1,800 | 900 | 2,700 |
| Actual inference proposal crops | 2,331 | 1,394 | 3,725 |
| Teacher positive action-region embeddings | 647 | 0 | 647 |
| Retained action intervals | 149 | 148 | 297 |

599/647 fit-window teacher regions overlap at least one inference proposal under frozen loose spatial criterion. Not detector precision, dev recall, or action accuracy. PTS audit max 0.0000003s, 18 native trailing missing PTS not fabricated. Nine-source 880,277,850 B processed; 356.38s source transfer (includes overnight resume download), 217.60s full PTS audit, 130.78s detector/motion proposal, 291.07s MoViNet model, 443.06s combined decode/model ingest. Peak 158,784 KiB, max 10 synchronized source frames buffered per clip, total derived index 1,203,244 B. Different workload from V20, no controlled speed ratio claimed. Six older clips reprocessed not counted as new sources. Three new dev clips add 4,105 distinct actual sampled PTS / 27,009 native decoded frames; cumulative distinct corpus across V19/V20/V21 is 30 clips, 18,293 initial unique-source sampled PTS (mixed cadence), 239,927 decoded native frames, 520 retained intervals. Dev samples not training target; repeated higher-cadence fit support not counted as new source footage.

## Frozen compare

Closed action labels only, supported if in at least two fit clips. Six supported classes (person closes vehicle door, enters scene through structure, enters vehicle, opens vehicle door, talks to person, vehicle turns right); 12 positive queries, six provider-empty weak contrast queries. 26 observed source/label pairs unsupported, explicitly abstain. Same 2s temporal windows and 480D true video features across methods. Source-level OOF presence calibration, 24 rows per method, fixed saliency .5 and gate .8. No threshold tuning.

| Method | Positive top1 point hits | Ungated top1 segment IoU>=.5 | Gated IoU>=.5 | Positive candidates | Provider-empty candidates |
|---|---:|---:|---:|---:|---:|
| Global MoViNet | 3/12 | 0/12 | 0/12 | 0/12 | 0/6 |
| Actual proposal temporal, no teacher | 1/12 | 0/12 | 0/12 | 2/12 | 0/6 |
| Actual proposal temporal + fit-only teacher | 3/12 | 0/12 | 0/12 | 2/12 | 0/6 |

Teacher recovers proposal-only point loss, but no usable interval localization, no external accuracy, no production promotion. For G336 right-turn, proposal and teacher top point 84.1333s inside an event, both emit candidate but merged span misses IoU .5; on second source both output 263.1s candidate outside truth. All six provider-empty contrasts abstain but not independently certified absence, no reliable negative precision claim.

Only six fit sources, two sources per supported class in most cases: insufficient for meaningful architecture verdict. Next priority scale actual action-annotated fit-only sources (20–40 first batch) across many camera/day groups, balance action classes and temporal contrast; use efficient MoViNet teacher geometry where needed. Keep current dev date/cameras fixed and untouched during fitting, preserve official sealed independent challenge. No more threshold shopping or tiny generic CLIP ablations.
