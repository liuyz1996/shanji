# 06D · Windows 运行包验证

## 如何使用

收到运行包时，保留 `Shanji.exe` 及同级的 `_internal` 目录，完整解压后双击程序。无需另外安装 Python。第一次使用可点标题新建项目，也可以从未分类开始。如已有在运行的旧版本，先保存并退出，再打开新包，避免单实例机制唤回旧版本。

- 更新包不删除历史数据。正式运行会使用当前账户已有的闪记目录，重启时保留已保存的内容。不将未确认的暂存清单作为已保存材料。
- 程序没有安装服务或加入自启动。Windows 包未做数字签名，交付前还没有在另一台全新电脑上安装验收。公司设备应遵守本地软件使用规则。
- 想只看界面，可以先用 [HTML 原型](03-prototype.md)，无需启动实际工作区。

## 复现构建

64 位 Windows、Python 3.13.2、PySide6 6.12.1、comtypes 1.5.0、PyInstaller 6.22.3。用 [rebuild.cmd](../rebuild.cmd) 准备 UI Automation 类型库并构建单目录包，随后运行 [check_bundle.py](../tools/check_bundle.py)。也可以单独检查自己刚构建或重新解压的可信目录。

```powershell
.\.venv\Scripts\python.exe tools\check_bundle.py dist\Shanji
```

实际测试使用新的虚拟环境，按 [开发提交 a3d6898](https://github.com/liuyz1996/shanji/commit/a3d689861fa5a1302382e9927d1fd62f77c458a6) 中的程序、界面文件和构建参数运行。输出 64 位 Windows 应用，PE 机器类型 0x8664。程序目录 3,139 个文件，共 594,704,205 字节。构建时 PyInstaller 提示未找到 Qt.labs.assetdownloader 的私有 QML 插件；工程没有使用 QML 下载器。保留警告，不补装不相关的插件。

## 独立校验

1. 校验包内 QtWebEngineProcess 和 21 个界面文件。二进制与 `reference.html` 按字节比较，脚本、样式、SVG 和说明允许平台换行差异。
2. 从实际 EXE、临时构造的 Windows 快捷方式和源码 ICO 中取 64 × 64 图像。三者解码像素与 PNG 字节一致。未读取真实快捷方式。
3. 在独立临时目录设置本次进程的用户数据路径。只执行 `--smoke`，没有安装全局钩子、启动个人工作区或读取平时的日志。检查窗口、导入、三置顶三最近、待办、反馈、重开、改键和 F1–F4。
4. 程序退出码为 0，新生成一份测试日志，包含打包模式、启动检查通过和正常退出，未见异常事件，未创建 SQLite 工作区。正式模式的写入与重开由源码集成测试单独验证。

GitHub 同步的是源码、构建流程、检查脚本与报告。生成的运行包本地交付，未将依赖目录、运行日志或工作区推到仓库。
