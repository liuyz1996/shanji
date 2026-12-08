import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from shanji.storage.workspace import Workspace


class StorageTests(unittest.TestCase):
    def test_invalid_update_preserves_last_commit(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Workspace(folder)
            data = dict(version=1, projects=["项目"], items=[], history=[], project=-1, tab=0,
                        serial=1, pinnedIds=[0], usedIds=[], mod="Shift")
            store.save(json.dumps(data))
            with self.assertRaises(ValueError):
                store.save(json.dumps(dict(data, pinnedIds=[9])))
            store.close()
            reopened = Workspace(folder)
            self.assertEqual(reopened.data, data)
            reopened.close()

    def test_attachments_are_confined_and_chunked(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Workspace(folder)
            token = store.start_file("../outside.txt")
            store.append(token, base64.b64encode(b"one").decode(), False)
            self.assertIsNone(store.resolve(token))
            store.append(token, base64.b64encode(b"two").decode(), True)
            self.assertEqual(store.resolve(token).read_bytes(), b"onetwo")
            self.assertEqual(store.resolve(token).parent, store.files / token)
            self.assertIsNone(store.resolve(".."))
            store.close()

    def test_real_webengine_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            for mode in ("create", "reopen"):
                result = subprocess.run([sys.executable, "-m", "tests.restart_case", folder, mode],
                                        cwd=Path(__file__).resolve().parents[1], timeout=30,
                                        capture_output=True)
                self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
            store = Workspace(folder)
            self.assertEqual(store.data["mod"], "Control")
            self.assertEqual(store.data["projects"], ["客户交付"])
            self.assertEqual(store.data["pinnedIds"], [0])
            self.assertTrue(store.data["history"])
            self.assertEqual(store.data["items"][0]["t"], "报告.txt")
            attachment = store.data["items"][0]["attachment"]
            self.assertEqual(store.resolve(attachment).read_bytes(), b"shanji" * 150000)
            store.close()
