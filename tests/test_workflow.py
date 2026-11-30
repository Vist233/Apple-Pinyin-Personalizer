import json
import os
import sqlite3
import subprocess
import signal
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from apple_input_personalization import appkit, corpus, storage, training, service, supplement, replacements
from apple_input_personalization.evaluation import edit_distance
from apple_input_personalization.native import Engine


class WorkflowTests(unittest.TestCase):
    def test_additive_plan_keeps_occupied_shortcuts_and_disambiguates_homophones(self):
        plan, conflicts = supplement.dictionary_plan(
            {"学习": 3, "你好": 2, "泥好": 1}, {("xuexi", "原来的内容")})
        self.assertIn({'replace': 'nihao', 'with': '你好', 'frequency': 2}, plan)
        self.assertEqual(len({row['replace'] for row in plan}), 3)
        self.assertNotIn('xuexi', {row['replace'] for row in plan})
        self.assertEqual({row['with'] for row in conflicts}, {'学习', '泥好'})

    def test_replacement_import_requires_specific_cloud_consent_before_backup(self):
        with patch.object(replacements, 'backup') as backup:
            with self.assertRaises(ValueError):
                replacements.deploy_replacements(Path('/nonexistent'), False)
            backup.assert_not_called()

    def test_supplement_plan_does_not_duplicate_prior_alternative_codes(self):
        targets = {'你好': 2, '泥好': 1}
        first, _ = supplement.dictionary_plan(targets, set())
        second, _ = supplement.dictionary_plan(targets, {(r['replace'], r['with']) for r in first})
        self.assertEqual(second, [])

    def test_runtime_data_cannot_enter_repository(self):
        with self.assertRaises(ValueError):
            storage.external_directory(storage.REPOSITORY / "private-data")

    def test_symlink_cannot_bypass_repository_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            link = Path(directory) / "alias"
            link.symlink_to(storage.REPOSITORY, target_is_directory=True)
            with self.assertRaises(ValueError):
                storage.external_directory(link / "private-data")

    def test_installed_package_still_recognizes_checkout_boundary(self):
        checkout = storage.REPOSITORY
        with tempfile.TemporaryDirectory() as directory, patch.object(storage, "REPOSITORY", Path(directory)):
            with self.assertRaises(ValueError):
                storage.external_directory(checkout / "private-data")

    def test_existing_non_session_directory_is_not_repermissioned(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "unrelated.txt").write_text("keep")
            with self.assertRaises(ValueError):
                storage.external_directory(path)
            self.assertEqual((path / "unrelated.txt").read_text(), "keep")

    def test_corpus_preserves_sources_and_separates_shared_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            texts = ["今天学习中文。", "明天一起吃饭。", "这个方法很好。", "今天学习中文。周末出去散步。", "晚上早点休息。"]
            for index, text in enumerate(texts):
                (source / f"note-{index}.md").write_text(text)
            before = {path.name: path.read_bytes() for path in source.iterdir()}
            work = storage.external_directory(root / "run")
            corpus.prepare(source, work)
            train = storage.read_json(work / "train.json")
            held = storage.read_json(work / "holdout.json")
            self.assertFalse({row["id"] for row in train} & {row["id"] for row in held})
            self.assertEqual(before, {path.name: path.read_bytes() for path in source.iterdir()})
            second = storage.external_directory(root / "incremental")
            summary = corpus.prepare(source, second, work)
            self.assertEqual(summary["train"] + summary["holdout"], 0)

    def test_incremental_known_ids_survive_multiple_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            note = source / "note.md"
            note.write_text("今天学习中文。")
            first = storage.external_directory(root / "first")
            corpus.prepare(source, first)
            note.write_text("今天学习中文。明天一起吃饭。")
            second = storage.external_directory(root / "second")
            corpus.prepare(source, second, first)
            note.write_text("今天学习中文。明天一起吃饭。晚上早点休息。")
            third = storage.external_directory(root / "third")
            corpus.prepare(source, third, second)
            self.assertEqual([row["target"] for row in storage.read_json(third / "train.json")], ["晚上早点休息"])

    def test_lexicon_rollback_keeps_original_words_and_adaptive_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live = root / "live.db"
            backup = root / "backup"
            backup.mkdir()
            def create(path, pairs):
                with sqlite3.connect(path) as connection:
                    connection.execute("CREATE TABLE Words (Reading BLOB, Surface BLOB)")
                    connection.executemany("INSERT INTO Words VALUES (?,?)", pairs)
            original = [(b"a", b"first"), (b"b", b"second")]
            create(backup / "lexicon.db", original)
            create(live, [(b"c", b"new")])
            model = root / "adaptive.dat"
            model.write_bytes(b"retained model")
            with patch.object(storage, "LEXICON", live):
                result = storage.preserve_original_words(backup)
                self.assertEqual(storage.lexicon_pairs(), set(original))
            self.assertTrue(result["restored_after_eviction"])
            self.assertEqual(model.read_bytes(), b"retained model")

    def test_capacity_guard_stops_before_engine_or_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            storage.write_json(work / "train.json", [{"id":"synthetic", "target":"学习中文", "pinyin":"xuexizhongwen"}])
            storage.write_json(work / "reviewed.json", ["synthetic"])
            (work / "baseline-train.jsonl").write_text(json.dumps({"id":"synthetic", "correct":False}) + "\n")
            with patch.object(training.platform, "mac_ver", return_value=("27.2", (), "")), \
                 patch.object(training, "lexicon_pairs", return_value=set(range(2990))), \
                 patch.object(training, "Engine") as engine, patch.object(training, "backup_profile") as backup:
                with self.assertRaises(RuntimeError):
                    training.train(work, work / "reviewed.json", "pilot")
                engine.assert_not_called()
                backup.assert_not_called()

    def test_character_metric_counts_insertions_and_substitutions(self):
        self.assertEqual(edit_distance("今天学习", "明天学习中文"), 3)

    def test_gui_timeout_terminates_only_its_recorded_helper(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            def execute(command, **_):
                if command[0] == "open":
                    (work / "appkit-result.json.pid").write_text("123456")
                    raise subprocess.TimeoutExpired(command, 20)
                return subprocess.CompletedProcess(command, 0)
            with patch.object(appkit, "resource", return_value=Path("synthetic.swift")), \
                 patch.object(appkit.subprocess, "run", side_effect=execute), \
                 patch.object(appkit.subprocess, "check_output", return_value='{"pid":17,"input_source":"synthetic"}'), \
                 patch.object(appkit.os, "kill") as terminate:
                with self.assertRaises(subprocess.TimeoutExpired):
                    appkit.probe(work, "xuexizhongwen", "学习中文")
                terminate.assert_called_once_with(123456, appkit.signal.SIGTERM)
                self.assertFalse((work / "appkit-result.json.pid").exists())

    def test_term_is_not_mistaken_for_confirmed_writer_exit(self):
        with patch.object(service, "running_pids", side_effect=[{77}, {77}, set(), set()]), \
             patch.object(service.os, "kill") as stop, patch.object(service.time, "sleep"):
            service.stop_writer()
            self.assertEqual(stop.call_args_list, [unittest.mock.call(77, signal.SIGTERM), unittest.mock.call(77, signal.SIGKILL)])

    def test_source_is_restored_when_exclusive_operation_fails(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(service, "Engine") as native, \
             patch.object(service, "stop_writer"):
            controller = native.return_value.__enter__.return_value
            controller.request.side_effect = [{"identifier":"previous"}, {"selected":True},
                                              {"identifier":"com.apple.keylayout.ABC"},
                                              {"selected":True}, {"identifier":"previous"}]
            with self.assertRaisesRegex(ValueError, "synthetic failure"):
                with service.exclusive_profile(Path(directory), True):
                    raise ValueError("synthetic failure")
            self.assertIn(unittest.mock.call("source-select", {"identifier":"previous"}), controller.request.call_args_list)

    def test_commit_success_does_not_imply_lexicon_registration(self):
        samples = [{"id":"synthetic", "pinyin":"xuexizhongwen", "target":"学习中文"}]
        self.assertEqual(training.registered_targets(samples, set()), [])


@unittest.skipUnless(os.environ.get("RUN_NATIVE_TESTS") == "1", "explicit read-only macOS integration test")
class NativeReadOnlyTests(unittest.TestCase):
    def test_query_and_failed_preflight_do_not_change_persisted_learning(self):
        with tempfile.TemporaryDirectory() as directory:
            work = storage.external_directory(Path(directory))
            before = storage.fingerprint()
            with Engine(work) as engine:
                self.assertEqual(engine.request("info")["script"], 0)
                query = engine.request("query", {"pinyin":"nihao", "target":"你好"})
                self.assertTrue(query["candidates"])
                plan = engine.request("plan", {"pinyin":"nihao", "target":"完全不同的短句"})
                self.assertFalse(plan["success"])
                with self.assertRaises(RuntimeError):
                    engine.request("query", {"pinyin":"invalid123"})
            self.assertEqual(before, storage.fingerprint())


if __name__ == "__main__":
    unittest.main()
