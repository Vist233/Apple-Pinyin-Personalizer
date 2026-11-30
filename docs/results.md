# Measured results

The score table describes one local before/after experiment in a **bridge-specific adaptive profile**. It does not measure the active GUI input method. The GUI-container model is separate; only the learned phrase lexicon is shared. The source corpus is private and is not distributed. This is a reproducible evaluation method, not a public benchmark dataset or a randomized controlled study.

## Final comparison

| Group | Samples | Correct before | Correct after | Accuracy before | Accuracy after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seen corpus | 3,440 | 2,869 | 3,226 | 83.40% | 93.78% |
| Held-out corpus | 1,786 | 1,438 | 1,443 | 80.52% | 80.80% |
| Synthetic everyday controls | 50 | 50 | 50 | 100.00% | 100.00% |
| Reviewed replay targets, a subset of the seen corpus | 392 | 0 | 391 | 0.00% | 99.74% |

Seen-corpus character error rate decreased from 0.029470 to 0.011051. Held-out character error rate decreased from 0.037118 to 0.036523.

The seen corpus contained **417 improvements and 60 regressions**. The net gain was 357 correct first choices, or 10.38 percentage points. The held-out gain was five correct first choices, or 0.28 percentage points.

## What was actually replayed

The tool did not replay every source sentence. It selected 392 reviewed short expressions whose initial first candidate was wrong. Longer or uncertain targets were deferred. A 12-expression pilot was followed by staged expansion and a small repair pass after original-word conservation recovery.

After the final process exited, a new native process correctly ranked 391 of those 392 replay targets first. Its bridge adaptive model remained in place. An early disk-snapshot conservation check was later invalidated by a still-running GUI writer. The subsequent shared deployment used a fresh baseline after confirmed writer exit; see the separate result below.

## System-facing deployment and preservation

After explicit authorization and confirmed writer exclusion, 100 reviewed expressions were committed through the native engine. **96 were registered in the shared lexicon, adding 95 new pairs**. All **2,841 pairs** in the quiesced live-user baseline remained; the resulting store contained **2,936 pairs**. Four expressions were filtered out by the native engine despite successful commits. They were not forced into storage.

A later full-diary supplement added **9,235 fixed word/phrase mappings** to the separate text replacement store. All **9 original replacements and 2,936 learned pairs** remained. There were **162 alternative codes** for collisions. All 96 source files were archived and their hashes remained unchanged. See [the coverage and backup protocol](full-diary-dictionary.md). Cloud delivery and GUI prediction quality were not measured.

## Evaluation configuration

- Platform: macOS 27.2, Apple Silicon.
- Input method: Apple's built-in Simplified Chinese full pinyin.
- Personal ranking visible; completion candidates disabled in the headless evaluator.
- No preceding document context in the benchmark queries.
- File-level holdout, with exact and substring target overlap removed.
- First candidate must match the full target string exactly.
- Evaluation did not accept candidates; learning-file fingerprints remained unchanged during the final evaluation.
- Synthetic ordinary controls are available in [the control fixture](../examples/controls.json).

The historical run used date-ordered source files for its file-level split. Source filtering was conservative and included manual review of replay targets. Other corpora, partitions, preferences, or OS versions will produce different numbers.

## Interpretation and limits

The strong result is retention of repeated expressions through native selection feedback. The small held-out gain does not establish broad language improvement. The 60 seen-corpus regressions show why a net score alone is insufficient.

The ordinary control group is small. Its perfect score cannot establish that every kind of ordinary input is unchanged. Near-duplicate semantics can remain despite text-overlap filtering. The before/after design can also be affected by order and pre-existing personalization.

New-process persistence was checked for the bridge profile. An independent AppKit smoke test checked a real conversion path; it did not prove bridge-to-GUI model transfer. System-reboot persistence, iPhone behavior, cross-device model synchronization, and long-term retention were not measured.

The experimental AppKit smoke test completed a Chinese conversion. The later packaged GUI launcher compiled but returned `test_window_not_active` in its final validation environment. Its GUI conversion result is therefore inconclusive; the passing headless checks and measured corpus results do not depend on that launcher.

## Evidence available in this repository

[results.json](results.json) contains the numeric aggregate. [The native bridge](../native/engine.m), [the evaluator](../src/apple_input_personalization/evaluation.py), and [the tests](../tests/test_workflow.py) provide the method and invariants.

Raw phrases, source filenames, individual reading/surface pairs, personal model files, and logs remain outside this repository. Their absence protects the source owner's privacy and limits independent reproduction of this exact score. A new user can reproduce the procedure with their own local corpus.
