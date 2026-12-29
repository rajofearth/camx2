# SAVER-2B actual semantic result
Exact public official revision lmsdss/SAVER-2B 826d7a82564abf0975521cf4266c9d6b7290ef27 (Apache-2.0); community Q4_K_M revision 18e668175743c4260d7e6ac50b12e7ccafbace7d SHA256 87e2ba1187a8367bf18abd39afc525782205a3aad2671482f0dc4a2e49ff301e (1,560,461,760 bytes). Exact original source visual tensor range (verified HTTP range and linked upstream digest) reconstructed 297→298 GGUF tensors and all readback hashes matched. Projector SHA256 1543c55b2eaa7c816afcff456b3143a69c988e0a6a6cc2dc69de7c05553fc914 (668,226,784 bytes). No unrelated vision checkpoint. Native llama.cpp b13792 exact commit 4ce0974e706b419540b3b3e94d08210963761654.

Actual NASA 50.033058-second benchmark, exact prepared sparse 0.1 fps source frames at t=0,10,20,30,40; native 4 threads, 128 max image tokens, temp0, seed42. Runtime recommends 1024 for spatial grounding generally; this remains sparse temporal experiment, not guaranteed quality.
- Ground truth hover [18,37.75] seconds.
- 2B returned [19,40] seconds, IoU 18.75/22 = 85.227%, mean endpoint absolute error 1.625s.
- 0.8B prior same source temporal prompt: IoU48.2%.
- 2B cold **prepared-input** wall50.172s, sampled peak RSS3,008,000 KiB, exit0, no timeout; total source preprocessing excluded. This does not meet <50s end-to-end. Shared cloud CPU only; no Snapdragon performance claim.
- Separate motion evidence NASA [18.75,36.75] IoU91.14% cannot verify semantics. 0.8B integrated run failed deadline and abstained. See checkpoint report.
- Multi-camera robotic negative-control: 40s, visual pre-label cuts, motion gate rejected (baseline noise145.862/255, scan9.351s). Not independent fixed-camera positive.

2B is promising accuracy-focused experimental choice. Need independent fixed-camera positive semantic test and full source decode plus runtime under target before promotion. Do not use benchmark alone to justify production default.
