# 闪记 Windows 开发工程

**首要验收标准是界面和交互与《闪记-按键点选.html》一致。** 先用同一份 HTML 验收两种运行方式，再接真实数据。工程中的记录仍然是示例，退出会丢失，请勿存放正式工作资料。

## 在公司电脑启动

解压到可写目录，安装 64 位 Python 3.13，确认终端能运行 python。首次启动需要联网从公司允许的软件源安装 Qt，下载约 260 MB。双击以下任一文件即可，依赖只装在当前目录 .venv 中。

| 入口 | 怎么操作 |
|---|---|
| reference.cmd | 在完整模拟桌面上按 Alt 点微信消息，观察选项目、改用途、撤销。Alt+C 开关主面板。用于核对原版交互。 |
| run.cmd | 打开无边框置顶浮窗。按住标题空白拖动。点减号收起后，在 Windows 通知区域单击闪记图标恢复，右键可暂停按键点选、演示导入或退出。按住 Alt 单击闪记以外的文字，支持的控件会带入选区或文字。没有读到文字时，直接在顶部粘贴或输入。 |
| test.cmd | 运行隐藏窗口测试。随后运行单元测试，全部成功时退出码为 0。 |

命令行也能启动。将终端切到解压目录后运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --smoke
.\.venv\Scripts\python.exe main.py
```

## 快捷键冲突检测

打开顶部「…」，在「导入按键」下点击「检测快捷键冲突」。选择新按键会先提示可能受影响的操作。点击「检测并应用」后，在 12 秒内按住候选键并左击闪记外的空白区域。测试点击不读取内容。收到组合键才在本次运行中切换，超时、取消、关闭菜单均保留旧按键。重新启动使用 Alt。

通过只表示闪记收到了这次事件。其他软件也可能响应同一组合键，检测无法列出所有占用者。若遇到冲突，可换键或从托盘暂停按键点选。新版使用运行锁避免重复安装鼠标钩子，运行旧便携版时请先从托盘退出旧版。

## 查日志

右键托盘图标，选「打开日志目录」。默认位置为 `%LOCALAPPDATA%\Shanji\logs`，写入失败时尝试 `%TEMP%\Shanji\logs`。桌面日志为 shanji.log，原型和自动检查分别使用 reference.log 和 smoke.log。每个日志约 2 MiB 后轮换，最多保留 5 份历史文件。用 `run.cmd --debug` 查看窗口尺寸变化。

| 现象 | 检查事件 |
|---|---|
| 双击未打开 | 查 app.lock_failed、web.load_failed、bridge.library_missing、python.unhandled |
| 按键无反应 | 先查 hook.installed 或 hook.failed，再查 shortcut.check 的 waiting、passed、timeout 状态 |
| 只能手动粘贴 | 按同一进程的 id 对照 capture.start 和 capture.end。empty 表示无文字，busy 表示前一次仍在读取，timeout 表示超过 500 毫秒，error 对应 capture.error 的调用栈 |
| 面板显示异常 | 查看 web.console 的行号和错误类型，以及 web.terminated 的退出码 |

日志记录时间、进程、线程、模块、事件、异常类型及代码位置。默认不记录导入正文、剪贴板、原始异常消息、鼠标坐标或完整网页控制台内容。排查时记下时间和复现步骤即可。

## 代码分工

| 位置 | 职责 |
|---|---|
| main.py、shanji/app.py | 启动、依赖组装、运行锁、退出清理 |
| shanji/desktop/ | 浮窗位置、Qt WebChannel 桥接和托盘 |
| shanji/services/ | 取词超时与过期结果处理、改键检测和回退 |
| shanji/windows/ | Win32 接口、鼠标钩子、UI Automation 和标准编辑框选择区 |
| shanji/diagnostics.py | 日志轮换与异常处理 |
| ui/ | reference.html 保留原型，desktop.js 只在桌面端注入 |
| tests/、shanji/smoke.py | 单元测试、隐藏浏览器界面回归 |

Windows 钩子只派发点击信号。控制器把读取函数交给取词服务，工作线程访问系统控件。界面线程接收最终结果，通过 JSON 编码传给原型的 quickImport。快捷键测试经过独立信号，不进入取词流程。

### 为什么保留 1320 × 820 的网页视口

356 × 572 是主面板尺寸，372 × 436 是导入面板尺寸，二者都不是网页视口尺寸。若直接把 WebEngine 缩为面板大小，原型中多条媒体查询会改变标题栏、内边距和卡片。当前实现将网页设为基准视口，在内部居中面板，外层透明窗口只显示面板、弹层和反馈所在区域。窗口留有阴影边距，外框尺寸会略大于内容。参考图中的单位为 CSS 像素，125% 缩放下的截图像素会不同。

## 当前交付边界

- 已有原型对照模式、浮窗宿主、托盘、演示文字导入和自动检查。实测截图在 preview 目录。测试运行环境为 Windows、Python 3.13.2、PySide6 6.12.1。
- 已接入全局按键点选。受控件和应用权限影响，部分程序无法取词。文件仅可能取得显示名称，系统级鼠标跟随、持久化和安装程序尚未实现。网页内的模拟来源、随手写和跟随模式请在 reference.cmd 中体验。浮窗模式隐藏模拟桌面，相关原型设置不会控制真实桌面。
- test.cmd 检查面板尺寸、候选项目数量与去重、转待办、反馈显示和重新展开。它不会模拟真实系统拖动、跨屏、全局热键或验证所有像素。
- 基准文件 SHA-256 为 13BE8AFF80F4BD58B518E566F07201E1996FC83067F1AA2CF246FFA9BC3F4D13。
