"""Interactive Windows acceptance trial using only generated fixtures.

Run from the repository root with python -B -m qa.desktop_trial.
The source buttons deliver known local objects to the real desktop importer.
The keyboard hook, clipboard, messaging clients and personal store are unused.
"""

import base64
import json
import logging
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget

from qa.benchmark_switch import seed
from shanji import __version__
from shanji.desktop.window import Desktop
from shanji.diagnostics import configure
from shanji.services.clipboard import Clip
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace


def make_workspace(store, root):
    seed(store)
    data = store.data
    data["projects"][:6] = [
        "宏达科技 / 门禁",
        "青禾电器 / 智能照明",
        "恒大电子 / 门锁主板",
        "宏达科技 / 商务",
        "北辰 / 电源",
        "云帆 / 商务",
    ]
    data["items"][0].update(t="电源要改成 12V，请重新报价。", star=False, src="微信")
    data["items"][1].update(t="报价单 V3.xlsx", src="文件")
    data["items"][2].update(t="12V 电路示意图", src="截图")
    for row in data["items"][6:8]:
        row.update(todo=True, done=False, due="明天")
    data["items"][6]["t"] = "核对控制板接口位置"
    data["items"][7]["t"] = "确认第一轮试产排期"
    data["items"][8]["t"] = "样板亮度再调高一点，周五前寄样。"
    data["history"] = [
        dict(
            t=row["t"],
            src="收下资料",
            origin=row["src"],
            time=row["time"],
            p=row["p"],
            value=dict(row),
        )
        for row in data["items"][:4]
    ]
    store.save(json.dumps(data, ensure_ascii=False))
    scope = root / "演练客户"
    for name in (
        "宏达科技/商务",
        "宏达科技/门禁",
        "青禾电器/智能照明",
        "恒大电子/门锁主板",
    ):
        (scope / name).mkdir(parents=True)
    store.references.add_root(scope)
    png = store.resolve(data["items"][2]["attachment"]).read_bytes()
    image = Clip(
        "image",
        dict(
            data=base64.b64encode(png).decode("ascii"),
            name="模拟电路截图.png",
            mime="image/png",
        ),
    )
    pdf = root / "样品确认单.pdf"
    pdf.write_bytes(b"%PDF-1.4\n%local synthetic attachment\n%%EOF")
    return image, LocalFile.inspect(pdf)


def source_panel(target, image, file, area):
    source = QWidget()
    source.setWindowTitle("闪记 · 演练素材")
    source.setAttribute(Qt.WA_ShowWithoutActivating)
    source.setStyleSheet("""
        QWidget{background:#f6f9f8;color:#173c3e;font:16px 'Microsoft YaHei UI'}
        QLabel#title{font-size:22px;font-weight:bold}
        QLabel#fine{font-size:14px;color:#486664}
        QPushButton{background:white;border:1px solid #cde3dc;border-radius:13px;
        text-align:left;padding:10px 14px;min-height:28px}
        QPushButton:hover{background:#e3f4ee;border-color:#4fa28f}
        QPushButton:focus{border:2px solid #168574}
    """)
    layout = QVBoxLayout(source)
    layout.setContentsMargins(18, 18, 18, 18)
    layout.setSpacing(11)
    title = QLabel("闪记　·　隔离演练")
    title.setObjectName("title")
    layout.addWidget(title)
    hint = QLabel("50 个模拟项目，863 条样例记录。\n点一项，让闪记收到对应的测试内容。")
    hint.setObjectName("fine")
    layout.addWidget(hint)
    anchor = QPoint(area.left() + min(area.width() // 2, 485), area.top() + 128)

    def add_button(name, callback):
        b = QPushButton(name)
        b.clicked.connect(lambda _checked: callback())
        layout.addWidget(b)

    def send(contents):
        for value in contents:
            target.import_text(value, anchor)

    add_button(
        "消息　电源改为 5V，按新要求报价",
        lambda: send(["电源改为 5V，请按新要求报价。"]),
    )
    add_button("截图　控制板电路示意图", lambda: send([image]))
    add_button("文件　样品确认单.pdf", lambda: send([file]))
    add_button(
        "一批　宏达两条，青禾一条",
        lambda: send(
            ["宏达要求调整门禁电路。", "青禾需要确认亮度。", "宏达要求更新报价。"]
        ),
    )
    add_button("返回闪记窗口", target.reopen)
    extra = QLabel("无全局钩子，不读取微信或系统剪贴板。\n结束后测试库自动清理。")
    extra.setObjectName("fine")
    layout.addWidget(extra)
    add_button("结束演练", target.request_exit)
    source.setMinimumWidth(342)
    source.adjustSize()
    source.move(
        area.left() + 30, area.top() + max(50, (area.height() - source.height()) // 2)
    )
    return source


def run(root):
    os.environ.update(
        LOCALAPPDATA=str(root), APPDATA=str(root), TEMP=str(root), TMP=str(root)
    )
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    log_dir = configure("desktop", False)
    store = Workspace(root / "sample")
    image, file = make_workspace(store, root)
    area = app.primaryScreen().availableGeometry()
    win = Desktop(store=store, log_dir=log_dir)
    win.dock.transparency = 0
    win.setWindowTitle("闪记 · 原型验收 v" + __version__)
    if "--edge-window" in sys.argv:
        # Test-only accessibility host. Some desktop drivers do not enumerate
        # a Qt.Tool whose owning window has been hidden at the display edge.
        win.dock.tab.setParent(
            None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        )
    win.dock.tab.setWindowTitle("闪记 · 验收边签")
    win.peek.setWindowTitle("闪记 · 验收预览")
    win.dock.pos = QPoint(
        area.right() - 445, area.top() + max(36, (area.height() - 548) // 2)
    )
    source = source_panel(win, image, file, area)

    def ready():
        source.show()
        print("ready", __version__, len(store.data["items"]), flush=True)

    win.loaded.connect(ready)
    QTimer.singleShot(1500000, win.request_exit)
    try:
        return app.exec()
    finally:
        print(
            "final count",
            len(store.data["items"]),
            "history",
            len(store.data["history"]),
            flush=True,
        )
        store.close()
        logging.shutdown()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="ShanjiTrial-") as isolated:
        raise SystemExit(run(Path(isolated)))
