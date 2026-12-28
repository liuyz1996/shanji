"""Regression probes on synthetic files. No global hooks, live database or real clipboard."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shanji.desktop.collection_bridge import CollectionBridge
from shanji.desktop.storage_bridge import StorageBridge
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace, validate


def state(rows=(), **opts):
    return dict(dict(version=1, items=list(rows), history=[], projects=["测试"], tab=0, project=0,
                     serial=len(rows)+1, pinnedIds=[], usedIds=[], mod="Alt"), **opts)


class StorageRegression(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = Workspace(self.root / "db")
        self.addCleanup(self.store.close)
        self.bridge = StorageBridge(self.store, None)
        self.refs = self.store.references

    def offer(self, path):
        return self.refs.offer(LocalFile.inspect(path))['ref']

    def test_in_place_change_and_old_links_are_preserved(self):
        path = self.root / "样例.pdf"
        path.write_bytes(b"initial")
        key = self.offer(path)
        path.write_bytes(b"updated")
        record = state([dict(id=1, p=0, t=path.name, sourceRef=key)])
        self.assertTrue(self.bridge.save(json.dumps(record)))
        self.assertEqual(self.refs.source(key), path)
        path.rename(self.root / "moved.pdf")
        self.assertTrue(self.bridge.save(json.dumps(dict(record, tab=1))))
        self.assertIsNone(self.refs.source(key))

    def test_pending_original_replaced_rejects_snapshot_and_allows_retry(self):
        path = self.root / "图纸.pdf"
        path.write_bytes(b"before")
        key = self.offer(path)
        prev = state()
        self.store.save(json.dumps(prev))
        payload = json.dumps(state([dict(id=1, p=0, t=path.name, sourceRef=key)]))
        old = path.rename(self.root / 'original.pdf')
        path.write_bytes(b"new")
        self.assertFalse(self.bridge.save(payload))
        self.assertEqual(json.loads(self.bridge.rejectedOffers()), [key])
        self.assertEqual(self.store.data, prev)
        self.assertIsNone(self.refs.source(key))
        path.rename(self.root / 'new.pdf')
        old.rename(path)
        path.write_bytes(b'edited-in-place')
        self.assertTrue(self.bridge.save(payload))
        self.assertEqual(json.loads(self.bridge.rejectedOffers()), [])
        self.assertEqual(self.refs.source(key), path)
        self.assertEqual(path.read_bytes(), b'edited-in-place')
        path.rename(self.root / 'moved.pdf')
        self.assertTrue(self.bridge.save(payload), 'old references cannot block other updates')

    def test_atomic_mixed_pending_references(self):
        original = self.root / 'one.txt'
        original.write_text('one')
        more = self.root / 'two.txt'
        more.write_text('two')
        valid, stale = self.offer(original), self.offer(more)
        more.rename(self.root / 'old.txt')
        rows = [dict(id=1,p=0,t='1',sourceRef=valid),dict(id=2,p=0,t='2',sourceRef=stale)]
        self.assertFalse(self.bridge.save(json.dumps(state(rows))))
        self.assertEqual(json.loads(self.bridge.rejectedOffers()), [stale])
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM file_links').fetchone()[0], 0)
        self.assertTrue(self.bridge.save(json.dumps(state(rows[:1]))))
        self.assertEqual(self.refs.source(valid), original)

    def test_new_offer_has_only_parent_label(self):
        parent = self.root / '客户甲'
        parent.mkdir()
        path = parent / '报价.pdf'
        path.write_bytes(b'test')
        offer = self.refs.offer(LocalFile.inspect(path))
        self.assertEqual(offer.get('parentLabel'), '客户甲')
        self.assertNotIn(str(self.root), str(offer))

    def test_long_names_retain_final_suffix_and_unchanged_bytes(self):
        for n in (149, 150, 151, 160):
            name = '甲' * (n - 4) + '.txt'
            token = self.bridge.begin(name)
            self.assertTrue(self.bridge.write(token, 'YWJj', True), n)
            saved = self.store.resolve(token)
            self.assertEqual(saved.suffix, '.txt')
            self.assertEqual(saved.read_bytes(), b'abc')

    def test_ambiguous_legacy_attachment_not_resolved(self):
        token = 'a'*32
        folder = self.store.files / token
        folder.mkdir(parents=True)
        first = folder/'one.png'
        first.write_bytes(b'1')
        self.assertEqual(self.store.resolve(token), first)
        (folder/'two.png').write_bytes(b'2')
        self.assertIsNone(self.store.resolve(token))

    def test_reconcile_failed_manifest_without_deleting(self):
        token = self.bridge.begin('a.txt')
        self.assertTrue(self.bridge.write(token, 'YWJj', True))
        file = self.store.resolve(token)
        new_row = dict(id=1, p=0, t='a', attachment=token)
        self.store.db.execute("CREATE TEMP TRIGGER abort_save BEFORE INSERT ON workspace "
                              "BEGIN SELECT RAISE(ABORT, 'simulated'); END")
        self.assertFalse(self.bridge.save(json.dumps(state([new_row]))))
        reopened = Workspace(self.store.folder)
        try:
            self.assertEqual(json.loads(reopened.initial()).get('recoveryFiles'), 1)
            self.assertEqual(file.read_bytes(), b'abc')
            reopened.save(json.dumps(state(history=[dict(t='history',value=new_row)])))
            self.assertEqual(json.loads(reopened.initial()).get('recoveryFiles'), 0)
            self.assertEqual(file.read_bytes(), b'abc')
        finally:
            reopened.close()

    def test_invalid_view_fields_and_card_scopes_repaired(self):
        for broken in (-1, True, 0.0, -7, 2, '0'):
            with self.subTest(value=broken):
                row=dict(id=1,p=broken,t='a')
                doc=state([row],history=[dict(t='a',p=broken,value=dict(row))])
                with self.assertRaises(ValueError):
                    validate(doc)
                self.assertGreater(validate(doc,recover=True),0)
                self.assertEqual(row['p'],-2)
                self.assertEqual(doc['history'][0]['p'],-2)
                self.assertEqual(doc['history'][0]['value']['p'],-2)
        for opts in (dict(project=True),dict(tab=False),dict(tab=0.0),dict(version=True)):
            with self.assertRaises(ValueError):
                validate(state(**opts))
        self.assertEqual(validate(state([dict(id=1,p=-2,t='a')],project=-1)),0)

    def test_locked_refresh_completes_and_unlock_retries(self):
        from qa.surface import app
        from PySide6.QtTest import QSignalSpy
        self.assertIsNotNone(app)
        self.refs.add_root(self.root)
        bridge = CollectionBridge(None,self.refs)
        spy=QSignalSpy(bridge.listed)
        with patch.object(self.refs,'roots',side_effect=sqlite3.OperationalError('busy')):
            bridge.scan(1)
        self.assertEqual(spy.count(),1)
        self.assertTrue(json.loads(spy.at(0)[1])['error'])
        bridge.scan(2)
        self.assertTrue(spy.wait(4000))
        self.assertEqual(spy.at(1)[0],2)
        self.assertTrue(json.loads(spy.at(1)[1])['rows'])
        bridge.pool.waitForDone(2000)

    def test_references_are_queried_in_batches(self):
        n=1200
        rows=[dict(id=i,p=0,t=str(i),sourceRef=f"{i:032x}") for i in range(1,n+1)]
        with self.store.db:
            self.store.db.executemany("INSERT INTO file_links VALUES(?,?,?)",
                                      [(r['sourceRef'],'mock','unused') for r in rows])
        data=state(rows,history=[dict(t='a',value=r.copy())for r in rows])
        statements=[]
        self.store.db.set_trace_callback(lambda sql:statements.append(1)
           if 'FROM file_links' in sql and sql.lstrip().upper().startswith('SELECT') else None)
        self.store.save(json.dumps(data))
        self.assertEqual(self.refs.recover(data),0)
        self.store.db.set_trace_callback(None)
        self.assertLessEqual(len(statements),6)
        self.assertGreaterEqual(len(statements),2)
