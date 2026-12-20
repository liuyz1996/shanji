# 同类产品的界面与原型交付

以同一件工作为基准。正在写青禾的照明方案，宏达客户说要改用 12V。希望短暂收下一句话，再继续原来的工作。有时还要连带收集邮件、文件和截图。

## 三种值得验证的布局

| 原型 | 官方产品和示例 | 可以学到的做法 | 闪记的设计取舍 |
| --- | --- | --- | --- |
| A 就地浮窗 | [PopClip](https://www.popclip.app/) · [官方示例图](https://www.popclip.app/hero-1.png) · [Things Quick Entry](https://culturedcode.com/things/support/articles/2249437/) | PopClip 在选区旁提供操作。Things 提供临时录入窗口，完成后回到原工作。 | 让原话和去向同时可见。缩短鼠标移动距离，窄屏上要避免挡住选区。 |
| B 快捷搜索 | [PowerToys Command Palette](https://learn.microsoft.com/en-us/windows/powertoys/command-palette/overview) · [SimplyFile QuickPick](https://www.techhit.com/SimplyFile/help/QuickPick-window.html) · [官方界面](https://www.techhit.com/SimplyFile/help/_images/SF5_QuickPick-annotated.png) | PowerToys 支持紧凑搜索框、固定和最近项、数字键定位。SimplyFile 按完整路径各段过滤。 | 把输入放在固定位置，行末明确当前快捷键。额外支持中文连打，保留客户名以区分同名子类。 |
| C 侧边暂存 | [Edge Drop](https://www.edgedrop.app/) · [Dropover](https://dropoverapp.com/) · [展开清单](https://dropoverapp.com/assets/images/get-everything-ready.jpg) | 屏幕边缘的收纳区适合多项，列表可以临时接住不同来源的内容。 | 让用户主动选择的样本聚在右侧，选择一次归属。不同客户的材料需要分开核对。 |

[Alfred Universal Actions](https://www.alfredapp.com/help/features/universal-actions/) 按选中文本、链接或文件提供适合的操作。[Raycast Action Panel](https://manual.raycast.com/action-panel) 将次要命令按对象分组。闪记只在需要时露出用途和卡片操作。移除后的本地撤销提示参考 [Android 的 Snackbar 操作示例](https://developer.android.com/develop/ui/views/notifications/snackbar/action)。

## 交付和评审怎么简化

- [Figma 的多流程预览](https://help.figma.com/hc/en-us/articles/360039823894-Create-and-manage-prototype-flows)允许在同一份设计里切换不同流程。本轮只交付一个入口，切换方案时保留正在使用的材料和搜索条件。
- [Figma 的点位与区域评论](https://help.figma.com/hc/en-us/articles/360041068574-Add-comments-to-files)和 [BugHerd 的页面标记](https://support.bugherd.com/en/articles/11424269-how-do-i-give-feedback-or-log-a-bug)把意见放回界面上下文。这里保留点选、框选和编号，省去账户、工单流转和消息推送。
- [Axure 本地 HTML 交付](https://docs.axure.com/axure-rp/reference/viewing-sharing-prototypes/)允许生成并分享 HTML 文件。本轮把所有必要资源内嵌，支持把意见随离线评审副本一起带走。打开外部参考链接才会联网。

## 如何判断哪个方案更顺手

- 在某一句话出现时，能否看见原句与完整客户路径，收下后还能回到原来的选区。
- 客户同首拼时，能否分清当前候选。若输入「宏达商物」，Tab 采纳「商务」后再回车，直接回车保留原字并新建。这是闪记已有的规则。
- 微信、邮件、文件先后出现时，要做几次归类，能否移出错项，误收后能否撤销。
- 在不发送真实工作内容的情况下，是否能明确指出哪个版本、哪个区域需要修改。

以上为对官方文档和产品图的观察。没有安装这些产品，也没有据此宣称哪一套在真实工作中最快。
