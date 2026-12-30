"""Chinese labels shared by the log viewer and its full-session search."""
import re


_LABELS = {
    "app.start": "闪记启动", "app.ready": "闪记已就绪", "app.exit": "应用退出",
    "app.event_loop_start": "开始处理界面事件", "app.event_loop_end": "结束处理界面事件",
    "app.command_sent": "已发送应用指令", "app.command_received": "收到应用指令",
    "app.command_skipped": "已跳过应用指令", "app.command_failed": "应用指令发送失败",
    "app.lock_failed": "无法锁定工作区", "app.reactivation_unavailable": "无法唤回已有窗口",
    "app.quit_requested": "退出前保存", "app.exit_flush": "退出前检查保存结果",
    "app.restart": "重新启动", "runtime.ready": "运行环境已就绪",
    "workspace.open": "打开工作区", "workspace.read_ready": "工作区读取完成",
    "workspace.import_result": "导入结果已核对",
    "workspace.commit": "本地保存成功", "workspace.batch_start": "开始保存",
    "workspace.stage_failed": "保存过程中断", "workspace.save_failed": "保存失败",
    "workspace.retry": "正在重试保存", "workspace.retry_pending": "等待重试保存",
    "workspace.read_failed": "工作区读取失败", "workspace.load_failed": "工作区加载失败",
    "workspace.open_failed": "工作区打开失败", "workspace.closed": "工作区已关闭",
    "workspace.exit_cancelled": "保存失败，已取消退出", "workspace.recovered": "已修复工作区",
    "workspace.partial_cleanup_failed": "临时副本清理失败",
    "web.ready": "界面已就绪", "web.load_start": "开始加载界面",
    "web.scripts_dispatched": "已加载界面脚本", "web.terminated": "界面渲染进程已结束",
    "web.exception": "界面脚本异常", "web.console": "界面诊断", "web.load_failed": "界面加载失败",
    "web.script_load_failed": "界面脚本加载失败", "bridge.library_missing": "界面通信组件缺失",
    "python.unhandled": "程序异常", "thread.unhandled": "工作线程异常",
    "callback.unhandled": "回调异常", "ui.watch_unavailable": "无法监测界面响应",
    "ui.process_sample": "窗口与进程占用采样",
    "ui.heartbeat_late": "界面响应超时", "ui.heartbeat_resumed": "界面恢复响应",
    "capture.start": "开始取词", "capture.end": "结束取词", "capture.error": "取词异常",
    "capture.read_start": "读取选中内容", "capture.read_end": "读取结束",
    "capture.worker_start_failed": "取词线程启动失败", "capture.late_result": "已忽略迟到的取词结果",
    "capture.skipped": "连续点选过快", "selection.route": "选择取词方式", "selection.skip": "跳过取词",
    "attachment.begin": "写入附件", "attachment.end": "附件处理结束",
    "attachment.write_failed": "附件写入失败", "attachment.commit": "附件副本已保存",
    "attachment.locate_failed": "定位附件失败", "attachment.begin_failed": "无法创建附件副本",
    "attachment.locate": "定位附件", "diagnostics.fallback": "已切换到临时日志目录",
    "window.drag": "移动或缩放完成", "window.drag_start": "开始移动或缩放",
    "window.fold": "贴边收起", "window.hide": "收起面板", "window.reopen": "展开面板",
    "window.close": "保存后关闭窗口", "app.quit_cancelled": "已取消退出",
    "app.stale_flush": "忽略已取消的退出回调",
    "window.drag_ignored": "已忽略拖动", "window.fit": "调整窗口尺寸", "window.reset": "恢复窗口位置",
    "picker.focus_repair": "恢复导入窗输入焦点",
    "picker.shown": "显示导入窗口", "picker.open": "启动快捷导入", "picker.deliver": "传递导入内容",
    "picker.deferred": "等待上一次导入结束", "picker.resume": "恢复导入",
    "picker.dismiss": "收起导入窗口", "picker.restore": "回到主面板",
    "picker.outside_press": "在窗口外按下", "picker.outside_click": "在窗口外点击",
    "hook.installed": "快捷键已启用", "hook.removed": "快捷键已解除", "hook.failed": "快捷键启用失败",
    "shortcut.trigger": "触发快捷导入", "shortcut.check": "快捷键检测",
    "shortcut.clipboard": "主动收取剪贴板", "shortcut.mode_changed": "更改剪贴板收取方式",
    "clipboard.unavailable": "暂时无法读取剪贴板", "hook.keyboard_failed": "键盘收藏不可用",
    "preview.failed": "生成图片预览失败", "media.smoke": "图片收藏自检",
    "log.open": "查看本次日志", "logs.cleanup": "清理历史日志", "logs.open_failed": "日志打开失败",
}
_CAPTURE = {"ok": "取词成功", "timeout": "取词超时", "cancelled": "已取消取词",
            "empty": "未读取到文字", "busy": "上次取词尚未完成", "error": "取词失败"}


_CLIP_TYPES = {
    "image": "剪贴板图片待确认", "files": "剪贴板文件待确认", "text": "剪贴板文字待确认",
    "error_large": "图片超出大小或尺寸限制", "error_empty": "剪贴板无可收取内容",
    "error_files": "没有可关联的本地文件", "error_busy": "剪贴板被占用",
    "error_textLimit": "文字超出大小限制", "error_invalid": "图片格式无效",
}


def _capture_title(code, detail):
    if code == "capture.clipboard":
        return _CLIP_TYPES.get(detail.removeprefix("kind="), "剪贴板内容检查")
    if code == "capture.start" and "origin=clipboard" in detail:
        return "开始处理剪贴板"
    if code == "capture.end":
        if "origin=clipboard" in detail:
            return "剪贴板处理完成" if "status=ok" in detail else "剪贴板内容未能导入"
        status = re.search(r"status=(\w+)", detail)
        if status and status[1] in _CAPTURE:
            return _CAPTURE[status[1]]
    return None


def log_title(line):
    header, sep, tail = line.partition(" | ")
    message = tail.partition(" | ")[0] if sep else line
    code, _, detail = message.partition(" ")
    if code == "web.activity" and "操作 " in detail:
        return detail.split("操作 ", 1)[1].partition(" picker=")[0]
    if code == "diagnostics.level":
        return "已开启详细记录" if "detail=True" in detail else "已关闭详细记录"
    if code == "window.transparency":
        value = re.search(r"percent=(\d{1,3})\b", detail)
        return "背景透明度" + (f"调至 {value[1]}%" if value else "已调整")
    if code == "window.pin":
        return "已固定窗口" if "True" in detail else "已取消固定"
    if code == "hook.enabled":
        return "恢复按键点选" if "True" in detail else "暂停按键点选"
    if code == "preview.ready":
        return "图片预览已生成" if "success=True" in detail else "图片暂无预览"
    if code.startswith("capture."):
        title = _capture_title(code, detail)
        if title:
            return title
    if code in ("call.enter", "call.exit"):
        label = "进入" if code == "call.enter" else ("异常退出" if "status=raised" in detail else "返回")
        return label + " " + header.rsplit(" ", 1)[-1]
    return _LABELS.get(code, message)
