"""Command-line entry point. Private artifacts require an external work directory."""

import argparse
import json
from pathlib import Path

from .corpus import prepare
from .appkit import probe
from .evaluation import evaluate
from .native import Engine
from .storage import external_directory
from .training import deploy, train
from .supplement import prepare_supplement
from .replacements import entries, deploy_replacements


def parser():
    result = argparse.ArgumentParser(description="Local personalization for Apple's Simplified Chinese Pinyin input")
    commands = result.add_subparsers(dest="command", required=True)
    for name in ("prepare", "supplement", "deploy-replacements", "evaluate", "train", "deploy", "query", "info", "appkit-probe"):
        command = commands.add_parser(name)
        command.add_argument("--work-dir", type=Path, required=True)
        if name in ("prepare", "supplement"):
            command.add_argument("--source", type=Path, required=True)
            if name == "prepare":
                command.add_argument("--previous", type=Path)
        elif name == "deploy-replacements":
            command.add_argument("--allow-cloud-sync", action="store_true")
        elif name == "evaluate":
            command.add_argument("--label", required=True)
        elif name in ("train", "deploy"):
            command.add_argument("--reviewed-ids", type=Path, required=True)
            command.add_argument("--label", required=True)
            command.add_argument("--limit", type=int, default=12)
            command.add_argument("--quiesce-input-method", action="store_true")
        elif name in ("query", "appkit-probe"):
            command.add_argument("--pinyin", required=True)
            command.add_argument("--target", default="", required=name == "appkit-probe")
    return result


def main():
    arguments = parser().parse_args()
    if arguments.command in ("prepare", "supplement"):
        source = arguments.source.expanduser().resolve(strict=True)
        destination = arguments.work_dir.expanduser().resolve()
        if source == destination or source in destination.parents:
            raise ValueError("Put the work directory outside the source corpus")
    work = external_directory(arguments.work_dir)
    if arguments.command == "prepare":
        value = prepare(arguments.source, work, arguments.previous)
    elif arguments.command == "supplement":
        value = prepare_supplement(arguments.source, work, {(s, p) for _, s, p in entries()})
    elif arguments.command == "deploy-replacements":
        value = deploy_replacements(work, arguments.allow_cloud_sync)
    elif arguments.command == "evaluate":
        value = evaluate(work, arguments.label)
    elif arguments.command == "train":
        value = train(work, arguments.reviewed_ids, arguments.label, arguments.limit, arguments.quiesce_input_method)
    elif arguments.command == "deploy":
        value = deploy(work, arguments.reviewed_ids, arguments.label, arguments.limit, arguments.quiesce_input_method)
    elif arguments.command == "appkit-probe":
        value = probe(work, arguments.pinyin, arguments.target)
    else:
        with Engine(work, arguments.command) as engine:
            sample = {"pinyin": arguments.pinyin, "target": arguments.target} if arguments.command == "query" else None
            value = engine.request(arguments.command, sample)
    print(json.dumps(value, ensure_ascii=False, indent=2))
    if arguments.command == "appkit-probe" and not value.get("success"):
        raise SystemExit(1)
