"""Traceable Chinese spans, conservative exclusions, and file-level holdout."""

import hashlib
import re
from collections import Counter, defaultdict

from pypinyin import Style, lazy_pinyin

from .storage import checksum, read_json, write_json


def extract(path, source):
    text = path.read_text(encoding="utf-8-sig")
    excluded = Counter()
    samples = []
    fenced = frontmatter = False
    for line_number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line_number == 1 and line == "---":
            frontmatter = True
            continue
        if frontmatter:
            if line == "---":
                frontmatter = False
            continue
        if line.startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced or not line or line.startswith(("#", ">", "|", "![[", "![")):
            excluded["markup_or_code"] += 1
            continue
        if len(line) > 2000 or re.search(r"ChatGPT|Claude said|作为(?:一个)?AI|助手：|你说：", line, re.I):
            excluded["uncertain_authorship"] += 1
            continue
        line = re.sub(r"!?\[\[.*?\]\]", "，", line)
        line = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line)
        line = re.sub(r"https?://\S+|`[^`]*`", "，", line)
        for match in re.finditer(r"[\u4e00-\u9fff]+", line):
            target = match.group()
            if not 4 <= len(target) <= 20:
                excluded["outside_length"] += 1
                continue
            syllables = lazy_pinyin(target, style=Style.NORMAL, strict=True, errors="default")
            if any(not re.fullmatch("[a-z]+", syllable) for syllable in syllables):
                excluded["pronunciation_unresolved"] += 1
                continue
            samples.append({"id": hashlib.sha256(target.encode()).hexdigest()[:16],
                            "target": target, "pinyin": "".join(syllables), "syllables": syllables,
                            "source": str(path.relative_to(source)), "line": line_number,
                            "reviewed": False})
    return samples, excluded


def prepare(source, work, previous=None):
    if (work / "sources.json").exists():
        raise FileExistsError("Use a fresh work directory; existing corpus artifacts are immutable")
    source = source.expanduser().resolve(strict=True)
    if source == work or source in work.parents:
        raise ValueError("Put the work directory outside the source corpus")
    old_hashes = {}
    known_ids = set()
    if previous:
        old_hashes = {row["source"]: row["sha256"] for row in read_json(previous / "sources.json")}
        for name in ("known-ids.json", "train.json", "holdout.json"):
            path = previous / name
            if path.exists():
                rows = read_json(path)
                known_ids.update(rows if name == "known-ids.json" else [row["id"] for row in rows])
    paths = sorted(source.rglob("*.md"))
    occurrences = defaultdict(list)
    manifest = []
    excluded = Counter()
    changed = 0
    for index, path in enumerate(paths):
        if source not in path.resolve().parents:
            excluded["external_symlink"] += 1
            continue
        relative = str(path.relative_to(source))
        sha = checksum(path)
        manifest.append({"source": relative, "sha256": sha})
        if old_hashes.get(relative) == sha:
            continue
        changed += 1
        samples, skipped = extract(path, source)
        excluded.update(skipped)
        for sample in samples:
            if sample["id"] not in known_ids:
                sample["split"] = "holdout" if index % 5 == 3 else "train"
                occurrences[sample["id"]].append(sample)
    train, holdout = [], []
    for rows in occurrences.values():
        training = [row for row in rows if row["split"] == "train"]
        sample = dict((training or rows)[-1])
        sample["frequency"] = len(rows)
        (train if training else holdout).append(sample)
    training_text = [row["target"] for row in train]
    holdout = [row for row in holdout if not any(
        row["target"] in text or text in row["target"] for text in training_text)]
    train.sort(key=lambda row: (-row["frequency"], row["id"]))
    holdout.sort(key=lambda row: row["id"])
    write_json(work / "sources.json", manifest)
    write_json(work / "known-ids.json", sorted(known_ids | set(occurrences)))
    write_json(work / "train.json", train)
    write_json(work / "holdout.json", holdout)
    summary = {"files": len(paths), "changed_files": changed, "train": len(train),
               "holdout": len(holdout), "excluded": dict(excluded)}
    write_json(work / "corpus-summary.json", summary)
    return summary
