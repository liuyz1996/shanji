# 两个独立窗口的交互参考

同一份资料库收进微信、邮件、文件和图片。管理器负责浏览、整理和查找，导入浮窗只处理这一次收集。关闭导入浮窗时，管理器仍停在原来的位置、项目和筛选状态。

## 资料管理器

| 参考 | 查阅到的交互 | 本轮尝试 |
| --- | --- | --- |
| [Apple 访达的多种视图](https://support.apple.com/zh-cn/guide/mac-help/mchldaafb302/27/mac/27) | 对同一文件夹切换图标、列表、分栏或画廊，列表可按栏排序 | 搜材料时看列表，挑截图时看卡片，不记得项目全名时逐栏进入 |
| [访达预览面板](https://support.apple.com/zh-cn/guide/mac-help/-mchl1e4644c2/mac) | 选中条目可以直接看缩略图、元数据与相关动作 | 让候选与详情并排，保留微信原话、完整分类和原件提示 |
| [Eagle 文件整理](https://en.eagle.cool/blog/post/how-to-quickly-organize-files-in-eagle-app) | 支持按条件找未分类内容，支持拖向文件夹 | “待整理”跟随资料归属变化。多选拖到目标时只改页面内的分类 |
| [Edge Drop](https://www.edgedrop.app/) | 桌面边缘可以临时展开收纳面板 | 主窗模拟 QQ 式贴边，保留短条唤回。导入浮窗收下后不强制打开主窗 |

## 微信截图完成后

模拟林工从微信发来宏达项目的 12V 电路图。青禾方案保持打开，只有点下「完成」或按回车后，闪记才显示缩略图和项目搜索。回车确认后收进当前项目，取消后回到原工作区。

| 参考 | 可以借鉴的部分 | 边界 |
| --- | --- | --- |
| [Eagle 的截图分类窗口](https://cd-cn.eagle.cool/support/article/enable-ask-where-to-save-when-saving-a-screenshot) | 保存截图时可直接选择去向 | 官方说明对应 Eagle 内置截图 |
| [PicRope 的图片判断](https://github.com/Renly1994/PicRope/blob/8f91c71ceb29b7b532c51003c99e2e2979677d77/src/Core.cs#L202-L250)及[测试记录](https://github.com/Renly1994/PicRope/blob/8f91c71ceb29b7b532c51003c99e2e2979677d77/tests/ClipboardImageTests.cs#L75-L89) | 微信剪贴板图片可按来源和数据格式筛选 | 聊天图片也可能符合。仅凭图片格式无法确定用户刚截了图 |
| [Quicker 等待剪贴板变化](https://www.getquicker.net/KC/Help/Doc/waitclipboardchange) | 已知发起截图时可以在短时间内等待结果，取消或超时就结束 | 适用的是能确定开始时刻的操作 |

当前 HTML 使用内置示例的「完成」作为明确信号，只验证选区、浮窗和归档体验。微信真实截图识别、重复事件过滤和前台焦点需要在正式桌面端单独验收。

## 资料导入浮窗

| 方式 | 参考 | 为什么保留 |
| --- | --- | --- |
| 打字搜索 | [SimplyFile QuickPick](https://www.techhit.com/SimplyFile/help/QuickPick-window.html) | 已知客户、编号或子类时，直接按路径片段筛选。中文连续输入和模糊时的 Tab 与回车规则继续沿用闪记原型 |
| 方向快投 | [Kando 手势菜单](https://kando.menu/usage/) | 常用的少数项目可以用移动方向记忆。用鼠标试着从中心拖向目标，也能点选。目标外松开不提交 |
| 分栏点选 | [Apple 访达分栏视图](https://support.apple.com/zh-cn/guide/mac-help/mchldaafb302/27/mac/27) | 不知道名称时先认客户再点子类，保留上级作为上下文，降低同名条目的混淆 |

以上是从官方资料提取的可试用方案。未安装第三方应用、未连接真实聊天或磁盘资料，也没有把模拟效果当作真实用户的速度测试。
