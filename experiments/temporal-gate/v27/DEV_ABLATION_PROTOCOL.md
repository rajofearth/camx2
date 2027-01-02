# V27A studied-fit development ablation (predeclared)

All original V27 held media remains sealed. The 96 original fit sources were previously studied and used in V27 full fit; this is **development-only**, not clean independent validation. Reinitialize all arms from the same seed, never load full-fit temporal weights.

## Split

Fixed 2018-03-09 whole recording day is dev; train 2018-03-05, 2018-03-11, 2018-03-12. This uses 23 dev clips/12 camera-day groups and 73 train clips/34 camera-day groups. Same camera IDs recur across days; no synchronized same-day scenarios can cross split, no claim of independent venue or unseen-camera generalization. Day chosen from provider metadata for near-quarter size and both classes. Reviewed absence context intervals: 15 train, 4 dev (not independent event-level count gate); dev reviewed time only 38.4s per supported class. No new negative labels fabricated; if additional manual review is feasible it will be a separate data version, never retroactively altered in this frozen ablation. Original held split is not used. Freeze source/cache identities and exact protocol SHA before any optimizer run.

## Arms (fixed 8 epochs, seed 2702, 4 CPU threads, 73 steps per epoch, same clip shuffling, same frozen V26 anonymous maps)

A. Original V27 multi-scale head, original six-class BCE and auxiliary losses, unchanged.

B. Same head, focal gamma2 and event-balanced positive weighting. Per-class foreground and supervised background each get separate normalization, then class means over supported-in-clip classes. Assigned event weights are inverse count of positive anchors assigned by the same nearest-center target rule (overlapping provider events without assigned anchors are reported, not duplicated). Negative weights preserve reviewed/weak/unknown separation: no unknown target, no new absence claim. Balanced weighting also applies to positive span, IoU and spatial losses; endpoint and clip terms remain unchanged. This changes objective, not V27 base architecture.

C. B + one shared 48→1 quality logit trained with detached same-anchor interval-IoU as soft positive target, 0 target only where reviewed absence/opposite evidence is strong (exact reviewed weight 1; do not use weak/unannotated for quality). Coefficient .5. Presence≥.5 remains eligibility; ranking score is presence times square-root predicted IoU quality. Fixed candidate suppression IoU .5, cap100. Report added parameter count and measured optimizer/forward wall separately; compare equal data, seeds, optimizer steps, epochs and candidate cap, not claim equal FLOPs.

D. Simple contiguous-boundary baseline on arm A outputs, no additional training: threshold presence≥.5, consecutive actual valid 1s-grid anchors form runs; no bridging missing anchors. Span is first/last actual PTS ±0.5s clipped to observed valid-anchor bounds; score max presence in run; fixed tie order, cap100. This intentionally tests a cheap decoder, not a separate learned model.

Same train order, no early stop, checkpoint final epoch (no dev-tuned threshold/model). AdamW lr .001, wd .01, grad norm1. Compare provider-label AP at .3/.5/.7, actual-event recall, positive clip/class top IoU50, candidates, fragmentation, verified dev absence time and time false alarm, per-class support and group paired bootstrap over camera/day dev metrics. Group-level uncertainty is exploratory and small. Measure runtime, peak process RSS, trainable parameters. Do not extrapolate to final held. No production promotion.

Negative shortfall and same family/previously studied dev remain limitations. After these ablations, additional fit-only visible bounded reviews and new independent domain/site evidence are separate tasks. Do not launch extra tunings on these dev results without a new explicitly versioned development experiment.
