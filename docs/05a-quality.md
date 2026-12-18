# 05A · 代码整改和本地检查

依据 [开发规范](04-engineering-standard.md) 实施。此阶段只拆分职责、增加明确的原生 API 防护和复跑工具，尚未启用新产品功能。

| 函数 | 整改前圈复杂度 | 整改后 | 整改后非注释行 | 抽出的职责 |
| --- | ---: | ---: | ---: | --- |
| Desktop.fit | 35 | 19 | 28 | 快捷窗口状态、上一窗口显示与定位 |
| LogArchive.entries | 25 | 10 | 25 | 日志分卷尾部读取、检索和过滤 |
| validate | 36 | 5 | 10 | 项目、卡片和历史附件校验 |
| HotClick.mouse | 22 | 8 | 12 | 识别组合键、按下及跟踪松开 |
| run | 23 | 18 | 61 | 重复实例转发、接收本地命令 |
| document.ondrop | 22 | 6 | 12 | 对话框接收与项目选择器接收 |

Windows 图标资源函数在调用前检查可调用性，缺失或不可调用时显示备用图标。保留原生句柄释放逻辑。首次调用 Pylint 时动态 Qt 信号出现误报；允许 PySide6 扩展和动态 `connect` 成员后，仍然保留 E1102 规则并修复了图标接口告警。

## 验证证据

- [本地检查脚本](../tools/quality.py) 校验两份 HTML 哈希，检查 26 个 Python 文件和 8 个桌面 JavaScript 文件。Lizard 报告 427 个函数、最长 NLOC 70、最大 CCN 20、超限 0。Ruff、Pylint、ESLint 和差异空白检查均通过。
- 针对数据、日志、鼠标和图标的 38 项隔离检查，以及退出、浮窗和快捷导入的 18 项检查均通过。另验证独立命名的两进程 IPC，show、restart、quit 三种指令各触发一次回调。导入和快捷键后拖放的 21 项检查通过。
- 后续功能阶段再次运行检查。历史代码执行全工程规则，新增交互模块还执行 [更严格的 JS 规则](../tools/eslint.config.mjs)。检查工具是开发依赖，不进入用户运行包。

## 在 Windows 工程根目录复跑

使用项目虚拟环境和 Node.js 24。测试机 Node.js 为 24.15.0。以下命令的安装步骤只需首次执行，之后检查可离线运行。

```powershell
.\.venv\Scripts\python.exe -m pip install -r tools/requirements-check.txt
npm.cmd --prefix .qa-tools install --ignore-scripts --no-fund --no-audit eslint@10.17.0
.\.venv\Scripts\python.exe tools/quality.py
.\.venv\Scripts\python.exe prototype/check.py
.\test.cmd
```

检查的覆盖范围、工具例外和企业云端扫描的限制见 [工程规范](04-engineering-standard.md)。
