# Repository instructions

- Read `SKILL.md` for native IME work and `docs/how-it-works-and-pitfalls.md` before changing the learning path.
- Keep personal corpora, candidate dumps, dictionaries, adaptive models, logs, virtual environments, and compiler outputs outside this directory. Ignoring a private file is not sufficient; do not create it here.
- Use the external work-directory checks for every runtime command. Resolve symlinks before checking paths.
- Keep private Apple API calls isolated in `native/engine.m`. Training is version-gated; selector availability alone does not establish compatibility.
- Do not accept candidates during evaluation. Keep personal ranking enabled and compare persisted-state fingerprints.
- Back up before learning, bound each batch, and verify all original lexicon pairs remain. Stop on conservation failure.
- Distinguish the bridge model from the GUI-container model. Shared-lexicon registration is a separate outcome from either ranking score.
- A live SCIM writer must be coordinated before deployment. Restart it only within explicit authorization; source changes must be restored. Do not mistake a sent signal for confirmed process exit.
- Change the source corpus only when the user explicitly requests source editing.
- Run `python -m unittest discover -s tests -v` with bytecode output disabled. Native integration tests are opt-in and read-only.
- Use synthetic fixtures and aggregate metrics in this repository. Do not copy private failure examples into tests or documentation.
- Keep `README.md` in English, with one optional link to `README.zh-CN.md`.
- Do not create commits, configure remotes, or publish unless requested.
- For full-corpus addition, prefer the independent supplement route over filling the capped learned database. Text replacement deployment requires specific possible-cloud-sync authorization and consistent backups of both stores. Retain original shortcut mappings and identifiers.
