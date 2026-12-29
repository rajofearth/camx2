# CamX2 SAVER reliability: prior 0.8B experiment checkpoint

Historical checkpoint before 2B results; see current 2B result and holdout reports.
Original model: lmsdss/SAVER-0.8B; community Q4_K_M 672,330,208 B SHA256 514ba4ccb2cc79a0de9959137946e645fa791adbf4251a0fe8b11ec4dce60642; repaired exact-weights visual projector SHA256 71d4cba98a2ff97a625848cee24e6405ff4c130375ad3964fd24ab9bffeeafcf. Native llama.cpp b13792 4ce0974e706b419540b3b3e94d08210963761654. Source clip NASA first Ingenuity flight, 50.033058 s working crop, GT hover 18–37.75; source original SHA256 6b0a43cfc89cd37aaf46225b6dde9dfca18f81c7da7db30b0b99459672b843d0.

## Results
- Prior direct native prepared .1fps, 5 exact source frames, 17.13s cold, hover IoU .482 and postflight .068.
- Explicit per-frame constrained JSON: five bin centers all **no** for hover; false negative, IoU0, warm 70.27s + 5.089s prep. Tighter pair JSON three affirmative group states, overextended [0,50.033], IoU .395, 31.29s warm. More verbose formatting isn't accuracy.
- A 2fps low-resolution *non-semantic* static-view motion signal proposes stable displaced-object interval [18.75,36.75], IoU .9114, boundary MAE .875 s. Initial scan 5.434s; return/stay near baseline predicts [42.75,49.75], IoU .6807, MAE1.6415s. Same NASA clip, no labeled times consumed by algorithm, but not independent validation. It does not establish object identity, hover semantics, or general accuracy.
- Moving-camera actual 30.964s poodle clip (Wikimedia Commons, A.W. Living in Monrovia CC BY-SA 2.0) refused because baseline noise89.72/255. Camera-induced motion must not be interpreted as displacement of a tracked foreground.
- Actual integrated full-source run: sparse preproc17.121s, motion17.619s, model timed out100.399s, total135.920s; peak RSS1,299,732 KiB. Model emitted partial [0.0,41. then stopped; semantic result absent. Correct abstention. Not <50s reliable.
- Second public NASA flight clip only21.577s, excluded from >=30s holdout rule.
- Independent public robot edited negative-control: 40s from source, labels reviewed before model; repeated camera cuts, not fixed-view. Source/credit in robot-labels.json. See result only if motion-robot-proposals.json present.

## Limits / next
Use motion intervals as optional motion evidence for a fixed camera, not answers to arbitrary questions. New shared cloud environment markedly variable timing (initial 17s native vs later timeout); no Snapdragon results. No production default. SAVER-2B official Apache-2.0 weights and matching Q4 model pinned; matching visual range retrieval underway, no execution yet. Paper Appendix G recommends confidence-based sparse-to-dense reroutes, but token confidence alone is not calibrated semantic confidence. No personal video, audio or model weights included; sources and output files are reproducibility records.
