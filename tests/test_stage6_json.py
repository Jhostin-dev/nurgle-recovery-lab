import json
import tempfile
import unittest
from pathlib import Path

from nurgle_recovery_lab.recovery.json_file import recover_object_pairs
from nurgle_recovery_lab.recovery.registry import recover_candidates


class JsonObjectScopeAndRankingTests(unittest.TestCase):
    def test_preserves_repeated_keys_across_records_without_cross_merging(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "records.json"
            damaged = (
                b'{"records"\xff['
                b'{"id":0,"label":\xfe,"base":"synthetic"},'
                b'{"id":\xfd,"label":"item-1","base":"synthetic"},'
                b'{"id":2,"label":"item-2","base":"synthetic"}'
                b"]}"
            )
            path.write_bytes(damaged)
            result = recover_object_pairs(path)
            parsed = json.loads(result["data"].decode("utf-8"))
            self.assertEqual(
                parsed,
                [
                    {"id": 0, "base": "synthetic"},
                    {"label": "item-1", "base": "synthetic"},
                    {"id": 2, "label": "item-2", "base": "synthetic"},
                ],
            )
            self.assertTrue(result["preserves_associations"])
            self.assertEqual(path.read_bytes(), damaged)

    def test_splits_repeated_keys_when_object_braces_are_lost_and_isolates_nested_objects(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "nested.json"
            damaged = (
                b'{"outer":"ok","nested":{"inner":1,"bad":\xff,"other":2},"tail":"end"}'
            )
            path.write_bytes(damaged)
            self.assertEqual(
                json.loads(recover_object_pairs(path)["data"].decode("utf-8")),
                [{"outer": "ok"}, {"inner": 1, "other": 2}, {"tail": "end"}],
            )

            path.write_bytes(b'{"id":0,"label":"a",\xff,"id":1,"label":"b"}')
            self.assertEqual(
                json.loads(recover_object_pairs(path)["data"].decode("utf-8")),
                [{"id": 0, "label": "a"}, {"id": 1, "label": "b"}],
            )

    def test_registry_prefers_higher_coverage_values_when_pairs_drop_most_content(self):
        with tempfile.TemporaryDirectory() as root:
            sandbox = Path(root)
            source = sandbox / "fixtures" / "original" / "sample.json"
            source.parent.mkdir(parents=True)
            source.write_bytes(b'D"case":"synthetic","items":\xdb1,2,3],"active":true}\n')
            report = recover_candidates(source, sandbox / "recovered" / "out", sandbox_root=sandbox)
            selected = next(c for c in report["candidates"] if c["selected_best"])
            self.assertEqual(selected["strategy"], "json-values")
            self.assertEqual(
                json.loads(Path(report["best_candidate"]).read_text(encoding="utf-8")),
                ["synthetic", "items", 2, 3, "active", True],
            )
            self.assertIn("json-object-pairs", {c["strategy"] for c in report["candidates"]})
