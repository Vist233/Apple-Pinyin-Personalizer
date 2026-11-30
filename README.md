# Apple Pinyin Personalizer

[中文](README.zh-CN.md)

**Add a private diary dictionary to Apple's Chinese input method while retaining existing words; measure native Pinyin replay separately.** The tool enters pinyin into a native bridge, selects reviewed Chinese text, and measures that bridge's later predictions. A separate deployment command verifies what actually reached the lexicon shared with the system input method.

In one private **bridge-profile** evaluation, first-choice accuracy on the seen corpus rose from **83.40% to 93.78%**. The held-out gain was much smaller: **80.52% to 80.80%**. These are not measurements of the active GUI input method's rankings. Its adaptive model uses a separate app-container namespace.

The checked system-facing result is **96 of 100 reviewed expressions present in the shared lexicon, with 95 net new pairs**. Every word pair in the quiesced pre-deployment baseline remained present. This is native selection feedback and lexicon deployment, not a supported model-weight fine-tuning API.

A full-corpus deployment also added **9,235 unique words and phrases from all 96 notes** to the separate text replacement store. The original **9 replacements and 2,936 learned word pairs remained present**. Possible Apple Account synchronization was explicitly authorized. **162 conflicts use alternative codes**, so they do not overwrite occupied pinyin mappings. [Coverage, backups, and limits](docs/full-diary-dictionary.md).

## Results

| Evaluation group | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| Seen corpus, 3,440 phrases | 2,869 correct | 3,226 correct | +10.38 percentage points |
| Held-out corpus, 1,786 phrases | 1,438 correct | 1,443 correct | +0.28 percentage points |
| Everyday synthetic controls, 50 phrases | 50 correct | 50 correct | No observed regression in this small control set |
| Reviewed replay targets, 392 phrases | 0 first-choice matches | 391 first-choice matches | Strong retention of selected expressions |

There were also **60 regressions among previously correct seen phrases**, alongside 417 improvements. The bridge result supports better recall of repeated expressions in that profile. It does not establish broad improvement in unseen writing or equivalent GUI scores.

See [the measured results and protocol](docs/results.md) and [the machine-readable aggregate](docs/results.json). The private corpus, model files, personal dictionaries, and raw logs are not included.

## What this project does

- Reads a selected Markdown corpus without modifying it.
- Converts eligible Chinese spans to pinyin and keeps source references outside this repository.
- Records a baseline with personal ranking enabled, without accepting candidates.
- Replays reviewed errors for bridge experiments, or selected expressions for shared-lexicon deployment.
- Checks original-word retention and evaluates new native processes.
- Supports incremental preparation from an earlier run's source manifest.

Runtime conversion stays on the Mac. The tool has no model API, API key, network client, telemetry, background service, or replacement keyboard. Installing its Python dependency is a separate download step. Apple's system services retain their own behavior.

## Compatibility

The bridge learning path and shared-lexicon storage checks were verified on **macOS 27.2, Apple Silicon, Simplified Chinese full pinyin**. It uses private `CoreChineseEngine` APIs, so it is an experimental local tool. Other macOS versions need a compatibility probe. Active-GUI ranking, iPhone personalization, and cross-device model synchronization are not established.

Requirements: Python 3.10 or later, `pypinyin` 0.55.0, and an existing Apple Command Line Tools installation with Clang. The optional AppKit probe also uses Swift. No OS or developer-tool update is part of this workflow.

## Full-corpus supplement

Use `supplement --source /path/to/notes --work-dir ../ime-private/supplement-01` to archive notes and prepare an additive dictionary. After inspecting the plan and explicitly authorizing possible Apple Account synchronization, use `deploy-replacements --work-dir ../ime-private/supplement-01 --allow-cloud-sync`. Preparation alone changes no active dictionary. See [the complete workflow](docs/full-diary-dictionary.md).

## Replay quick start

Create the environment and runtime directories **outside the checkout**:

