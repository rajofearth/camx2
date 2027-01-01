# V26 final: learned spatial maps work technically; localization fails

**Do not promote.** First end-to-end learned spatial action map and direct temporal boundary pilot trained and evaluated in CPU cloud. All source data are provider-licensed staged CCTV footage (MEVA and OTW CC BY 4.0); no private video, identity linkage, faces, GPS or real-person tracking. No paid compute, no user device.

## What was done

Fit 21 five-minute clips, 12 genuinely new to CamX2; 17 distinct camera/day groups; 189,069 native records, 23,633 actual sampled timestamp-matched frames, 450 provider events. 2.636GB of source files verified and streamed, six unmatched decoder samples excluded. Five reviewed-absence camera/day groups with 376 actual inspected sampled frames, ten ranges. Explicitly bounded class absence rows, opposite-action labels and weak unknown labels kept separate. Rare event diversity remains inadequate: 3 enter-vehicle events from one group, 4 close-door from two, 5 open-door from two, 5 right-turn across four.

12,830-parameter compact learned spatial action detector with class-specific map/context, presence and onset/offset head. 1,807 supervised windows in eight deterministic CPU epochs (133.57s), 300 reviewed absence class rows, 131 opposite-action rows, 5,231 weak other-label rows, 4,500 weak provider-empty rows. Fit loss 1.793→.869 (not accuracy); model frozen before held source decode. Saved weights 59,484 bytes, SHA a80dc024028d5c89d8bcf5582476c8c744a63b44606cd5a1a293ff57ec170856. Training process peak RSS 1,201,224KiB.

## Actual frozen test, same held clips

Five new MEVA clips from 3 camera/day groups on March 12; 45,000 native records, 5,625 actual samples, 160 provider intervals including 26 instances of six target classes. No V26 fit day or camera overlaps. This remains the same staged facility, not independent venue.

| Method | Positive query point hits | Top interval IoU≥.5 | Provider-empty candidate queries |
|---|---:|---:|---:|
| V22 historical global | 1/8 | 0/8 | 2/6 |
| V22 historical proposals | 2/8 | 0/8 | 1/6 |
| V22 historical teacher | 2/8 | 0/8 | 1/6 |
| V26 learned spatial/boundary head | 3/8 | 0/8 | 1/6 |

V22 re-used the original exact 30 fit sources, original source-code SHA 01a3d7f5da7938d4c358e5f9320e55a6d95c7f29d8624dec3ad5392ed4bd875d, original saliency .5 and OOF presence .8 gate. Critically its historical fit includes **all three held camera/day groups** on different clips, whereas V26 fit intentionally excludes these groups. This is a same-media historical replay, **not a matched-fit controlled architecture comparison**; do not claim 3 vs 2 point hits as a statistically established gain. V26 mean top IoU .10408. V26 11/26 actual instances overlapped at least one lower-ranked candidate, but 444 candidate fragments across 8 positive queries, so not evidence of useful precision. Five fragments on the weak provider-empty conversation query. Seventy-four sampled held frames inspected; distant actors/vehicles ambiguous, so no strong-negative held row certified (N/A, not zero false positives).

Out the Window external staged source: previously ingested clip 00150, not used for fit; actual conversation 5.973–102.569s, top point 101s, predicted span 98.480–103.811s, IoU .04179, 29 fragments. One new complete member acquired in verified 850MiB bounded archive prefix, unsupported annotation mapping so no score. This is separate source family but not sufficient independent benchmark. No threshold changes after held.

## Measured CPU cost

V26 cold weight load .00843s, cached 1,485 windows 5.677s across five clips (~0.957–1.385s each), inference-process peak 399,636KiB. Actual V26 held summed source probe+decode 264.77s across two parallel workers, excludes transfer/annotations. V22 same five media: 6,840 samples, 1,500 windows, 2,768 proposals; source probe 131.793s + summed feature extraction 305.002s (206.482s model, 82.185s proposals; extraction includes decode). V22 feature extraction process peak 149,376KiB; fit OOF exact replay 59.134s, cached scoring .0492s, scoring/fit process peak 558,192KiB. V26 cached model execution and V22 classifier-only scoring aren't the same stage, and their resolution, sample cadence and worker concurrency differ. No controlled speed or memory win asserted; use these measurements as pipeline costs, not marketing.

## Next decision

Do not release or change defaults. V27 must learn multi-scale 4/16/64s + clip-wide sequence context over a shared cached spatial stream. Improve actual diverse rare-event supervision, group split and reviewed same-context negatives before more compute. See V27_PLAN.md for exact source rights, minimum evidence gate, and evaluation design. Primary sources documented there. This is engineering research, not production capability.

All exact input/evaluation reports included. Raw source files, sampled frame arrays, contact sheets and archive parts removed; private checkpoint retained separately in the user's Library. Historical derived baseline features and aggregate provenance remain for reproducibility.
