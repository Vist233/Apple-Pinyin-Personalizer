"""Check the complete source tree, not just Git-tracked files, before sharing."""

import json
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".dat", ".log", ".jsonl", ".pyc", ".pyo", ".whl"}
PATTERNS = {
    "user_home_path": re.compile(r"/Users/[A-Za-z0-9._-]+/"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "credential_token": re.compile(r"\b(?:sk|ghp|github_pat)[-_][A-Za-z0-9_]{20,}"),
    "cloud_access_key": re.compile(r"\bAKIA[A-Z0-9]{16}\b"),
    "private_key": re.compile(r"-{5}BEGIN (?:[A-Z]+ )?PRIVATE KEY-{5}"),
}


def main():
    findings = []
    count = 0
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT)
        if ".git" in relative.parts and path.name != "config":
            continue
        count += 1
        if path.suffix in FORBIDDEN_SUFFIXES or path.name.startswith(".env") or ".venv" in relative.parts or "__pycache__" in relative.parts:
            findings.append({"file": str(relative), "reason": "private_runtime_artifact"})
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeError:
            findings.append({"file": str(relative), "reason": "unexpected_binary"})
            continue
        for name, pattern in PATTERNS.items():
            if pattern.search(text):
                findings.append({"file": str(relative), "reason": name})
        if path.suffix == ".md":
            for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
                if "://" in target or target.startswith("#"):
                    continue
                local = unquote(target.split("#", 1)[0])
                if local and not (path.parent / local).exists():
                    findings.append({"file": str(relative), "reason": "broken_local_link", "target": local})
    print(json.dumps({"files_checked": count, "findings": findings}, indent=2))
    raise SystemExit(bool(findings))


if __name__ == "__main__":
    main()
