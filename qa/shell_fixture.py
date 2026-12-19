"""Exercise a real Windows folder view restricted to our own temporary folder."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import tempfile
import os
import comtypes
from comtypes import GUID, COMMETHOD, HRESULT, IUnknown
from PySide6.QtWidgets import QApplication,QWidget
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from shanji.windows import shell_view as shell


class ExplorerBrowser(IUnknown):
    _iid_ = GUID('{dfd3b6b5-c10c-4be9-85f6-a66969f402f6}')
    _methods_ = [
        COMMETHOD([], HRESULT, 'Initialize', (['in'], w.HWND, 'parent'),
                  (['in'], c.POINTER(w.RECT), 'bounds'), (['in'], c.c_void_p, 'settings')),
        COMMETHOD([], HRESULT, 'Destroy'),
        *shell._slots(5, 11),
        COMMETHOD([], HRESULT, 'SetOptions', (['in'], c.c_uint, 'options')),
        *shell._slots(12, 14),
        COMMETHOD([], HRESULT, 'BrowseToObject', (['in'], c.POINTER(IUnknown), 'item'),
                  (['in'], c.c_uint, 'flags')),
        *shell._slots(15, 17),
        COMMETHOD([], HRESULT, 'GetCurrentView', (['in'], c.POINTER(GUID),'iid'),
                  shell._output(c.POINTER(shell.IShellView))),
    ]


def browser_check(tmp):
    import comtypes.client as client
    u=client.GetModule('UIAutomationCore.dll')
    api=client.CreateObject(u.CUIAutomation,interface=u.IUIAutomation)
    create=c.OleDLL('shell32').SHCreateItemFromParsingName
    create.argtypes=[c.c_wchar_p,c.c_void_p,c.POINTER(GUID),c.POINTER(c.POINTER(shell._ShellItem))]
    item=c.POINTER(shell._ShellItem)()
    create(str(tmp),None,c.byref(shell._ShellItem._iid_),c.byref(item))
    window=QWidget()
    window.setAttribute(Qt.WA_ShowWithoutActivating)
    window.setWindowFlag(Qt.WindowTransparentForInput,True)
    window.setWindowOpacity(0)
    window.resize(720,560)
    window.show()
    browser=comtypes.CoCreateInstance(GUID('{71f96385-ddd6-48d3-a0c1-ae06e8b055fb}'),ExplorerBrowser,1)
    rect=w.RECT(0,0,680,460)
    browser.SetOptions(1|8|128)
    browser.Initialize(int(window.winId()),c.byref(rect),None)
    try:
        browser.BrowseToObject(item,0)
        QTest.qWait(980)
        view=browser.GetCurrentView(c.byref(shell.IShellView._iid_))
        handle=view.GetWindow()
        assert handle
        from shanji.windows.shell_hit import _process,_class
        assert _process(handle)==os.getpid()
        print('view',_class(handle),flush=True)
        folder=view.QueryInterface(shell._FolderView2)
        for i in range(3):
            obj=folder.GetItem(i,c.byref(shell._ShellItem._iid_))
            label=shell._display_name(obj,0)
            path=shell.path_from_view(view,i,label)
            assert path and path.parent==tmp
            print('native item',i,path.name,flush=True)
        acc=api.ElementFromHandle(handle)
        control=api.CreatePropertyCondition(u.UIA_ControlTypePropertyId,u.UIA_ListItemControlTypeId)
        nodes=acc.FindAll(u.TreeScope_Descendants,control)
        assert nodes.Length == 3
        from shanji.windows import shell_hit
        target = shell_hit.View(handle, os.getpid(), False, None)
        actual = set()
        for i in range(nodes.Length):
            node = nodes.GetElement(i)
            box = node.CurrentBoundingRectangle
            pt = u.tagPOINT((box.left+box.right)//2, (box.top+box.bottom)//2)
            # Only our own child tree. Do not hit-test the real desktop under
            # a transparent test surface, or enumerate a user's ShellWindows.
            scoped = SimpleNamespace(ElementFromPoint=lambda point, n=node:n,
                                     CompareElements=api.CompareElements,
                                     RawViewWalker=api.RawViewWalker)
            with patch.object(shell_hit, 'resolve_item',
                              side_effect=lambda h, idx, name, **kw:
                              shell.path_from_view(view,idx,name) if h==handle else None):
                match=shell_hit._resolve(scoped,u,pt,target,node)
                assert match and match.path.parent==tmp
                actual.add(match.path.name)
        assert actual == {'报价清单.xlsx','设计图.pdf','项目说明.txt'}
        print("Three real Windows Shell items matched in the isolated view")
    finally:
        browser.Destroy()
        window.close()


if __name__=='__main__':
    app=QApplication([])
    with tempfile.TemporaryDirectory() as root:
        for name in ('报价清单.xlsx','设计图.pdf','项目说明.txt'):
            (Path(root)/name).write_bytes(b'sample')
        browser_check(Path(root))
