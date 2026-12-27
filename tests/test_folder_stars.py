"""Favorite folders are metadata, with no side-effects on file references."""

import json
import tempfile
import unittest

from shanji.storage.workspace import Workspace, validate


def sample(**changes):
    data = dict(
        version=1,
        projects=["客户甲", "客户乙", "客户丙", "内部资料"],
        items=[],
        history=[],
        project=-1,
        tab=0,
        serial=1,
        pinnedIds=[0, 1, 2],
        usedIds=[],
        mod="Shift",
    )
    return {**data, **changes}


class FolderStars(unittest.TestCase):
    def test_legacy_compatible_and_independent_from_three_pins(self):
        original = sample()
        self.assertEqual(validate(original), 0)
        self.assertNotIn("folderStars", original)
        self.assertEqual(validate(sample(folderStars=[3, 0, 2, 1])), 0)

    def test_write_rejected_and_load_repairs_only_bad_ids(self):
        for value, expected in [
            (True, []),
            (None, []),
            ("0", []),
            ({}, []),
            ([False, 2, 0, 1.0, True, 2, [], {}, -2, "1", 8, 3], [2, 0, 3]),
        ]:
            with self.subTest(value=value):
                data = sample(folderStars=value)
                with self.assertRaisesRegex(ValueError, "folder favorite"):
                    validate(data)
                self.assertEqual(validate(data, recover=True), 1)
                self.assertEqual(data, sample(folderStars=expected))
                self.assertEqual(validate(data, recover=True), 0)

    def test_commit_logs_totals_only_and_bad_input_preserves_previous_commit(self):
        raw = sample(
            folderStars=[3],
            serial=3,
            items=[
                dict(id=1, p=0, k="file", t="内部测例-原件.pdf", star=True),
                dict(id=2, p=1, k="text", t="保密正文", star=True),
            ],
        )
        with tempfile.TemporaryDirectory() as folder:
            store = Workspace(folder)
            try:
                with self.assertLogs("shanji.storage.workspace", "DEBUG") as logs:
                    store.save(json.dumps(raw))
                output = "\n".join(logs.output)
                self.assertIn("workspace.favorites file_items=1 folders=1", output)
                for value in [
                    "客户甲",
                    "内部资料",
                    "保密正文",
                    "原件.pdf",
                    str(folder),
                ]:
                    self.assertNotIn(value, output)
                with (
                    self.assertRaises(ValueError),
                    self.assertLogs("shanji", "WARNING"),
                ):
                    store.save(json.dumps(dict(raw, folderStars=[3, 3])))
            finally:
                store.close()
            reopened = Workspace(folder)
            try:
                self.assertEqual(reopened.data, raw)
            finally:
                reopened.close()
