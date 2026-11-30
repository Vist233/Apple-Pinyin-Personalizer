"""Reviewed, bounded native replay with lexicon conservation checks."""

import json
import platform

from .evaluation import load_predictions
from .native import Engine
from .storage import backup_profile, lexicon_pairs, preserve_original_words, read_json, write_json
from .service import assert_quiet, exclusive_profile, running_pids

MAX_BATCH = 30
OBSERVED_LEXICON_BUDGET = 2990


def train(work, reviewed_ids, label, limit=12, quiesce=False):
    if platform.mac_ver()[0].split(".")[:2] != ["27", "2"]:
        raise RuntimeError("Training is verified only on macOS 27.2; probe other versions before adapting the code")
    if not 1 <= limit <= MAX_BATCH:
        raise ValueError("Use batches of 1 to 30 reviewed phrases")
    if not label.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Use a simple alphanumeric label")
    if (work / f"{label}-training.jsonl").exists():
        raise FileExistsError("Training label already exists")
    baseline_path = work / "baseline-train.jsonl"
    if not baseline_path.exists():
        raise ValueError("Run evaluate --label baseline before training")
    baseline = {row["id"]: row for row in load_predictions(baseline_path)}
    reviewed = set(read_json(reviewed_ids))
    trained = set()
    for path in work.glob("*-training.jsonl"):
        trained.update(row["id"] for row in load_predictions(path) if row.get("success"))
    samples = [row for row in read_json(work / "train.json")
               if row["id"] in reviewed and row["id"] not in trained
               and not baseline[row["id"]]["correct"] and len(row["target"]) <= 12]
    samples = samples[:limit]
    capacity = max(0, OBSERVED_LEXICON_BUDGET - len(lexicon_pairs()))
    if len(samples) > capacity:
        raise RuntimeError("Batch would approach native lexicon eviction; reduce the batch or stop")
    if not samples:
        return {"attempted": 0, "accepted": 0, "reason": "no_reviewed_errors"}
    with exclusive_profile(work, quiesce):
        return replay_quiet(work, samples, label)


def replay_quiet(work, samples, label):
    assert_quiet()
    if len(lexicon_pairs()) + len(samples) > OBSERVED_LEXICON_BUDGET:
        raise RuntimeError("Native lexicon changed before exclusive replay; reduce the batch")
    backup = backup_profile(work / "backups" / label)
    accepted = skipped = 0
    failure = None
    try:
        with Engine(work, label) as engine, (work / f"{label}-training.jsonl").open("x", encoding="utf-8") as stream:
            for sample in samples:
                assert_quiet()
                plan = engine.request("plan", sample)
                if not plan.get("success"):
                    record = {"id": sample["id"], "success": False, "reason": "not_selectable"}
                    skipped += 1
                else:
                    result = engine.request("train", sample)
                    record = {"id": sample["id"], "success": result.get("success", False),
                              "native_committed": result.get("native_committed"), "steps": result.get("steps", [])}
                    if not record["success"]:
                        failure = "Native selection differed from its successful preflight"
                    accepted += bool(record["success"])
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                stream.flush()
                if failure:
                    break
    finally:
        if running_pids():
            write_json(work / f"{label}-conservation.json",
                       {"original_words_preserved": None, "status": "concurrent_writer", "backup_retained": True})
            raise RuntimeError("Writer restarted; retain the backup and inspect before any rollback")
        conservation = preserve_original_words(backup)
        write_json(work / f"{label}-conservation.json", conservation)
        assert_quiet()
    if conservation["restored_after_eviction"]:
        raise RuntimeError("Native eviction detected; original words restored; stop and inspect this run")
    if failure:
        raise RuntimeError(failure)
    summary = {"attempted": len(samples), "accepted": accepted, "skipped": skipped, **conservation}
    write_json(work / f"{label}-training-summary.json", summary)
    return summary


def registered_targets(samples, pairs):
    decoded = {(reading.decode("utf-16-le").replace("'", ""), surface.decode("utf-16-le"))
               for reading, surface in pairs}
    return [row["id"] for row in samples if (row["pinyin"].replace("'", ""), row["target"]) in decoded]


def deploy(work, reviewed_ids, label, limit=12, quiesce=False):
    """Deploy reviewed expressions to the shared lexicon, without a GUI-score claim."""
    if platform.mac_ver()[0].split(".")[:2] != ["27", "2"]:
        raise RuntimeError("Shared deployment has only been checked on macOS 27.2")
    if not 1 <= limit <= MAX_BATCH or not label.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Use a simple label and a batch of 1 to 30")
    if (work / f"{label}-training.jsonl").exists():
        raise FileExistsError("Deployment label already exists")
    reviewed = set(read_json(reviewed_ids))
    samples = [row for row in read_json(work / "train.json") if row["id"] in reviewed and len(row["target"]) <= 12][:limit]
    if not samples:
        return {"attempted": 0, "registered": 0}
    with exclusive_profile(work, quiesce):
        original = lexicon_pairs()
        result = replay_quiet(work, samples, label)
        current = lexicon_pairs()
        registered = registered_targets(samples, current)
        result.update(registered=len(registered), not_registered=len(samples) - len(registered),
                      net_new_pairs=len(current - original), ranking_scope="GUI ranking not measured")
        write_json(work / f"{label}-registration.json", {"registered_ids": registered})
        write_json(work / f"{label}-deployment-summary.json", result)
    return result
