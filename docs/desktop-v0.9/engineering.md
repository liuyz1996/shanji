# v0.9.0 工程与复测说明

以 [v0.8.2 性能试用版](../switch-review/README.md) 为基础。界面仍由 Python、PySide6 和 Qt WebEngine 组成。HTML 参考页与离线交互原型保持冻结。应用通过 [本地脚本白名单](../../shanji/desktop/web.py) 装载交互模块，原生边签和分离预览使用 Qt 控件。

## 模块与约束

| 模块 | 职责 | 回归要点 |
| --- | --- | --- |
| [changes.js](../../ui/changes.js) · [editor.js](../../ui/editor.js) · [editguard.js](../../ui/editguard.js) | 统一编辑草稿、内容转换、原文、差量撤销 | 文字保留最新版。旧版正文与旧标题冲突时分别保留。文件任务标题与文件名互不覆盖。撤销遇到同字段后续编辑会停止。 |
| [discovery.js](../../ui/discovery.js) · [viewport.js](../../ui/viewport.js) | 分类、来源和项目过滤，按需构建长列表 | 记忆按当时的内容和备注查找，保留历史索引。只有已加载的区域需要生成完整按钮和图片。 |
| [workbench.js](../../ui/workbench.js) · [floating.js](../../ui/floating.js) | 大小窗口、草稿保护、阅读锚点和客户颜色 | 在当前会话中按窗口、项目、分类和搜索隔离阅读位置。追加导入不覆盖被打断的草稿和阅读位置。 |
| [intake.js](../../ui/intake.js) · [workspace.js](../../ui/workspace.js) | 收取去重、写入回执、改归属和前一步撤销 | 仅同组内容复用前一步。取消改归属不取消收取。检查重试反馈与实际落库数量。 |
| [importing.js](../../ui/importing.js) · [review.js](../../ui/review.js) | 组合、挑选、暂存未提交的客户批次 | 用户显式标记或勾选。临时分组不读取对话、文件名或原件正文来判断身份。 |
| [suggestions.js](../../ui/suggestions.js) · [picker.js](../../ui/picker.js) · [folders.js](../../ui/folders.js) | 项目全路径、拼音与模糊联想、真实目录核对 | 虚拟层级追加新编号并复用已有层级。真实路径由受信目录编号解析。换文件后仅保留同一原件已授予的复制选择。 |
| [edge.py](../../shanji/desktop/edge.py) · [peek.py](../../shanji/desktop/peek.py) · [peek.js](../../ui/peek.js) | 边签、待办和图片预览、手动固定、设置 | 折叠时请求有限的置顶项目摘要。预览从页面已解码的图像获得缩略图，文件地址需匹配工作区登记的附件。 |
| [工作区](../../shanji/storage/workspace.py) · [真实文件关联](../../shanji/storage/references.py) | SQLite 保存与校验、文件引用、可选小副本 | 维持当前存储版本。保留供旧版本读取的字段。副本仅在符合类型与大小限制后写到闪记自有存储。 |

## 使用隔离样例重跑

在已安装项目依赖的 Windows 环境中从仓库根目录启动。交互试用应使用专用演练窗口，避免把测试样例混入用户工作区。

```powershell
.\.venv\Scripts\python.exe -B -m qa.desktop_trial
```

[演练脚本](../../qa/desktop_trial.py)准备 50 项、863 条记录和临时 PDF，点击演练素材后走桌面导入入口。脚本不安装系统热键，不抓取聊天，不读取个人剪贴板。全部数据都在新建的临时工作区里，运行结束后自动清理该演练的临时目录。

若电脑操作工具在主窗口隐藏后无法列出 Qt.Tool，可只在演练中使用 `--edge-window` 让同一个边签控件成为独立可枚举窗口。生产启动方式不变。常规隐藏与四边测试见 [test_preview_parity.py](../../qa/test_preview_parity.py)。

### 回归、对照与性能

两个对照命令分别接收一个尚不存在的输出目录。命令只保存对应控件，不截取整张桌面。基准耗时用于前后比较，不作为跨设备的固定延时承诺。

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -B -m unittest discover -s tests -v
& $python -B -m unittest qa.risk qa.surface -v
& $python -B -m unittest discover -s qa -p "test_*.py" -v
& $python -B -m qa.benchmark_switch --rounds 5
$run = Join-Path $env:TEMP ("Shanji-QA-" + [guid]::NewGuid())
& $python -B -m qa.desktop_parity (Join-Path $run "geometry")
& $python -B -m qa.review_parity (Join-Path $run "changes")
```

使用 [质量检查](../../tools/quality.py)校验冻结原型、脚本语法、复杂度和静态规则。最终检查覆盖 40 个客户端 Python 文件和 24 个桌面脚本，Lizard 检查 1,331 个函数，最多 100 行非注释代码，最高圈复杂度 20。Ruff、Pylint、ESLint 与空白检查通过。

### 交付校验

按 [rebuild.cmd](../../rebuild.cmd) 的打包配置生成 Windows x64 文件夹，运行 `python -B tools/check_bundle.py 路径\Shanji`。包内界面与快捷检索模块应与仓库源码一致。启动、图片收取和文件关联均走隔离自检。普通自检同时断言一条待办不会在资料里搜出，而且能在待办里命中。

| 文件 | SHA-256 |
| --- | --- |
| Shanji.exe | `05b3659cc838f4014755da12e61cf2ce2545b1b5194d1c6748bc16e6f3bfe7d4` |
| 闪记-v0.9.0-原型补齐-Windows-x64.zip | `4b19f88fb2133701fbad0f2a9af95a851fe4eb8d8beabc7b3a6a233eb5ae858b` |

压缩包含程序、相邻的 `_internal` 依赖、使用说明和独立报告。发布目录不包含用户数据库、演练库、个人日志或桌面截图。