```sh
python3 -m venv ../ime-venv
../ime-venv/bin/python -m pip install .
../ime-venv/bin/ime-personalizer info --work-dir ../ime-private/probe
```

Prepare a corpus and record its baseline:

```sh
../ime-venv/bin/ime-personalizer prepare \
  --source /path/to/markdown-notes --work-dir ../ime-private/run-01
../ime-venv/bin/ime-personalizer evaluate \
  --work-dir ../ime-private/run-01 --label baseline
```

Review the baseline errors, their source context, spelling, and pinyin. Put the approved sample IDs in an external JSON array, such as `../ime-private/reviewed-ids.json`. Then run a small pilot:

```sh
../ime-venv/bin/ime-personalizer deploy \
  --work-dir ../ime-private/run-01 \
  --reviewed-ids ../ime-private/reviewed-ids.json --label pilot --limit 12 \
  --quiesce-input-method
../ime-venv/bin/ime-personalizer evaluate \
  --work-dir ../ime-private/run-01 --label after-pilot
```

Deployment changes shared native learning state. Close unfinished composition first. When explicitly authorized, `--quiesce-input-method` briefly selects an already-enabled ABC source, stops the current user's native input service, and restores the previous source afterward. This is necessary because a still-running service can overwrite external learning with cached state.

The tool backs up state before service coordination and again after the writer is quiet. A batch is limited to 30 phrases and must leave lexicon headroom. The result distinguishes committed text from expressions actually registered. Stop if ordinary input gets worse or conservation fails. Use `train` instead of `deploy` for a baseline-filtered bridge experiment; do not interpret its score as a GUI score.

For changed or new notes, prepare a new run with `--previous ../ime-private/run-01`. This excludes known targets and unchanged files; it does not retrain an entire collection on every invocation.

## Why the approach works

Apple documents that selecting a different Chinese candidate can move it to the front on a later conversion. This project supplies that feedback through the same local engine used by the system input method. [Apple's candidate-frequency documentation](https://support.apple.com/zh-hans/guide/chinese-input-method/cim21aa5fa50/mac) supports the mechanism; the results above come from this project's local experiment.

The full explanation is in [How it works, the process, and the pitfalls](docs/how-it-works-and-pitfalls.md). It covers the private-mode evaluation trap, physical key events, document context, persistence, and automatic lexicon eviction.

## For AI assistants

Start with [SKILL.md](SKILL.md). It explains how to locate an already-recorded corpus, respect existing authorization, keep private artifacts outside the repository, run a bounded pilot, and report both gains and regressions.

## Validation

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
  ../ime-venv/bin/python -m unittest discover -s tests -v
```

Set `RUN_NATIVE_TESTS=1` to include the read-only macOS integration test. It verifies that querying, failed preflight, and invalid requests leave persisted learning files unchanged. Run it during a quiet input period.

The optional `appkit-probe` command opens a dedicated test window and restores the previous input source and foreground app. It uses physical key-event objects sent only to its own text view. It does not post global keystrokes. Run it only when desktop interaction is authorized.

If the diagnostic cannot acquire its own window's focus, it returns `test_window_not_active` and exits without typing. The packaged launcher reached this guard during validation; that is an inconclusive GUI result, not a conversion pass. Headless learning and evaluation do not depend on it. The separate experimental AppKit smoke test is described in the results protocol.

## Scope and data handling

The replay workflow does not import text replacements. The separate replacement command requires possible-cloud-sync consent. Neither workflow edits model weights, resets dictionaries, or writes training rows directly into Apple's database. A conservation failure can roll back this run's lexicon side effects only while writer exclusion still holds. A restarted writer causes a stop for inspection instead of an unsafe overwrite. The GUI-container model is not copied or modified by this tool.

Work directories must be dedicated external directories. They contain sensitive text and learning-state backups. The repository contains source code, synthetic examples, aggregate results, documentation, and an AI skill only. See [privacy and release checks](docs/privacy-and-release.md).

MIT licensed. This project is independent of Apple.
