"""Run an isolated 03.1 desktop with the real tray and synthetic collection inputs.

Run with python -B -m qa.interactive_ui31. The normal app data, shared hook,
single-instance command channel and system clipboard are not used as inputs.
Use the dedicated window's Quit command. Its sample workspace is kept locally.
"""
import json
import logging
import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from qa.interactive_media import LocalSource
from shanji.app import Controller
from shanji.desktop.window import Desktop
from shanji.diagnostics import configure
from shanji.services.capture import CaptureService
from shanji.services.clipboard import Clip
from shanji.storage.workspace import Workspace

TITLE = '闪记 · 03.1 隔离验收'


def sample():
    projects = ['青禾电器 / 智能照明','宏达科技 / 商务','恒大电子 / 门锁主板',
                '宏达科技 / 门禁','北辰 / 样机','青禾电器 / 商务',
                '宏达科技 / 车载 / 电源 / TYPE-C / 样机 / EMC 测试',
                '宏达科技 / 工控 / 电源 / TYPE-C / 样机 / EMC 测试']
    projects.extend('演练项目 %02d' % i for i in range(9,51))
    texts = [
        ('照明控制板报价 · 第一版','邮件'),('电源改成 12V，周五送样','微信'),
        ('核对首批订单数量','邮件'),('确认灯珠色温 4000K','微信'),
        ('确认门禁板接口定义','微信'),('寄样前核对收件地址','手动'),
        ('本周交付清单','邮件'),('智能照明方案','手动'),
        ('门禁报价 B-207','邮件'),('复核主板接口尺寸','邮件'),
    ]
    rows = [
        dict(id=i+1,p=1 if i==8 else 2 if i==9 else 0,k='text',t=title,src=src,
             time=f'14:{58-2*i:02}',todo=i in {5,9},done=False,star=i in {1,6},pin=False)
        for i,(title,src) in enumerate(texts)
    ]
    return dict(version=1,projects=projects,items=rows,serial=11,project=0,tab=0,
                history=[],pinnedIds=[0,1],usedIds=[0,1,2,3,4,5],mod='Alt',
                captureMode='double',paper='',autoHide=False)


def main():
    folder=Path(tempfile.mkdtemp(prefix='Shanji-UI31-'))
    for key in ('LOCALAPPDATA','APPDATA','TEMP','TMP','SHANJI_QA_HOME'):
        os.environ[key]=str(folder)
    app=QApplication([])
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(TITLE)
    store=Workspace(folder/'scope')
    store.save(json.dumps(sample(),ensure_ascii=False))
    logdir=configure('smoke',True)
    window=Desktop(store=store,log_dir=logdir)
    window.setWindowTitle(TITLE)
    message='周五前发一份门禁控制板的报价给客户'
    window.controller=Controller(window,LocalSource(),CaptureService(lambda x,y:message),
                                 logdir,clipboard_reader=lambda:Clip('text',message))
    tray=window.controller.tray
    tray.setToolTip(TITLE)
    # Keep this fixture separate even if a tester explores every tray command.
    for action in tray.menu.actions():
        if action.text()=='保存并重启':
            action.setEnabled(False)
    def status():
        print('Sample ready',TITLE,'tray available',QSystemTrayIcon.isSystemTrayAvailable(),
              'registered',tray.isVisible(),'geometry',tray.geometry().getRect(),flush=True)
    window.loaded.connect(lambda:QTimer.singleShot(900,status))
    QTimer.singleShot(30*60*1000,window.request_exit)
    try:
        code=app.exec()
        print('Sample closed',code,'count',len(store.data['items']),'star IDs',
              [row['id'] for row in store.data['items'] if row.get('star')],flush=True)
        return code
    finally:
        tray.hide()
        store.close()
        logging.shutdown()


if __name__=='__main__':
    raise SystemExit(main())
