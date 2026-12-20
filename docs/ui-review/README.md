# 闪记 · 视觉样式比选

**[翻看 18 页配色图册](visual-guide.pdf)**　·　[样式比选页](index.html)　·　[六张概念图和生成提示词](prompts.md)　·　[验证说明](verification.md)　·　[颜色、材质和透明度建议](palette-notes.md)

这一轮只比较颜色、材质、字体和图标。同一份样例内容在六个主题中保持一致。主面板、快捷窗口和菜单均为独立视觉样稿，不会访问个人文件、剪贴板或现有工作区。所有示例姓名、报价与文件均为演示数据。

![六版主浮窗配色对照](preview.png)

## 我会先看 A 和 E

A 的冷白边缘适合悬浮在工作区上。E 的纯白底更适合长期看正文。日常编辑 Word 和 Excel 时，可以先把 **A 的外框和焦点色** 与 **E 的内容底色和分隔线** 放在一起评估。只有小面积的选中项使用蓝色，菜单正文保持高对比，红色集中在风险项。B、C、D、F 是供比较的替代方向，仍需视觉确认。

| 版本 | 窗口底色 | 正文 | 强调色 | 底色不透明度 | 外框圆角 |
| --- | --- | --- | --- | ---: | ---: |
| A · 雾蓝玻璃 | `#F7FAFF` | `#17243B` | `#155BCB` | 90% | 21 px |
| B · 暖杏纸色 | `#FFFAF1` | `#382F28` | `#A24818` | 100% | 14 px |
| C · 墨灰青绿 | `#1D2229` | `#F2F6FA` | `#58DBCB` | 99% | 13 px |
| D · 淡紫云母 | `#EFEFF9` | `#262634` | `#5A45BB` | 100% | 10 px |
| E · 瓷白亮蓝 | `#FFFFFF` | `#202329` | `#0067C4` | 100% | 16 px |
| F · 青瓷松绿 | `#F0F8F4` | `#1B362E` | `#086954` | 96% | 18 px |

[查看 A 与 E 的推荐组合](recommended.png) · 雾蓝外框 `#F7FAFF`，瓷白阅读区 `#FFFFFF`，深蓝正文 `#17243B`，钴蓝强调 `#155BCB`。这是额外的材质意向图，不增加第七套预设。生图可能存在局部光影和像素偏色，开发时按色号取用。

每套定义 16 种颜色。色号取自闪记设计稿。透明度只影响背景，正文、图标与菜单不整体变淡。默认项目标题 16 px，正文 14 px，辅助字 12 px，中文采用仓库的 Noto Sans SC。玻璃、云母和纸张质感均为网页模拟，最终观感与 Windows 合成、缩放及显示器有关。

## 看图时可对照这些地方

| 图册页 | 样张 | 视觉检查点 |
| --- | --- | --- |
| 1–2 | 主浮窗、快捷弹窗 | 顶栏是否喧宾夺主，选中底、辅助字与键帽是否容易分辨 |
| 3–5 | 更多菜单、移除菜单、撤销提示 | 双层菜单的阴影与边框，红色是否只占必要面积，提示条在深浅底上的可见度 |
| 6–8 | 待办、设置、日志 | 完成态、日期、开关、图标和警告色的层次，时间数字的对齐 |
| 9–14 | 每个主题一整页 | 主浮窗 356 × 572、快捷窗口 372 × 436 的完整比例及六个核心色号 |
| 15–17 | 字体、图标、色板和规格 | 中文、英文与数字混排，字体层级、描边、96 个色值与材质参数 |
| 18 | 参考设计 | 可点击的原图和官方页面，配图为闪记自己的样张 |

## 网页比选

