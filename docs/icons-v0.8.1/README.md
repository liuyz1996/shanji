# 闪记应用图标 · 第二轮

这里保留早期选型记录。v0.8.1 最终采用[后续组合方案](../design/mark-study/README.md)的 G「折角与指针」。界面内的操作图标单独调整，快捷键、文件规则和收取流程保持原样。

![每款的彩色版、单色版和反白效果](choices.png)

## 如何比较

在电脑上用浏览器打开 [index.html](index.html)。点击图案或者按左右方向键切换，数字 1 至 9 对应 01 至 09，0 对应 10。点击截图可放大，Esc 关闭。悬浮窗和资料管理页可切到原版对比。快速导入和文件图标页展示各方案共用的操作图标。

建议先看 **01 选段**、**06 松鼠**、**09 折带**。01 表达选中客户原话，06 用卷尾轮廓暗示收藏，09 用折出书签的青绿色带子延续桌面界面的配色。在实际使用中，能否在一排图标里认出它，比大图的细节更重要。

| 参考实图与出处 | 我们从实图中看到的特点 | 闪记方案 |
| --- | --- | --- |
| [Things](https://apps.apple.com/cn/app/things-3/id904280696?mt=12) | 简单的勾选动作成为图标主体 | 01 选段、02 落点、07 摘引各表达一个动作 |
| [Dropover](https://apps.apple.com/us/app/dropover-drag-drop-shelf/id1355679052?mt=12) | 用前后错开的纸页暗示暂存 | 04 叠卡用三张错开的卡片表示多项目 |
| [Bear](https://apps.apple.com/ua/app/bear-markdown-notes-journal/id1091189122?mt=12) | 单色侧脸依靠轮廓辨认 | 05 飞燕强调速度，06 松鼠强调收藏 |
| [Linear](https://linear.app/brand) | 用切口和空隙保持小图辨识度 | 08 闪隙让留白成为闪电，10 回形针用线条表现关联 |
| [Obsidian](https://obsidian.md/blog/new-obsidian-icon/) | 先让外形在单色下成立，再用明暗交代折面 | 03 快捷键以两层表现键帽，09 折带以斜面表现书签 |

以上是根据官方页面做出的设计判断。配图只包含闪记的自绘矢量图和模拟数据。布局同时参考 [Apple 应用图标指南](https://developer.apple.com/design/human-interface-guidelines/app-icons/) 和 [Windows 应用图标设计指南](https://learn.microsoft.com/en-us/windows/apps/design/iconography/app-icon-design)。只有主动点击参考链接才会打开外部网页。

## 界面图标与截图

- 三个入口里的「资料」「待办」「收藏」共用叠页、方框勾和星形。选中时用实心和反白细节区分。
- 「收取」用向下进入托盘的箭头，输入框的提交操作保留向上箭头。
- 常见文件显示彩色后缀角标。快捷方式保留箭头，已有本地程序图标继续沿用原有加载路径。
- [小窗 01](floating-01.png) · [小窗 06](floating-06.png) · [小窗 09](floating-09.png) · [资料管理](library-09.png) · [快速导入](quick.png) · [文件图标](filetypes.png)

## 复现与导出

在项目根目录运行。截图和导出各用一个新目录，避免覆盖已有输出。

```powershell
.\.venv\Scripts\python.exe -B -m unittest -v tests.test_visual_identity tests.test_file_icons qa.test_icons qa.test_compact_picker qa.test_typography qa.test_workbench qa.test_usability
.\.venv\Scripts\python.exe -B -m qa.icon_scenes .\icon-screens
.\.venv\Scripts\python.exe -B -m qa.export_icon_choices .\icon-export --screens .\icon-screens
```

- 01 至 10 每款均含彩色 SVG、独立的单色 SVG 和 Windows 多尺寸 ICO。ICO 含 16、20、24、32、40、48、64、128、256 像素九层。单色版对重叠区域专门留了间隔。
- 截图脚本在隔离的 Qt 窗口中注入样例数据，只替换预览用的标志。每张图核对实际绘制的图案，以排除前一帧残留。任务栏是浅色和深色背景模拟，未更改 Windows 任务栏或系统托盘。
- 带上 `--screens` 后，导出器会读取刚生成的 22 张截图。省略该选项时使用当前目录随附的截图。两种方式都从相邻目录读取两张原版截图。它生成可离线使用的单文件 HTML 和单独的素材 ZIP，无需启动闪记。导出的 30 份素材已与源文件逐个比对。
- 本轮对 10 个图标在两种窗口中的呈现、原版对照、键盘切换、截图放大和 320 至 1440 像素宽的布局做了检查。软件渲染环境中，原来的固定时间等待偶尔早于窗口切换结束，尺寸测试已改为等待模式和布局就绪后再断言原定尺寸。

## 本轮验收记录

| 项目 | 执行结果 |
| --- | --- |
| 图标、快捷方式、字体、窗口和导入交互 | 常规渲染 46 项通过。改进异步切窗检查后，软件渲染 46 项通过，尺寸恢复专项连续复测 4 次通过 |
| 应用标志 | 10 款 × 9 层，共 90 层 ICO 均可解码并与 SVG 的 Qt 渲染一致 |
| 试装 | 20 张带标志的窗口截图逐张对照像素，另含 2 张共用操作界面 |
| 单文件 HTML | 10 款切换、原版对照、放大、键盘、8 种宽度以及 30 个下载文件通过检查 |
| 导出 | 读取本轮新截图与读取仓库随附截图生成的 HTML 文件哈希一致 |
| 未验证 | 未替换正式程序资源，未在真实 Windows 托盘或不同显示器上切换这十款图标 |
