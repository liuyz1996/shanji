"""Reference, scope, and legacy recovery checks using only disposable files."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QMimeData, QPointF, Qt
from PySide6.QtGui import QDropEvent

from shanji.desktop.file_view import FileView
from shanji.desktop.storage_bridge import StorageBridge
from shanji.storage.references import LocalFile, COPY_LIMIT, list_folders
from shanji.storage.workspace import Workspace


def workspace_state():
    return dict(version=1, projects=["测试"], items=[], history=[], project=0, tab=0,
                serial=1, pinnedIds=[0], usedIds=[], mod="Alt")


class References(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.folder / "样本"
        self.source.mkdir()
        self.store = Workspace(self.folder / 'test-store')
        self.addCleanup(self.store.close)
        self.refs = self.store.references

    def test_offer_and_link_never_open_source_contents(self):
        path = self.source / '工作簿.xlsx'
        path.write_bytes(b'not text')
        data = workspace_state()
        with patch.object(Path, 'open', side_effect=AssertionError("unexpected content access")):
            offer = self.refs.offer(LocalFile.inspect(path))
            self.assertFalse(offer["canCopy"])
            self.assertNotIn("path", offer)
            self.assertIsNone(self.refs.source(offer["ref"]))
            data["items"] = [dict(id=1, p=0, t="资料", k="file", sourceRef=offer["ref"])]
            data["serial"] = 2
            self.store.save(json.dumps(data))
            self.assertEqual(self.refs.source(offer["ref"]), path)
        self.assertFalse(self.store.files.exists())
        self.assertEqual(list(self.source.iterdir()), [path])

    def test_wrong_token_cannot_commit_another_path(self):
        data = workspace_state()
        self.store.save(json.dumps(data))
        data["items"] = [dict(id=1, p=0, t="资料", k="file", sourceRef="a"*32)]
        data["serial"] = 2
        with self.assertRaises(ValueError):
            self.store.save(json.dumps(data))
        self.assertFalse(self.store.data['items'])
        self.assertIsNone(self.refs.source(str(self.source)))

    def test_no_implicit_root_and_folder_identity_is_checked(self):
        self.assertEqual(self.refs.roots(), {})
        (self.source / "一级" / "二级").mkdir(parents=True)
        (self.source / "零.txt").write_bytes(b'')
        key = self.refs.add_root(self.source)
        folders, partial = list_folders(self.refs.roots().values())
        self.assertFalse(partial)
        self.assertEqual([p.name for p, _ in folders], ["样本", "一级", "二级"])
        self.assertTrue(list_folders(self.refs.roots().values(), limit=2)[1])
        root = self.refs.directory(*folders[0])['id']
        for invalid in ('.','..','../test','子\\目录','文件:other','CON','末尾.','   '):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.refs.choose(root, invalid)
        with self.assertRaises(FileExistsError):
            self.refs.choose(root, '一级')
        target = self.refs.choose(root, '新建的目录')
        self.assertTrue(Path(target['path']).is_dir())
        self.assertEqual(list(Path(target['path']).iterdir()), [])
        self.source.rename(self.folder / '原来的范围')
        self.source.mkdir()
        with self.assertRaises(ValueError):
            self.refs.choose(root, '不能在替换目录中创建')
        self.refs.forget_root(key)
        self.assertFalse(self.refs.roots())

    def test_recovery_preserves_original_and_allows_next_commit(self):
        data = workspace_state()
        data['items'] = [dict(id=1, t='原始文件', p=0, sourceRef='a'*32, captureNote='备注')]
        data['folderRefs'] = {'0':None, '1':{}}
        data['serial'] = 2
        old = json.dumps(data)
        with self.store.db:
            self.store.db.execute('INSERT INTO workspace VALUES(1, ?)', (old,))
        again = Workspace(self.store.folder)
        self.addCleanup(again.close)
        self.assertNotIn('sourceRef',again.data['items'][0])
        self.assertEqual(again.data['items'][0]['captureNote'],'备注')
        self.assertEqual(again.data['folderRefs'],{})
        again.save(json.dumps(again.data))
        self.assertEqual(again.db.execute('SELECT body FROM workspace_recovery').fetchone()[0], old)

    def test_native_bridge_rejects_oversized_chunks_and_wrong_type(self):
        bridge = StorageBridge(self.store,None)
        for name in ['资料.pdf','图片.psd','脚本.exe','联接.lnk','资料.docx','数据.zip']:
            self.assertFalse(bridge.begin(name))
        token = bridge.begin('打印.txt')
        self.assertTrue(bridge.write(token,base64.b64encode(b'x'*500000).decode(),False))
        self.assertFalse(bridge.write(token,base64.b64encode(b'x'*(COPY_LIMIT-499999)).decode(),True))
        self.assertFalse(self.store.resolve(token))
        bridge.abort(token)
        self.assertFalse(self.store.pending)
        self.assertFalse(list(self.store.files.rglob('*')))

    def test_unapproved_content_never_saved_even_after_renaming(self):
        path = self.source / '实际为文档.txt'
        path.write_bytes(b'%PDF-1.3')
        ref = self.refs.offer(LocalFile.inspect(path))['ref']
        bridge = StorageBridge(self.store,None)
        self.assertFalse(bridge.copyReference(ref))
        self.assertFalse(bridge.copyReference(str(path)))
        self.assertFalse(self.store.files.exists())

    def test_drop_never_reports_move(self):
        from qa.surface import app
        self.assertIsNotNone(app)
        mime = QMimeData()
        for choices in [Qt.MoveAction, Qt.MoveAction | Qt.CopyAction, Qt.MoveAction | Qt.LinkAction]:
            event = QDropEvent(QPointF(10,10), choices, mime, Qt.LeftButton, Qt.ShiftModifier)
            self.assertEqual(FileView._accept_file(event), choices != Qt.MoveAction)
            self.assertFalse(event.isAccepted() and event.dropAction() == Qt.MoveAction)
