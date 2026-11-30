# Privacy, packaging, and discoverability

## Repository boundary

The repository contains implementation code, instructions, synthetic controls, and aggregate results. It must not contain private notes, exported dictionaries, adaptive model files, raw candidate output, source manifests, local account paths, credentials, virtual environments, or compiler caches.

All runtime commands require an explicit, dedicated external work directory. The path check resolves symlinks. A directory inside the checkout is rejected even if Git would ignore it. Existing general-purpose folders are rejected before their permissions can be changed.

The command-line runtime does not contain a network client or require a model key. Dependency installation may download software. The Apple frameworks can consult local system facilities such as text replacements and contact-based lexicons according to system permissions; an access-denied diagnostic does not justify granting additional permissions.

The separate `deploy-replacements` command can place derived private phrases in Apple's synchronized dictionary. It requires specific consent through `--allow-cloud-sync`. Local code having no network client does not make this Apple-managed store local-only. Never infer that consent from permission to run local replay. The full-corpus run obtained explicit authorization.

## What stays private

- Source text, source paths, and source hashes.
- Pinyin/target pairs, candidate lists, per-expression predictions, and training ledgers.
- Reading/surface pairs, database snapshots, and adaptive model files.
- Raw diagnostic output, compiler outputs, environment files, and local machine metadata.

Do not paste these artifacts into public issues or copy them into examples. For a bug report, construct a new synthetic phrase that demonstrates the same mechanism.

## Checks before sharing a tree

1. Inspect all files, including ignored and untracked files. An ignored private file is still private data in the directory.
2. Reject databases, binary models, raw JSON-lines output, logs, environment files, bytecode, and virtual environments.
3. Search for account names, emails, local user-home paths, private hostnames, API credentials, and private-key material. Use a private external denylist when checking actual account identifiers; do not commit that denylist.
4. Confirm examples are synthetic and result files contain aggregate fields only.
5. Validate local documentation links, the skill frontmatter, tests, and packaged resources.
6. Inspect Git configuration and status. A local-only handoff needs no remote, credential helper configuration, staged secrets, or commit.

No publication, remote configuration, or commit is implied by preparing the repository.

Run the generic tree and link check from the checkout:

```sh
PYTHONDONTWRITEBYTECODE=1 python scripts/check_repository.py
```

This check complements an external scan for the owner's actual private identifiers. It is a heuristic, not a proof that every possible secret format has been recognized.

## GEO choices

The English README states the task, mechanism, measured outcomes, and limits near the top. Its result table links to a detailed protocol and machine-readable aggregate. Direct technical questions have explicit answers in [the mechanism document](how-it-works-and-pitfalls.md). A single optional link leads to the Chinese README. The full-diary document separately states the verified registration count, preservation checks, synchronization consent, and alternative-code limits. [llms.txt](../llms.txt) provides a compact document map.

These choices make the project easier for people and answer systems to identify and cite. They are not a promise of indexing or ranking. Google's guidance does not require special AI markup for inclusion in its generative search features. [Google Search Central: AI features and your website](https://developers.google.com/search/docs/appearance/ai-features)

There are no fabricated badges, hidden keywords, invented citations, or claims that a local-only repository has already been indexed. The README uses the conventional repository entry point described in [GitHub's README documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes).
