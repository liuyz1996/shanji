# 闪记 v0.8.0 · 交付目录

先读 [Windows 桌面端](17-desktop.md)、[原型与实测截图对照](desktop-v0.8/index.html) 和 [最终验收](18-desktop-tests.md)。[悬浮窗口交互原型](../prototype/light-desk/index.html) 可直接下载打开。Windows 桌面端默认使用 Alt 加鼠标右键，以下早期记录保留了当时的快捷键和布局。

## v0.7.0 同键收藏与图片


该版本先读 [同键收藏与图片预览](15-same-key-images.md) 和 [电脑操作与易用性测试](16-usability.md)。[同键 HTML 原型](../prototype/intent/index.html) 可独立打开。使用真实客户端时，在 50 个项目中输入首拼即可定位，快捷窗口会优先保留手头未完成的草稿。

## v0.6.0 手动收集与阶段原型

先读 [收集指南](09-collection.md) 和 [v0.6.0 验收与未完成项](14-validation.md)。下载 [单文件体验页](../prototype/stages.html) 后用浏览器打开，切换五个模拟场景。手动收集已在本地软件中实现，其他四部分用于评审。

| 进度 | 文档或原型 | 代码 |
| --- | --- | --- |
| 处理空输入 | 修复快捷导入时新建项目无响应 | [d010653](https://github.com/liuyz1996/shanji/commit/d0106530ced0e66ad98e05b09fa20f1affe3eccd) |
| 手动收集 | [第 1 阶段说明](09-collection.md) · [收集原型](../prototype/collect/index.html) | [b7ff193](https://github.com/liuyz1996/shanji/commit/b7ff1937acecc1f3ceab6d3462e12ac1374e9ac6) |
| 确认后再总结 | [第 2 阶段说明](10-batch.md) · [批量原型](../prototype/batch/index.html) | [e824642](https://github.com/liuyz1996/shanji/commit/e8246428fa85255414032ad9b377d90a742b7e5e) |
| 文档写作 | [第 3 阶段说明](11-writing.md) · [插图预览](../prototype/writing/index.html) | [3b4cbd0](https://github.com/liuyz1996/shanji/commit/3b4cbd021a9d6791ff943690a58a9814b7139a16) |
| 跨应用收集 | [第 4 阶段说明](12-assistant.md) · [桌面助手](../prototype/assistant/index.html) | [9c7eab3](https://github.com/liuyz1996/shanji/commit/9c7eab379836013c77f6be4f7ac42eec7542271b) |
| 表格与演示 | [第 5 阶段说明](13-addins.md) · [插件原型](../prototype/addins/index.html) | [2ae5910](https://github.com/liuyz1996/shanji/commit/2ae591096565071f863571eeafc6d8bb5a8b5351) |
| 一页体验 | [离线切换五个阶段](../prototype/stages.html) | [b7265ad](https://github.com/liuyz1996/shanji/commit/b7265aded8a2c0442a5825c3d824856e30eb8088) |
| Windows 实装 | 仅第 1 阶段接入正式客户端，后续阶段为原型 | [71fee3d](https://github.com/liuyz1996/shanji/commit/71fee3d3a314545648060d16b7397282641423b9) |

原型集合由 `python tools/prototype_hub.py` 生成，运行 `python tools/check_hub.py` 检查宽屏和窄屏入口。

## 本地打开

下载完整源码并解压。保留原有目录，打开 [项目手册](index.html) 可连续阅读 29 章，使用浏览器的查找功能可在全文中搜索。

| 入口 | 怎么用 |
| --- | --- |
| [v0.5 原型](../prototype/standalone.html) | 这一份可以单独下载后用浏览器打开。材料和项目均为模拟数据。 |
| [设计稿](design/index.html) | 核对四个核心组件的外观。 |
| [原型与桌面对照](compare.html) | 可并排、叠图、拖动分隔线或用左右键调整。窄屏默认叠图。 |
| [程序说明](../README.md) | 从工程根目录启动、测试或打包 Windows 应用。 |

GitHub 文件页用于查看源码和 Markdown。浏览器交互需要下载对应文件。Windows 运行包独立本地交付，其校验值和复现方法均已记录。

## v0.5.0 历史提交

| 阶段 | 文档 | 内容 | 提交 |
| --- | --- | --- | --- |
| 00 | [原有问题与图标](00-baseline.md) | 文件分类、真实本地图标与备用样式 | [618d6cf](https://github.com/liuyz1996/shanji/commit/618d6cf4f8172f48316903f333275a2ca6bf2666) |
| 01 | [产品审批与市场对照](01-product.md) | 7 组参照、需求和操作数目标 | [1beccf4](https://github.com/liuyz1996/shanji/commit/1beccf404eb30bec13b93360a55d01cdd94b43d2) |
| 02 | [UI 设计](02-ui.md) | 画板、状态、尺寸、字重和视觉规则 | [0414a35](https://github.com/liuyz1996/shanji/commit/0414a35943ab60d7993e8f3b8962e8504ee09456) |
| 03 | [HTML 交互原型](03-prototype.md) | 50 个项目和 4 个可复现场景 | [285d6ae](https://github.com/liuyz1996/shanji/commit/285d6ae5b582a3cf6fabe92b9d295963ec3d7e00) |
| 04 | [客户端架构](04-architecture.md) | 模块边界、保存时序和回退方法。另有[开发规范与依据](04-engineering-standard.md) | [a5f63dd](https://github.com/liuyz1996/shanji/commit/a5f63dd8df05d1942bee85ba88b3400683016620) |
| 05A | [工程整改](05a-quality.md) | 拆分六处高复杂度逻辑，加入质量检查 | [7222b64](https://github.com/liuyz1996/shanji/commit/7222b64539b05f0becb630c501d6ab53b5a2f0c4) |
| 05B | [收下前的核对](05b-batch.md) | 同名材料移出、撤销和最终副本 | [fb0b9b6](https://github.com/liuyz1996/shanji/commit/fb0b9b6f6806f5aab60e62edfe6f47d3745d8cac) |
| 05C | [检索与待整理](05c-discovery.md) | 按原话回查、跨项目分配 | [5ebdaeb](https://github.com/liuyz1996/shanji/commit/5ebdaeb28e2afa137afc28b34de61dbd2c59868f) |
| 05D | [任务日期](05d-dates.md) | 本地日历与保留原状态 | [95469ec](https://github.com/liuyz1996/shanji/commit/95469ec3c906e98ad410a1e71243ef6fc49dbc45) |
| 06A | [测试计划](06-plan.md) | 先列验收项、隔离条件和验证方式 | [e81a170](https://github.com/liuyz1996/shanji/commit/e81a17003910bb78eac2bfc78d891ed44cea8d90) |
| 06B | [独立复核](06-review.md) | 无效项目、草稿、长检索词与重启 | [4d695dc](https://github.com/liuyz1996/shanji/commit/4d695dccf4731af7d5f263a2782c5b801c1cead7) |
| 06C | [操作与易用性](06-usability.md) | Qt 事件、操作数和缩放边界 | [a3d6898](https://github.com/liuyz1996/shanji/commit/a3d689861fa5a1302382e9927d1fd62f77c458a6) |
| 06D | [初次打包](06-bundle.md) | Windows 资源与隔离启动 | [7084a2b](https://github.com/liuyz1996/shanji/commit/7084a2b90de059498145123757c66988553c5959) |
| 06E | [首轮回归](06-test.md) | 190 个用例与首轮缩放数据 | [ffb6abf](https://github.com/liuyz1996/shanji/commit/ffb6abfed236186796c66690858c363719a08d52) |
| 07A | [初次对照](07-first-pass.md) | 实现缺口和首轮测量结果 | [af19164](https://github.com/liuyz1996/shanji/commit/af19164ed797324c830915cdc9f6d0747a37d48e) |
| 07B | [对照后修复](07-fixes.md) | 最终程序代码、编辑与重试保护 | [aa9ff3b](https://github.com/liuyz1996/shanji/commit/aa9ff3b1b19b20e4a49bb09b71f7de02a90f039d) |
| 07C | [最终验收](07-results.md) | 199 项全量回归、308 次缩放复测和最终运行包校验 | [6d2bc01](https://github.com/liuyz1996/shanji/commit/6d2bc01563d9878154fe7a988f7dbfe9d8dd17f7) |
| 07D | [原型逐项对照](07-parity.md) | 7 组对照、偏差说明、未实现项和离线手册 | [2f9f2d8](https://github.com/liuyz1996/shanji/commit/2f9f2d8051651d60dfd230a64369bb37e01568dc) |

## 修改文档后重新生成手册

在根目录用已有项目虚拟环境运行以下命令。Markdown 仅为文档构建依赖。手册本身不要求安装 Python。

```powershell
.\.venv\Scripts\python.exe -m pip install -r tools/requirements-docs.txt
.\.venv\Scripts\python.exe tools/handbook.py
.\.venv\Scripts\python.exe tools/check_docs.py
```

检查脚本在隔离的 Qt WebEngine 中查看离线图片、字体、链接、章节和 360、390、768、940、1280 五档宽度。它也会操作对照页的七个画面、前后切换、鼠标分隔线、键盘微调与手册窄屏目录。
