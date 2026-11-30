# Add a full diary supplement without evicting existing words

The verified add-only deployment placed **9,235 unique Chinese words and phrases from all 96 source notes** in Apple's text replacement store. The original **9 text replacements and 2,936 learned reading/surface pairs remained present**. The final text replacement count was 9,244.

This outcome is dictionary registration. It is separate from the bridge-model experiment and does not establish improved GUI sentence prediction.

## Why use a second store?

The adaptive phrase lexicon evicted old entries during bulk learning near 3,000 records. Continuing to replay thousands of diary expressions would conflict with the requirement to keep existing words.

Apple provides a Chinese user dictionary through Text Replacements. It supports Simplified Chinese Pinyin and can synchronize entries to devices signed in to the same Apple Account. The user explicitly authorized this possibility before deployment. [Apple: Chinese user dictionary](https://support.apple.com/en-in/guide/chinese-input-method/cim165f83982/mac)

The separate store avoids adding thousands of records to the capped adaptive lexicon. Text replacement maps an explicit code to fixed text. It does not fine-tune neural weights or teach arbitrary new sentences.

## Preparation and coverage

The supplement workflow archives every selected Markdown file byte for byte in a private external directory. It verifies source hashes afterward. Apple's local `NLTokenizer` supplies Chinese word tokens of 2–12 characters. Consecutive Chinese spans of 4–20 characters supply phrases. The union contains 9,235 unique targets in this corpus.

All 96 notes were processed, including older notes. This does not mean every paragraph or every possible substring became an input entry. English, single characters, long paragraphs, and Markdown remain in the private source archive. Unlike the conservative replay cohort, this broader extraction includes headings and other source text. It is automatic extraction, not individual editorial review. Typos, copied text, and ambiguous pronunciation can remain.

Each target receives untoned full pinyin. When a code is already occupied or multiple targets have the same pinyin, the original mapping stays unchanged. An alternative code adds `zz` and eight deterministic letters derived from the target hash. There were **162 alternative codes** in this deployment. Their private mapping is in `conflicts.json`; they require that alternative code and are not ordinary full-pinyin aliases.

## Backups and deployment

The pre-deployment backup contains a consistent SQLite snapshot of the shared learned lexicon, the bridge adaptive model, and a separate consistent snapshot of the text replacement database. Both databases passed integrity checks. The protected GUI-container adaptive model was not backed up or modified.

A 12-entry pilot verified that the native service accepted additions and retained original entries. The remaining 9,223 entries were added in batches of at most 100 through Apple's `KeyboardServices` client. The helper never submits removals or modifications. It does not write training rows directly into Apple's database.

The Python wrapper verifies actual persisted pairs after every batch. It also checks the original replacement identifiers, shortcuts, and phrases. It stops if registration fails or a concurrent change invalidates conservation. Native completion returned an error-domain object with code zero on this machine; persisted registration, rather than the mere presence of that object, determined success.

A final check found all 9,235 supplement pairs, all 9 original replacements, and all 2,936 learned pairs. Source and archive hashes matched. A post-deployment replacement snapshot was also retained. The application-facing `NSSpellChecker.userReplacementsDictionary` independently returned all 9,235 supplement mappings, with 9,244 total entries. This check opened no window. Cloud delivery to another device was not measured.

## Reproduce with your own corpus

These commands prepare private artifacts outside the checkout:

```sh
ime-personalizer supplement \
  --source /path/to/markdown-notes --work-dir ../ime-private/supplement-01
```

Inspect `supplement-summary.json`, `additions.json`, and `conflicts.json`. `Text Substitutions.plist` is an import artifact; preparation alone does not activate it. Before deployment, review the generated entries and the synchronization implications.

After explicit authorization for possible Apple Account synchronization:

```sh
ime-personalizer deploy-replacements \
  --work-dir ../ime-private/supplement-01 --allow-cloud-sync
```

The tested private API scope is macOS 27.2. No system service restart or global defaults replacement is required. The receipt distinguishes requested additions from verified registration. A repeated completed deployment is rejected so its backup and receipt cannot be overwritten.

## Recovery and limits

Keep the private backups and receipts. A backup preserves evidence and a recovery source; it is not a promise of one-click cloud rollback. Restoring an entire old database while a synchronization service is active can overwrite newer user changes or conflict with cloud state. Recovery should identify only the entries added by this run and use the native service under a new explicit recovery instruction.

The repository contains the method and aggregate counts only. Private dictionaries, archives, codes, and source paths remain outside it. See [privacy checks](privacy-and-release.md) and [the separate bridge results](results.md).
