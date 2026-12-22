"""Manual desktop acceptance fixture. Uses real desktop widgets, never system input hooks.

Run with python -m qa.interactive_media. The left-hand test source supplies a
local QMimeData or LocalFile to the normal controller instead of the OS clipboard
and global hook. Data is discarded with this temporary workspace at exit.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from PySide6.QtCore import QMimeData, QPoint, Qt, QTimer
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget

from shanji.app import Controller
from shanji.desktop.window import Desktop
from shanji.diagnostics import configure
from shanji.services.capture import CaptureService
from shanji.services.clipboard import snapshot
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace
from shanji.windows.hook import HotClick
from shanji.windows.press import Press

ASSETS = Path(__file__).resolve().parents[1] / "prototype/library"


class LocalSource(HotClick):
    """Keep the test in one dedicated native fixture, even when the desktop is active."""
    def start(self):
        pass

    def stop(self):
        pass

    def _reset_action(self):
        self._gesture = Press()


class TestSource(QWidget):
    def __init__(self, root, window, hook):
        super().__init__()
        self.hook = hook
        self.window = window
        self.setWindowTitle("闪记 · 合成素材台")
        self.setFixedWidth(280)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setStyleSheet("""
          QWidget {background:#f5f8ff;color:#14314e;font:14px "Microsoft YaHei UI"}
          QPushButton {border:1px solid #cbdaf4;border-radius:8px;background:white;padding:8px}
          QPushButton:hover {background:#e2eeff}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18,18,18,18)
        layout.addWidget(QLabel("隔离验收 · 不使用系统剪贴板"))
        self.status = QLabel("当前素材  电路图")
        self.status.setWordWrap(True)
        self.mime = QMimeData()
        self.pic = QImage(900,472,QImage.Format_RGB32)
        self.pic.fill(Qt.white)
        with QPainter(self.pic) as painter:
            QSvgRenderer(str(ASSETS / "relay-sample.svg")).render(painter)
        self.mime.setImageData(self.pic)
        self.source = root / "电源样机.png"
        self.source.write_bytes((ASSETS / 'board.png').read_bytes())
        self.keyboard = Press()
        layout.addWidget(self.status)
        for title,action in [
                ("准备截图（不弹窗）",self.prepare_clip),
                ("收下测试剪贴板",self.collect),
                ("点选客户消息 · 电源改为 12V",self.pick_message),
                ("点选样机照片",self.pick_file),
                ("测试大图无原件",self.oversized),
                ("显示主面板",window.reopen),
                ("结束隔离验收",window.request_exit)]:
            b = QPushButton(title)
            b.clicked.connect(action)
            b.setFocusPolicy(Qt.NoFocus)
            layout.addWidget(b)
        self.move(window.screen().availableGeometry().topLeft()+QPoint(48,115))

    def prepare_clip(self):
        self.mime = QMimeData()
        self.mime.setImageData(self.pic)
        self.status.setText("当前素材  电路图 · 等待主动收取")
        self.setFocus()

    def collect(self):
        self.hook.clipboard_requested.emit()

    def pick_file(self):
        self.hook.clicked.emit(100,100)

    def pick_message(self):
        self.hook.clicked.emit(120,100)

    def read_sample(self, x, _y):
        if x == 120:
            return "电源从 24V 改为 12V，请按新方案重新报价。"
        return LocalFile.inspect(self.source)

    def oversized(self):
        self.mime=QMimeData()
        self.mime.setData('image/png',self.source.read_bytes())
        self.status.setText("当前素材  大于 1 MB 的 PNG")
        self.collect()

    def closeEvent(self, event):
        if self.window.exit_approved:
            event.accept()
        else:
            event.ignore()
            self.window.request_exit()

    def keyPressEvent(self, event):
        self.input_event(event,False)

    def keyReleaseEvent(self, event):
        self.input_event(event,True)

    def input_event(self,event,released):
        if event.isAutoRepeat():
            return
        code={"Alt":Qt.Key_Alt,"Control":Qt.Key_Control,"Shift":Qt.Key_Shift}.get(self.hook.modifier)
        if event.key()!=code:
            self.keyboard.unrelated(released)
        elif self.keyboard.event(1,released,int(monotonic()*1000),1,self.hook.mode):
            self.collect()


def main():
    with TemporaryDirectory(prefix="Shanji-UI-") as tmp:
        os.environ.update(LOCALAPPDATA=tmp,APPDATA=tmp,TEMP=tmp,TMP=tmp)
        root=Path(tmp)
        app=QApplication([])
        app.setQuitOnLastWindowClosed(False)
        store=Workspace(root/"test-data")
        folder=root/"试用目录"/"宏达商务"
        folder.mkdir(parents=True)
        store.references.add_root(folder.parent)
        projects = ["宏达商务","青禾电器","恒大电子","宏达门禁","样机评审","结构设计"]
        projects.extend(f"试制项目 {n:02}" for n in range(7, 50))
        projects.append("远航电器")
        store.save(json.dumps(dict(
            version=1,projects=projects,
            items=[],history=[],serial=1,project=-1,tab=0,pinnedIds=[0,1,2],
            usedIds=[3,4,5],mod="Alt",captureMode="double",paper="",autoHide=False)))
        logdir=configure("smoke",False)
        window=Desktop(store=store,log_dir=logdir)
        window.setWindowTitle("闪记 · 图片收藏验收")
        hook=LocalSource()
        source=TestSource(root,window,hook)
        window.controller=Controller(window,hook,CaptureService(source.read_sample),
                                     logdir,clipboard_reader=lambda:snapshot(source.mime))
        window.loaded.connect(lambda:QTimer.singleShot(300,source.show))
        QTimer.singleShot(30*60*1000,window.request_exit)
        try:
            code=app.exec()
            summary = [(row["p"], row["k"], bool(row.get("star")), bool(row.get("todo")),
                        "attachment" in row, "sourceRef" in row) for row in store.data["items"]]
            print("Isolated UI exited",code,"saved items",len(summary),summary,flush=True)
        finally:
            store.close()
            logging.shutdown()
        return code


if __name__=="__main__":
    raise SystemExit(main())
