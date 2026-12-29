# Multi-recording workspace (opt-in)

Open **Video Analysis → Multi-recording** or `/analysis/multi` in a local CamX2 server running `CAMX2_EVIDENCE_MODE=1`.

The workspace reads the existing evidence recording catalog (up to 200 most recently updated records; an explicit notice indicates truncation or invalid entries). Select up to eight recordings. Optional individual time intervals are entered in seconds; the server receives validated millisecond bounds. Choose a supported deterministic evidence question, optionally filter tentative detector candidates by label, and inspect cited samples and coverage. The source preview loads only the selected recording's existing local video, then seeks the cited PTS, with no automatic playback or model invocation. Unsupported/missing original source is visible as an error; cached citations remain.

New local-only endpoints (all behind existing Host/origin guard and explicit evidence mode):
- `GET /api/video-analysis/query/catalog` returns bounded metadata only, no raw paths, provider credentials, source bytes or frame artifacts. Wrong-profile sources excluded.
- `GET /api/video-analysis/query/media/:jobId` serves only the validated local-evidence job's known source video path, MIME from limited supported video extensions, no caller path, no symlink leaf, no caching, single standard byte range (including suffix/open-ended). Invalid range returns 416. It streams bytes only when the source preview requests them.

No autonomous agent or LLM responses, no live camera, no external AI, no hidden provider networking. The long-video semantic index remains separate; this UI issues typed deterministic evidence queries.

## QA

- `node --import tsx --test scripts/multi-recording-media.test.ts` — actual isolated persisted metadata and exact byte fixtures, 7/7 Node test entries (6 nested checks + suite), includes cross-origin, profile, unsupported IDs, symlink and byte-range regressions.
- `CAMX2_QA_CHROME=/absolute/trusted/chrome-headless-shell CAMX2_QA_OUTPUT=/absolute/test-output node --import tsx scripts/multi-recording-browser-qa.ts` — optional real browser test, launches temporary loopback Next process and two generated 3s silent color-only videos with deterministic sample fixtures. Browser sandbox is not disabled. Exercises source selection, query, citation navigation, actual video seek and responsive layout; if a browser cannot run, report the failure rather than claim render verification. All generated artifacts are synthetic; tests do not access actual user recordings.

Final browser gate passed on official Google Chrome for Testing Headless Shell 159.0.8154.112 (Google manifest; downloaded archive observed SHA256 698e182d4e1144476a76e1453057a7cd8b4a5532270ff8813942df620b02a802), browser sandbox left enabled. Actual Next.js localhost page at 1440×1000 showed two selected synthetic persisted jobs, six citations, and the chosen WebM decoded and sought to 1 second; at 390×860 a citation moved focus/scrolled to the source preview and sought to 2 seconds, without document horizontal overflow. Screenshots are actual browser captures with clearly labeled synthetic fixtures, not production data or design mockups. The source preview is sticky at wide sizes and scroll/focus-aware on narrow layouts. Actual source videos are generated via FFmpeg, silent single-color fixtures solely for testing seek behavior. No third-party footage or model distributed with this UI.

Complete route evidence: 18/18 core assertions, 11/11 store-handler tests, 5/5 actual Next HTTP checks, 29/29 full suite before media follow-on. New catalog/media tests 7/7, actual browser 3/3. Final exact compact UI revision TypeScript noEmit exited 0. No model integration claim.

Implementation preserves existing CamX2 shell/design tokens and existing provider routes. The new source is an owner-requested experimental change to the CamX2 project. No authorship remapping is embedded in this transferable patch; publisher must use the owner's verified Git identity. The rewritten parent is `b35c69b46aeefa25105d548ffed60d33d4a4dc69`, whose Git tree `ba71dc62d8d6975e3358d598eb9c78f5b4332237` exactly matches the prior measured parent `922b6e29dfe839756599f45df363706b5ff6ddea`.