- 在本地完整仓库中直接打开 `index.html`。想单独带走，可以运行下方打包命令生成一个包含字体、图片和脚本的 HTML 文件。
- **只看颜色**把所有主题还原为统一的实色背景、16 px 圆角、相同字号、字重和线宽，去掉桌面透色与阴影。**恢复材质**重新呈现每套的细节。
- **两版对照**默认比较 A 与 E。切换彩色壁纸、浅灰桌面、模拟表格和暗色桌面时，六套样张使用相同背景。
- **完整浮窗**按当前客户端默认逻辑尺寸绘制，空间不足时按比例缩放。这里的图标、卡片和菜单只展示外观。
- 点一张配色样张查看大图。可调十六进制色值、背景不透明度、模糊、圆角、字号、字重、图标线宽和阴影浓度。**导出这版色值**只生成一个 JSON 文件，供后续评审或开发使用。调整只存在当前网页中，刷新即可恢复。
- **样式清单**列出 10 组界面外观检查点。**概念图**保留五张由内置图像生成工具绘制的草稿，便于看质感。精确文字、尺寸与颜色应以网页样张为准。
- PDF 简化了模糊、壁纸渐变和阴影，便于对照印刷与缩放。透明材质以网页为准。

## 对照过的视觉设计

设计参考仅用于提取视觉方向，所有主色、字重和尺寸都是闪记的拟定值。打开官网链接才会联网。

| 版本 | 官方资料 | 样图特点 | 闪记中的处理 |
| --- | --- | --- | --- |
| A | [Apple · Liquid Glass](https://www.apple.com/newsroom/2025/06/apple-introduces-a-delightful-and-elegant-new-software-design/) · [官方图](https://www.apple.com/newsroom/images/2025/06/apple-introduces-a-delightful-and-elegant-new-software-design/article/Apple-WWDC25-Liquid-Glass-Home-Screen-clear-look-250609_big.jpg.large.jpg) | 玻璃边缘接住环境颜色，图标和文字仍是画面的重心。 | 把高光留在外圈，文字下方是一层接近实色的冷白。 |
| B | [Bear · Themes](https://bear.app/) · [官方图](https://bear.app/images/home/feature_spot_3.png) | 主题样张中，奶油纸色搭配深色中文和蓝绿色标题，文字与底色一起变暖。 | 用象牙白和深咖色，换成低饱和的陶土色强调。 |
| C | [Linear · Light & Dark](https://linear.app/now/how-we-redesigned-the-linear-ui) · [官方图](https://webassets.linear.app/images/ornj730p/production/b7551ae44d0365c0ed87d7e5e23aeb0421233ba5-2352x1656.png?auto=format&dpr=2&q=95) | 官方对比图把背景、面板、选中行分成细微灰阶，状态图标保留少量色彩。 | 采用偏蓝的炭灰，青绿色留给重点。避免纯黑底配整片高饱和色。 |
| D | [Windows 11 · Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica) · [官方图](https://learn.microsoft.com/en-us/windows/apps/design/style/images/materials/mica-light-theme.png) | 云母是结合壁纸和系统主题的动态不透明材质。示例中的浅色内容区比外框更素。 | 用固定的灰紫色模拟外框和内容区的色差，圆角收小。 |
| E | [Things · Things 3](https://culturedcode.com/things/) · [官方图](https://culturedcode.com/things/2024-01-20/images/whatsnew-collage-io60.png) | 浅灰侧栏、白色正文和小面积蓝色，彩色图标被限制在小区域里。 | 沿用白底和冷灰字阶，蓝色用于图标、细线和选中项。 |
| F | [Windows 11 · Acrylic](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic) · [官方图](https://learn.microsoft.com/en-us/windows/apps/design/style/images/acrylic-transient-context-menu.png) | 官方菜单样图中，背景色在浮层边缘轻微透出，文字仍有清晰的深色轮廓。 | 采用自主调配的青瓷色，只给边缘少量透色，菜单提高不透明度。 |

## 生成与检查

从仓库根目录运行。打包只使用 Python 标准库。打印和检查需要桌面开发环境中的 PySide6。命令只读项目源文件，在指定的输出目录生成文件。

```powershell
python docs/ui-review/pack.py output/visual/review.html
python docs/ui-review/render.py output/pdf --posters 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18
python docs/ui-review/check.py output/visual/review.html --matrix
```

`palettes.js` 定义六版配色和官方来源。`specimen.js` 与 `specimen.css` 在网页和图册中共用。`contrast.js` 提供明暗估算，`review.js` 控制比选页面，`atlas.html` 与同名脚本和样式用于排版。调整后保留中文字体的 [OFL 许可](../../ui/fonts/OFL.txt)。
