"""Keep runtime artifacts outside the source tree and preserve existing words."""

import hashlib
import json
import re
import shutil
import sqlite3
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
LEXICON = Path.home() / "Library/Dictionaries/DynamicPhraseLexicon_zh_Hans.db"
MODEL = Path.home() / "Library/LanguageModeling/zh_Hans-dynamic.lm"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def external_directory(path):
    resolved = path.expanduser().resolve()
    if resolved == REPOSITORY or REPOSITORY in resolved.parents:
        raise ValueError("Runtime data must stay outside the repository, including through symlinks")
    # Installed wheels cannot infer the checkout from __file__. Inspect destination
    # ancestors so the same boundary holds when the CLI runs from another directory.
    for candidate in (resolved, *resolved.parents):
        project = candidate / "pyproject.toml"
        if project.is_file() and (candidate / "native/engine.m").is_file():
            if re.search(r'name\s*=\s*["\']apple-input-personalization["\']', project.read_text(encoding="utf-8")):
                raise ValueError("Runtime data must stay outside the source checkout")
    if resolved.exists() and any(resolved.iterdir()) and not (resolved / ".ime-workdir").exists():
        raise ValueError("Use an empty dedicated work directory, not an existing general-purpose folder")
    resolved.mkdir(parents=True, exist_ok=True)
    resolved.chmod(0o700)
    (resolved / ".ime-workdir").touch(exist_ok=True)
    return resolved


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint():
    files = {"lexicon": checksum(LEXICON)} if LEXICON.exists() else {}
    if MODEL.exists():
        files.update({"model/" + path.name: checksum(path)
                      for path in MODEL.iterdir() if path.is_file()})
    return files


def lexicon_pairs(path=None):
    path = path or LEXICON
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as connection:
        return set(connection.execute("SELECT Reading,Surface FROM Words"))


def backup_profile(destination):
    """Back up shared lexicon and bridge model; this is not a GUI-container backup."""
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    with sqlite3.connect(f"file:{LEXICON}?mode=ro", uri=True) as source:
        with sqlite3.connect(destination / "lexicon.db") as target:
            source.backup(target)
    if MODEL.exists():
        shutil.copytree(MODEL, destination / "model")
    write_json(destination / "scope.json", {"shared_lexicon": True, "bridge_adaptive_model": True,
                                             "gui_container_adaptive_model": False})
    manifest = {path.relative_to(destination).as_posix(): checksum(path)
                for path in destination.rglob("*") if path.is_file()}
    write_json(destination / "manifest.json", manifest)
    return destination


def preserve_original_words(backup):
    original = lexicon_pairs(backup / "lexicon.db")
    missing = original - lexicon_pairs()
    if not missing:
        return {"original_words_preserved": True, "restored_after_eviction": False}
    # Roll back this run's lexicon changes transactionally, without guessing its schema.
    # Retain the separately stored adaptive language model and stop further training.
    with sqlite3.connect(f"file:{backup / 'lexicon.db'}?mode=ro", uri=True) as source:
        with sqlite3.connect(LEXICON) as target:
            source.backup(target)
    if not original.issubset(lexicon_pairs()):
        raise RuntimeError("Lexicon restoration failed; retain the backup and stop")
    return {"original_words_preserved": True, "restored_after_eviction": True,
            "evicted_original_count": len(missing)}
