"""Post-build architecture checks using only generated records and local modules."""

import ast
import graphlib
import unittest
from importlib.util import resolve_name
from pathlib import Path
from unittest.mock import patch

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness

ROOT = Path(__file__).resolve().parents[1]


def local_dependencies(path, module, known):
    context = module if path.stem == "__init__" else module.rpartition(".")[0]
    tree = ast.parse(path.read_text("utf-8"), filename=str(path))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(entry.name for entry in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), context)
            for entry in node.names:
                full = f"{base}.{entry.name}"
                names.add(full if full in known else base)
    return (names & known) - {module}


class StaticDependencies(unittest.TestCase):
    def test_internal_python_dependencies_can_be_ordered(self):
        modules = {"main": ROOT / "main.py"}
        for path in (ROOT / "shanji").rglob("*.py"):
            name = path.relative_to(ROOT).with_suffix("").as_posix().replace("/", ".")
            modules[name.removesuffix(".__init__")] = path
        graph = {
            name: local_dependencies(path, name, set(modules))
            for name, path in modules.items()
        }
        self.assertEqual(
            set(graphlib.TopologicalSorter(graph).static_order()), set(graph)
        )
        self.assertIn("shanji.app", graph["main"])
        self.assertIn("shanji.storage.workspace", graph["shanji.app"])
        print(
            "local modules",
            len(graph),
            "edges",
            sum(map(len, graph.values())),
            flush=True,
        )


class RenderLifecycle(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("add(asText('电源参考'),0,true);render();")
        self.assertTrue(self.flush())

    def test_single_dispatch_and_filter_do_not_repeat_content_persistence(self):
        calls = self.js("""
          const stages=desktopStages, trace=[],original={};
          const track=['prepare','rows','persist','discover','paint','fileDetail','sourceDetail','editor'];
          try {
            for (const step of track) {
              original[step]=stages[step];
              stages[step]=function(...args) {
                trace.push(step);return original[step].apply(this,args);
              };
            }
            render();
            const full=trace.splice(0);
            render({filterOnly:true});
            const filtered=trace.splice(0);
            detail(items[0]);
            return [full,filtered,trace];
          } finally {
            Object.assign(stages,original);
          }
        """)
        self.assertEqual(calls[0], ["prepare", "rows", "persist", "discover", "paint"])
        self.assertEqual(calls[1], ["prepare", "rows", "discover", "paint"])
        self.assertEqual(calls[2], ["fileDetail", "sourceDetail", "editor"])
        self.js("click('#dismiss')")

    def test_live_filter_never_requests_a_content_write(self):
        db = self.store.db
        original = db.execute("SELECT body FROM workspace WHERE id=1").fetchone()
        storage = self.window.storage
        with (
            patch.object(self.store, "save", wraps=self.store.save) as sync,
            patch.object(
                storage.writer, "submit", wraps=storage.writer.submit
            ) as async_write,
        ):
            counts = self.js("""
              if(el('#search').hidden)click('#find');
              return ['电源','不相干的词',''].map(text=>{
                input('#search input',text);
                return list.querySelectorAll('.sj-record').length;
              });
            """)
            self.assertEqual(counts, [1, 0, 1])
            QTest.qWait(280)
            self.assertTrue(self.flush())
            sync.assert_not_called()
            async_write.assert_not_called()
        self.assertEqual(
            db.execute("SELECT body FROM workspace WHERE id=1").fetchone(), original
        )


if __name__ == "__main__":
    unittest.main()
