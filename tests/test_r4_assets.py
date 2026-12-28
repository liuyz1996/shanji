"""Run the desktop and the frozen prototype independently on synthetic searches."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools import runtime_assets as assets


# Scripts run separately so one version cannot silently reuse the other's global.
CONTRACT = r"""
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
function load(root) {
  const context = vm.createContext({});
  for (const name of ['vendor/pinyin-pro.min.js', 'search.js']) {
    vm.runInContext(fs.readFileSync(root+'/'+name,'utf8'), context, {filename:name});
  }
  const engine = context.ProjectSearch;
  const rows = [];
  for (const [parent,name] of [[null,'宏达科技'],[0,'商务'],[1,'合同'],[0,'门禁'],
      [null,'宏达电子'],[4,'商务'],[null,'恒大电器'],[6,'照明'],[null,'HD-01'],
      [null,'HD01'],[null,'绿洲照明'],[10,'合同样机'],[null,'青禾制造'],[12,'测试板'],
      [null,'中山集团'],[14,'蓝色标签'],[null,'重庆光电'],[16,'研发'],[17,'A-12']]) {
    const id = rows.length;
    rows.push(engine.project(id,rows[parent] || null,name,id+1,'blue'));
  }
  return (query,scope,priority)=>{
    const result = engine.search(rows,query,rows[scope] || null,priority);
    const draft = result.draft;
    return JSON.parse(JSON.stringify({
      compact:engine.compact(query), fuzzy:result.fuzzy, conflict:result.conflict?.id,
      draft:draft && [draft.parent?.id,draft.name,draft.label],
      hits:result.matches.map(m=>[m.p.id,m.p.label,m.score,m.exact,m.code,[...m.hits]])
    }));
  };
}
const archived = load('prototype/quickpick'), desktop = load('ui/shared');
const queries = ['',' ', 'hd','hdsw','hdswht','hd门','hongdashangwu','hongdasha','宏达sha',
  '宏达商物','宏达商务','宏达 / 商务 / 合同','宏达合同','宏达电子 / 新建','宏达 / 采购',
  '青禾制造','青禾 / 测试板','宏达 合同','合同','ht','００２','001','2','HD-01','HD01',
  'hd_01','HD·01','恒大 / 照明','hda','lvzhou','lüzhou','zsjt','lqbq','标签','绿洲机',
  'hongdasaangwu','hongdashagnwu','宏达商误','zhongshan','zongshan','cqyfa','重庆研发A-12'];
for (const scope of [null,0,1,4,6,10,16]) {
  for (const priority of [[],[5,3,2,9]]) {
    for (const q of queries) {
      assert.deepStrictEqual(desktop(q,scope,priority),archived(q,scope,priority),
        JSON.stringify([q,scope,priority]));
    }
  }
}
assert.equal(desktop('hdswht', null, []).hits[0][0],2);
assert.equal(desktop('宏达合同', null, []).hits[0][0],2);
assert.equal(desktop('宏达电子 / 新建', 0, []).conflict,4);
assert.equal(desktop('hongdashagnwu', null, []).fuzzy,true);
console.log(queries.length * 7 * 2 + ' offline search comparisons passed');
"""


class ProductionAssets(unittest.TestCase):
    def test_search_contract(self):
        prototype = assets.ROOT / "prototype/quickpick"
        self.assertEqual(assets.digest(prototype / "search.js"),
                         "d1036529e8fe7b22a6d56cef94fe18f59f79b3e311a7279f8cb475927fa140df")
        self.assertEqual(assets.digest(prototype / "vendor/pinyin-pro.min.js"), assets.VENDOR_SHA)
        subprocess.run(["node", "-"], input=CONTRACT.encode(), cwd=assets.ROOT,
                       timeout=60, check=True)

    def test_runtime_scripts(self):
        files, scripts = assets.production_assets()
        self.assertEqual(set(scripts), {assets.UI / name for name in files if name.suffix == ".js"})
        self.assertIn(assets.PINYIN, files)
        self.assertIn(Path("shared/search.js"), files)

    def test_shell_load_order_and_untracked_code(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder).resolve()
            shell = base / "shell.html"
            entry = base / "core/runtime.js"
            injected = base / "nested/another.js"
            for path in (entry, injected):
                path.parent.mkdir()
                path.touch()
            shell.write_text('<script src="core/runtime.js"></script>', encoding="utf-8")
            self.assertEqual(assets.load_order(shell, [injected], base), [entry, injected])
            with self.assertRaises(RuntimeError):
                assets.load_order(shell, [entry], base)
            shell.write_text("<script>hidden()</script>", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                assets.load_order(shell, [], base)
            shell.write_text('<script src="core/missing.js"></script>', encoding="utf-8")
            with self.assertRaises(RuntimeError):
                assets.load_order(shell, [], base)

    def test_crlf_text_and_exact_binary(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            src, dest = base / "source", base / "bundle"
            src.mkdir()
            dest.mkdir()
            for name in ("reference.html", "shell.html", "script.js", "app.css", "LICENSE.txt"):
                (src / name).write_bytes(b"a\nb\n")
                (dest / name).write_bytes(b"a\r\nb\r\n")
                self.assertEqual(assets.digest(src / name), assets.digest(dest / name))
            for root in (src, dest):
                (root / "font.woff2").write_bytes(b"a\nb")
            files = assets.inventory(src)
            assets.compare_assets(src, dest, files)
            (dest / "font.woff2").write_bytes(b"a\r\nb")
            with self.assertRaisesRegex(RuntimeError, "Different UI asset"):
                assets.compare_assets(src, dest, files)
            (dest / "font.woff2").unlink()
            with self.assertRaisesRegex(RuntimeError, "missing"):
                assets.compare_assets(src, dest, files)
            (dest / "font.woff2").write_bytes(b"a\nb")
            (dest / "stale.js").touch()
            with self.assertRaisesRegex(RuntimeError, "unexpected"):
                assets.compare_assets(src, dest, files)
