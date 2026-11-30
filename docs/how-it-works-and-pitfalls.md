# How native Chinese input personalization works

## The fundamental mechanism

The useful operation is **supervised conversion replay**: supply pinyin, inspect Apple's candidates, select the intended Chinese text, complete the conversion, and test a later prediction. A corpus supplies examples of the user's expressions and their intended output.

Apple documents candidate-frequency adaptation: choosing another Chinese candidate can make it appear first on a later conversion. That provides a mechanism for personalization. It does not provide a public API for importing a document and fine-tuning a model. [Apple: Chinese input settings and frequency adjustment](https://support.apple.com/zh-hans/guide/chinese-input-method/cim21aa5fa50/mac)

Three different kinds of state matter:

| State | Role | What it does not establish |
| --- | --- | --- |
| Text replacements | Explicit shortcut-to-text substitutions | A change to normal sentence prediction |
| Learned phrase lexicon | Stores learned readings and surfaces | Unlimited storage or retention of every old phrase |
| Adaptive language-model files | Influence native candidate preference and context | Access to neural weights or proof of general language improvement |

The experiment changed native adaptive state and observed later ranking changes. It did not train a separate replacement keyboard or a cloud language model.

## The actual conversion path

```mermaid
flowchart LR
    A[Read-only source notes] --> B[Reviewed Chinese phrase and pinyin]
    B --> C[Apple native engine]
    C --> D[Inspect candidates]
    D --> E[Select the intended surface]
    E --> F[Supply committed document context]
    F --> G[Accept conversion and flush native learning]
    G --> H[Query a new process]
```

The prototype loads `CoreChineseEngine.framework` and constructs a `CIMMecabraEngine` for the Simplified Chinese Pinyin source. It uses the engine's own candidates and selection methods. Private calls remain isolated in [the native bridge](../native/engine.m).

For a mismatched sentence, the bridge selects the longest available candidate that matches the remaining target prefix. It continues within that composition until the whole target is selected. It then checks the native committed string against the complete target.

The bridge supplies the resulting left document context, accepts the conversion, performs the observed environment-adjustment step, and flushes native dynamic data. The exact sequence is version-specific. The internal action value used here came from the system's own commit path; it is not a documented public contract.

A dry selection preflight precedes learning. It runs in native private mode so a failed attempt does not add partial feedback. Actual replay follows only after preflight produces the full intended string. A successful preflight still does not prove that the phrase's pronunciation or spelling is appropriate; that requires source review.

## What was built and verified

The work proceeded through these stages:

1. Read Apple's input-method documentation and inspect the installed native components.
2. Load the engine locally and verify its source identifier, script type, candidates, and runtime selectors.
3. Establish a single-word selection probe and verify the changed ranking in a new process.
4. Build a source-traceable corpus, keep a file-level holdout, and record predictions before learning.
5. Replay a 12-phrase pilot. All 12 formerly incorrect first choices became correct in a later process. The small ordinary control set remained unchanged.
6. Expand in stages and evaluate 392 reviewed short expressions.
7. Detect automatic removal of older lexicon entries, restore the original lexicon, retain the trained adaptive model, and repair the small set of expressions that still needed explicit phrase entries.
8. Run the complete final comparison, check original-word conservation, and package a corpus-free tool.

A separate AppKit smoke test observed marked pinyin composition and committed Chinese text through physical key-event objects. This verifies an actual system typing path in addition to headless native ranking. It does not prove cross-device transfer or persistence after a system reboot.

## Pitfalls that changed the implementation

### 1. Text replacement is a different intervention

Shortcut expansion is useful, but it does not answer whether ordinary pinyin ranking has improved. Keep it separate from the primary experiment. Copying a Chinese paragraph into a text field also bypasses the pinyin-to-candidate selection signal.

### 2. Internal script enums are not Carbon script codes

An early probe used a plausible numeric script code from a different API family and obtained traditional candidates. The working engine used its own preference-derived script type. Check actual returned characters and input-method type; do not reuse an enum value because its name sounds relevant.

### 3. Private mode can hide the result being measured

A new-process query initially appeared to show no learning. The query had enabled private mode, which hid personalized candidates. With personalization visible, the selected word moved to the first position.

Evaluation therefore leaves personal ranking enabled but never accepts a candidate. Before and after each evaluation, the harness compares persisted learning-file fingerprints. This distinguishes a read-only measurement from an additional training pass.

### 4. A selected surface is not the complete document state

A real input method receives feedback about text that reached the document and the text around the caret. A headless replay that omits this context can leave incomplete or misleading state.

Check the full native committed string. Supply the committed document context. Finalize the conversion through the engine's normal path. Do not infer success from a return value or a changed file timestamp alone.

### 5. Synthetic Unicode insertion can bypass the IME

An AppKit test initially inserted literal Latin letters while claiming that events were handled. A handled event only proves that a component consumed it.

The successful test used `CGEvent` objects with physical virtual-key codes, converted them to `NSEvent`, and sent them to its own `NSTextView`. It did not post global keyboard events. A proper `NSApplication` event pump was also needed for window activation and input-method communication.

The packaged diagnostic uses LaunchServices and the standard application lifecycle. It checks ownership of window focus before typing. Its final packaging run reached the focus guard, so only compilation and safe failure were established for that launcher. The earlier experimental smoke test established conversion; these are separate observations.

The public [`NSTextInputContext.handleEvent` interface](https://developer.apple.com/documentation/appkit/nstextinputcontext/handleevent(_:)) routes input events, while [InputMethodKit](https://developer.apple.com/documentation/inputmethodkit) describes the input-method/client structure. Neither document makes arbitrary text insertion equivalent to physical pinyin entry.

### 6. A new text view can inherit unfinished composition

One probe inherited an unfinished pinyin prefix from an input session. That prefix changed the final output even though the requested letters were correct. The packaged probe clears its own composition before entering its test phrase and asserts the complete result.

Run GUI verification during a quiet input period. It briefly activates a dedicated window and then restores the previous input source and foreground app. Corpus replay itself uses the headless route and does not steal keyboard focus.

### 7. Native storage has a capacity cost

Bulk replay triggered automatic lexicon eviction. The engine removed the oldest original entries and renumbered the surviving records. The observed behavior was consistent with a capacity near 3,000 entries, but the exact threshold is not a supported Apple API.

The important invariant is the set of **reading/surface pairs**, not row identifiers, seed values, or total row count. A growing dictionary can still have lost old words.

An early recovery restored a pre-run disk snapshot while retaining the bridge adaptive model. Later inspection showed that a live GUI process still held newer cached state. The early check therefore did not establish durable conservation of the live user dictionary. The corrected deployment took a new baseline after confirmed writer exit and retained every pair in that baseline. Historical snapshots remain available privately; a stale snapshot must not overwrite newer user words.

The packaged workflow uses small batches, a conservative 2,990-entry budget, an external backup, and a conservation check. If native eviction still occurs, it restores this run's original lexicon and stops. Do not remove capacity checks or raise a guessed storage limit to make a benchmark pass.

### 8. Persistence involves more than one asset and process

The learned phrase database and adaptive language-model directory are separate. The command-line bridge uses `~/Library/LanguageModeling`, while the GUI input method uses its app-container model. The GUI dictionary directory is a symlink to the shared dictionary store; its model directory is not a symlink. Consequently, bridge scores cannot be reported as GUI scores. The backup includes the shared lexicon and bridge model, not the privacy-protected GUI-container model. Do not bypass macOS privacy controls to copy it. Text-replacement export is not a backup of those assets.

An already-running input-method process can retain cached state. A recovery operation must account for that process before restoring files. The explicit `--quiesce-input-method` option briefly selects enabled ABC, sends SIGTERM to the current user's SCIM service, uses SIGKILL if it remains alive, and confirms exit before taking the operative baseline. A sent signal is not confirmed exit. The previous input source is restored afterward. Without this authorization, a live writer blocks mutation. Other user applications are not stopped.

### 9. Source text is not automatically a clean target

Personal notes can contain transcription mistakes, unfinished thoughts, copied articles, generated responses, mixed English, and ambiguous pronunciations. Pinyin conversion software does not reliably resolve every polyphonic character.

The extractor removes common markup and obvious non-user passages, then emits source references for review. It cannot determine authorship perfectly. The training command requires an external list of reviewed IDs and limits replay to short expressions. Longer and uncertain cases stay out of automatic replay.

### 10. Better recall is not general intelligence

Repeated expressions improved strongly. The held-out corpus improved only slightly. Some previously correct phrases regressed because adaptive preferences can favor a competing homophone or expression.

Report seen, held-out, and ordinary control results separately. Count regressions as well as improvements. New-process retention is evidence of persistence across processes; it is not evidence of reboot survival, iCloud model synchronization, or a universal writing-quality gain.

## Measurement rules

- The first-choice score requires an exact match with the intended Chinese surface.
- Character error rate is Levenshtein distance divided by target Unicode code points.
- Source files are assigned to separate train/holdout groups. Exact and substring overlaps are removed from holdout; semantic similarity is not fully eliminated.
- Evaluate before feedback and after the native training process exits.
- Do not accept a candidate during measurement. Check persisted-state fingerprints.
- Keep a synthetic everyday control group and inspect newly introduced errors.
- Keep raw predictions and source references outside the repository. Publish aggregates only.

See [the full aggregate results](results.md) for the numbers and their limits.

## Full-diary addition without adaptive eviction

Thousands of diary expressions cannot safely be forced into the observed capped learning store. The final full-corpus route used a separate text replacement dictionary, with explicit authorization for possible Apple Account synchronization. It registered 9,235 extracted words and phrases from all 96 source notes while preserving the 9 original replacements and all 2,936 learned pairs. Conflicting codes received 162 alternative mappings. See [the add-only workflow, backups, coverage, and recovery limits](full-diary-dictionary.md).
