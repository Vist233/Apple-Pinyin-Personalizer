---
name: apple-input-personalization
description: Improve or investigate Apple's built-in Simplified Chinese Pinyin input on macOS through local corpus replay, reviewed candidate selection, and measured personalization. Use for native IME learning and candidate-quality experiments, not general Chinese editing or dictation.
---

# Apple Pinyin Personalizer

Use the existing native input method. The desired outcome is a measured improvement in candidate choice while preserving original words and source notes.

## Select the workflow

- For an explanation, read `README.md` and the relevant sections of [the mechanism and pitfalls](docs/how-it-works-and-pitfalls.md). Do not start training from an informational request.
- For authorized personalization, read that mechanism document before running the learning path. Check the tested OS scope in `README.md`.
- For an existing run, inspect its external summary, ledger, source manifest, and conservation report before repeating work.

## Locate inputs and preserve boundaries

First consult workspace records for the corpus location. Resolve vault symlinks and applicable directory instructions. Do not ask the user to repeat a location already recorded in the workspace.

Keep all corpora, source paths, candidate output, dictionaries, adaptive models, compiler caches, and raw reports in a dedicated directory outside this repository. Use `--work-dir`; do not bypass its path checks. The original notes are read-only during personalization.

Existing task authorization remains valid. Do not repeatedly ask for permission to perform already-authorized learning. A request to optimize one input method does not authorize replacing it, clearing its dictionaries, installing a background job, or uploading notes.

## Run a measured pilot

1. Use `info` and a local query to establish the actual native mode. Training is currently verified only on macOS 27.2, Simplified Chinese full pinyin.
2. Use `prepare` with an explicit source and external work directory. Use `--previous` for incremental preparation.
3. Use `evaluate --label baseline`. The evaluator must not accept candidates, and persisted-state changes invalidate an isolated read-only comparison.
4. Review baseline errors against their source context. Exclude uncertain spelling, authorship, and polyphonic readings. Write approved IDs to an external JSON array.
5. Use `train` for a bridge-profile experiment or `deploy` for shared-lexicon registration. Begin with `--reviewed-ids ... --limit 12`. A running SCIM writer requires a quiet input period and explicit authorization for `--quiesce-input-method`; the flag briefly selects ABC, stops the current user's service, and restores the previous source. Back up before and after coordination. Never replace failed selection with a blind space or pasted Chinese text.
6. Evaluate again in a new process. Compare trained expressions, held-out expressions, ordinary controls, and regressions. Expand only when the observed gains justify it. Keep batches at or below 30 and respect capacity checks.

Private mode is suitable for selection preflight, but it can hide personalized rankings. Do not use it to measure learning gains. See [the evaluation trap and capacity recovery](docs/how-it-works-and-pitfalls.md).

The bridge's adaptive model is not the GUI-container model. Do not copy files into protected app data, bypass privacy controls, or claim identical GUI rankings. After deployment, count actual persisted reading/surface pairs; a successful native commit can still be filtered out of the shared lexicon.

If an approval reviewer rejects a live deployment, do not reduce the batch or change execution routes to bypass it. Complete read-only work and obtain the requested specific approval before retrying.

## Verify the actual typing path when needed

The optional `appkit-probe` opens its own window. Use it only when desktop interaction is authorized, during a quiet input period, with an already-verified synthetic phrase. It clears inherited composition and restores the previous input source and foreground app. Do not send keystrokes to the user's active document.

## Finish and report

Record the corpus boundaries, actual sample counts, baseline and final accuracy, regressions, persistence scope, skipped cases, and original-word conservation. Distinguish phrase memorization from improvement on new text. Do not claim neural-weight training, iPhone transfer, reboot persistence, or public-API support without evidence.

For shareable reports, include aggregate results and synthetic examples only. Keep raw evidence outside the repository. Follow [privacy and release checks](docs/privacy-and-release.md) before preparing a public tree. Commit or publish only when separately requested.

## Full-corpus addition when original words must stay

Read [the full-diary dictionary workflow](docs/full-diary-dictionary.md). Do not force thousands of phrases into the capped learned lexicon. `supplement` archives all source notes and prepares a separate add-only text replacement plan. It is broader automatic extraction; do not present it as the reviewed replay cohort.

Back up both stores before deployment. Text replacements can synchronize private derived text through the user's Apple Account. Obtain specific authorization for that behavior before `deploy-replacements --allow-cloud-sync`; ordinary local-learning authorization does not cover it. Preserve occupied codes and use the recorded alternative codes for conflicts. Confirm original identifiers and pairs, all requested additions, unchanged source hashes, and both database integrity checks. Report registration separately from GUI prediction quality and cloud delivery.
