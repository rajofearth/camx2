# Experimental local multi-recording evidence query

This is a read-only, model-free evidence query, not a generative chat UI or general action recognition. It is enabled only when the server explicitly runs with `CAMX2_EVIDENCE_MODE=1`, under the existing local API guard. It does not change the existing per-job chat, upload, extraction, or inference routes. No model downloads or camera access occur in the handler.

## Request

`POST /api/video-analysis/query`, Content-Type application/json, body <=16 KiB. The request must come from the local host and cannot be cross-site. Only 1–8 unique server-issued UUIDs, optional one inclusive integer-ms range per selected recording, and 1–6 samples per recording. Intents: `colors`, `brightness`, `pixel-change`, `candidates`, `overview`. An optional `candidateLabel` is available for candidates only.

```json
{
  "recordingIds": ["10000000-0000-4000-8000-000000000001", "10000000-0000-4000-8000-000000000002"],
  "intent": "overview",
  "ranges": [{"recordingId":"10000000-0000-4000-8000-000000000001","startMs":1000,"endMs":5000}],
  "maxSamplesPerRecording": 4
}
```

Example UUIDs are fake. Use the actual selected local-evidence job IDs. Caller-supplied artifact data, unrestricted text questions, file paths and unknown fields are rejected before artifact reads. All jobs are prevalidated as local evidence; missing IDs fail closed. The handler reads server-owned validated artifacts from the existing store, suppresses absolute paths/raw text in responses and maps corrupt artifacts to a generic error.

Response contains `answerStatus` (supported/partial/insufficient), per-recording statements and linked sample IDs, exact source sample PTS (including fractional milliseconds), model version, sample coverage/counts, first/last timestamps, detector availability and explicit limitations. Each evidence citation is a discrete frame, not a continuous interval. Pending jobs do not produce citations. Sample selection is deterministic and diverse within each recording, with up to 48 cited frames total.

An absent detector/candidate or unsampled time is not proof of absence. No identity, action, incident or cause inference. The experimental long-video CLIP index is **not** integrated into this endpoint yet: it produces useful similarity candidates, but requires a verified server-owned mapping between recording fingerprint, index fingerprint/model provenance, and supported source ranges before integration. Do not accept caller-submitted candidates as evidence or treat similarity as semantic certainty. No automatic generative fallback.

## Verification

Executed actual Node 24.24.0 with exact pinned pnpm lock, isolated temporary store, synthetic frame observations (no real personal footage, no model inference).
- `node --test scripts/multi-recording.test.mjs`: 18 deterministic assertions (14 delegated cases plus fractional PTS, pending coverage, dedup, private-path sanitation).
- `node --import tsx --test scripts/multi-recording-route.test.ts`: actual route handler and persisted job/artifact store, 10 nested checks plus suite.
- `NEXT_TELEMETRY_DISABLED=1 node --import tsx scripts/multi-recording-http-qa.ts`: actual Next.js dev server bound to a temporary localhost port, seeded isolated synthetic store, 5 HTTP checks; process stopped and temp store removed.
- `pnpm test` current suite; `pnpm exec tsc --noEmit --incremental false` type gate. See final verification result below.

No application UI, public deployment, authentication changes, real camera, or private recording access. For a later agentic chat UI, the route supplies deterministic citations and scope verification. Model-generated prose and temporal candidates must remain explicitly separate.

Final gate: 18/18 direct Node core assertions; actual route 11/11 Node test entries (10 nested + suite); actual Next HTTP 5/5; full existing plus new TypeScript suite 29/29; TypeScript noEmit exit 0. No end-to-end VLM inference was performed or needed.
