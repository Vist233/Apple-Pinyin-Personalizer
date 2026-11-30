"""Measure fresh native predictions without accepting their candidates."""

import json

from .native import Engine, resource
from .storage import fingerprint, read_json, write_json


def edit_distance(left, right):
    row = list(range(len(right) + 1))
    for index, character in enumerate(left, 1):
        following = [index]
        for other_index, other in enumerate(right, 1):
            following.append(min(row[other_index] + 1, following[-1] + 1,
                                 row[other_index - 1] + (character != other)))
        row = following
    return row[-1]


def metrics(rows):
    correct = sum(row["correct"] for row in rows)
    characters = sum(len(row["target"]) for row in rows)
    return {"total": len(rows), "top1_correct": correct,
            "top1_accuracy": correct / len(rows) if rows else None,
            "character_error_rate": sum(row["edit_distance"] for row in rows) / characters if characters else None}


def predictions(engine, samples, destination):
    rows = []
    with destination.open("x", encoding="utf-8") as stream:
        for sample in samples:
            response = engine.request("query", sample)
            candidates = response["candidates"]
            top = candidates[0]["surface"] if candidates else ""
            row = {"id": sample["id"], "target": sample["target"], "pinyin": sample["pinyin"],
                   "top": top, "rank": response["target_rank"], "correct": top == sample["target"],
                   "edit_distance": edit_distance(top, sample["target"])}
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
    return rows


def evaluate(work, label):
    if not label.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Evaluation labels may contain only letters, numbers, hyphens, and underscores")
    names = ("train", "holdout", "controls")
    if any((work / f"{label}-{name}.jsonl").exists() for name in names):
        raise FileExistsError("Evaluation label already exists; use a new label")
    before = fingerprint()
    summary = {}
    with Engine(work, label) as engine:
        for name in names:
            path = resource("examples/controls.json") if name == "controls" else work / f"{name}.json"
            rows = predictions(engine, read_json(path), work / f"{label}-{name}.jsonl")
            summary[name] = metrics(rows)
    summary["persisted_state_changed"] = before != fingerprint()
    write_json(work / f"{label}-summary.json", summary)
    return summary


def load_predictions(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
