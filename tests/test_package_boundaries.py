"""Static package boundaries and synthetic file metadata checks."""
import ast
import sqlite3
import stat
import unittest
from importlib.util import resolve_name
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from shanji import file_policy, shortcut_policy
from shanji.storage import references
from shanji.windows import press


def imports(path, package):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            yield base
            yield from (f"{base}.{alias.name}" for alias in node.names)


class PackageBoundaries(unittest.TestCase):
    def test_storage_and_windows_have_no_cross_imports(self):
        root = Path(__file__).resolve().parents[1] / "shanji"
        for layer, other in (("storage", "windows"), ("windows", "storage")):
            for path in (root / layer).rglob("*.py"):
                package = ".".join(path.parent.relative_to(root.parent).parts)
                for name in imports(path, package):
                    self.assertNotEqual(name.split(".")[:2], ["shanji", other], (path, name))

    def test_shared_contracts(self):
        self.assertEqual(tuple(press.KEYS), shortcut_policy.KEY_NAMES)
        self.assertEqual(press.MODES, shortcut_policy.MODES)
        self.assertIs(references.LocalFile, file_policy.LocalFile)
        self.assertIs(references.copy_content_ok, file_policy.copy_content_ok)

    def test_replaced_original_with_synthetic_metadata(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        refs = references.References(db)
        path = Path(r"X:\synthetic\sample.txt")
        info = SimpleNamespace(st_mode=stat.S_IFREG, st_dev=9, st_ino=1, st_size=5, st_mtime_ns=1)
        with patch.object(references, "local_info", return_value=info) as metadata:
            source = references.LocalFile.inspect(path, metadata=metadata)
            token = refs.offer(source)["ref"]
            refs.commit({"items": [{"sourceRef": token}], "history": []})
            self.assertEqual(refs.source(token), path)
            info.st_ino += 1
            self.assertIsNone(refs.source(token))
            with self.assertRaises(references.StaleOfferError):
                refs.verify_offers([token])

    def test_invalid_volume_and_parent_rejected_before_child_lookup(self):
        from shanji.local_metadata import local_info

        path = Path(r"X:\synthetic\sample.txt")

        def fixed_device(drive, buffer, count):
            buffer.value = r"\Device\HarddiskVolume1"
            return 1

        with patch.object(Path, "lstat", side_effect=AssertionError):
            self.assertFalse(local_info(path, fixed_device, Mock(return_value=4)))
            self.assertFalse(local_info(path, Mock(return_value=0), Mock(side_effect=AssertionError)))
        for flag in (stat.FILE_ATTRIBUTE_REPARSE_POINT, stat.FILE_ATTRIBUTE_OFFLINE):
            with patch.object(Path, "lstat", return_value=SimpleNamespace(st_file_attributes=flag)) as probe:
                self.assertFalse(local_info(path, fixed_device, Mock(return_value=3)))
                probe.assert_called_once()
