# 04 · Windows 客户端架构与实现计划

2026-12-18　输入为 [产品要求](01-product.md)、[UI 设计](02-ui.md)、[冻结的 HTML](03-prototype.md)。开发目标为 v0.5.0。原型提交 `285d6ae`，开发前基线 `618d6cf`。

## 架构决定

保留单进程桌面应用的现有分层。Python 负责 Windows 集成、窗口生命周期、文件副本与 SQLite。Qt WebEngine 在独立渲染进程中绘制本地页面。界面的临时选择、搜索、日期快捷输入属于页面状态。四项新功能沿用已存在的数据字段，无需迁移数据库或安装额外运行库。

```mermaid
flowchart TB
  User["键鼠 · 拖放 · 粘贴"] --> View["Qt 顶层窗 / WebEngine"]
  User --> Hook["Windows 快捷键线程"]
  Hook --> Ctrl["Controller · Qt 主线程"]
  Ctrl --> Cap["CaptureService · 取词线程"]
  Cap -->|编号校验| Ctrl
  Ctrl --> View
  View <--> Client["desktop.js 组装页面与事件"]
  Client --> Draft["importing.js / review.js · 暂存和纠错"]
  Client --> Browse["navigation.js / discovery.js · 检索和待整理"]
  Client --> Task["dates.js · 日期快捷输入"]
  Draft --> State["项目、卡片、待办和历史"]
  Browse --> State
  Task --> State
  State --> Save["workspace.js · 串行保存"]
  Save --> Bridge["Qt WebChannel · StorageBridge"]
  Bridge --> Store["Workspace · SQLite 和附件目录"]
  Client <--> Host["Bridge / MenuBridge / IconBridge"]
  Host --> Desk["Desktop / Dock / Tray"]
  Host --> Workers["日志查询与图标线程池"]
  Desk --> Log["diagnostics.py · 本地分卷日志"]
  Ctrl --> Log
  Bridge --> Log
```

## 边界与所有权

| 部分 | 负责什么 | 不能做什么 |
| --- | --- | --- |
| main.py、shanji/app.py | 建立日志、运行锁、单实例 IPC、托盘、事件循环和退出顺序 | 收到重复实例请求时不能再安装鼠标钩子 |
| windows、services/capture.py | 仅在有效组合键时读取控件；用编号拒绝取消或超时后的返回 | 鼠标回调不做磁盘 I/O，不记录键入正文，不解析网络快捷方式 |
| desktop/window.py、docking.py | 保持固定网页视口，裁切浮窗，持久化位置和透明度，处理收起与退出 | 不在逐帧拖动时读文件或更新数据库 |
| desktop/web.py、各专用桥 | 只注入白名单本地模块，校验消息，传递受限动作 | 不向网页开放任意路径读写、执行或任意日志正文接口 |
| ui/*.js、ui/*.css | 组装视图，维护当前选择和草稿，输出可访问 HTML | 不在用户输入上执行脚本，不直接操作存储路径 |
| storage/workspace.py | 数据校验、数据库事务、旧数据修复、流式附件与定位 | 不读原始工作目录，不覆盖损坏工作区的唯一副本 |
| diagnostics、health、log_archive | 记录代码位置、耗时、受限事件、窗口停顿，按会话读取 | 不输出原始异常、用户文件名、剪贴板或正文 |
| prototype | 浏览器内存演示与对照 | 不连接正式数据、系统钩子或云服务 |

## 新功能和状态转换

### F1　可纠错的导入清单

`importing.js` 已掌握选择器的 `selected` 和 `queued`。新 `review.js` 只维护当前数组引用和至多一个可撤销的移除项。用下标和对象身份区分同名附件。就地更新列表，选区始终指向保留下来的首项，保留项目搜索 DOM 与新项目表单。通过显式回调同步备注和条数。撤销不写入正式历史。新增内容、切换表单或结束暂存后，旧的撤销操作作废。不得把移除当成文件系统删除。

```mermaid
sequenceDiagram
  participant U as 用户
  participant V as 导入面板
  participant F as 保存队列
  participant P as Python 工作区
  U->>V: 拖入 A、B、C
  U->>V: 移出 B 并核对
  Note over V: 只变更草稿，不写副本
  U->>V: 选客户交付 / 待办
  V->>F: 提交 A、C 和备注
  F->>P: begin / write / final
  P-->>F: 返回本机附件引用
  F->>P: 校验快照并提交 SQLite
  alt 成功
    P-->>V: 显示归档反馈
  else 写入失败
    P-->>V: 保留待保存数据和重试按钮
  end
```

文件与数据库跨两种存储介质。附件先完成副本，再提交快照。数据库失败后保留已完成附件供重试，崩溃可能留下未引用副本。清理日志不能触碰附件。临时上传以 768 KiB 分块，保留原有写入上限和中止逻辑。

### F2　备注检索

在通用列表绘制后、文件图标装饰前合并 `captureNote` 命中项。保留原有标题、说明、原名和项目名匹配。沿用 `scope`，按原数组顺序去重；不向 `sub` 或标题拼接关键词。查询是普通字符串。用独立文本节点和 `mark` 绘制摘录，点摘录复用详情。项目与来源切换仍走既有导航。单次查询的成本随记录数量和文字总量线性变化。暂不引入第二份全文索引。

### F3　待整理

从当前卡片数组派生 `p === -2` 的结果，按卡片计数，忽略历史快照。入口在主界面条件显示；打开时渲染混合列表，选择某一行时检查卡片仍存在并且仍未分类。移动复用已有项目选择、撤销和保存逻辑。保留待办、收藏、优先级及附件引用。编辑弹窗、快捷导入和待整理不能相互覆盖草稿。

### F4　日期

日期模块只增强任务表单，不持有计时器。以本地年月日计算明天和下一周的周一，避免 UTC 截日。写入输入框后派发输入事件，用户保存时再写回 `due`。旧的自然语言、带小时的时间及空字符串可保留。不改 `later`、`done` 或优先级。

## 数据与兼容

| 字段 | 约束 |
| --- | --- |
| `project` / `p` | 当前视图 -1 为全部项目，-2 为未分类；记录使用原有项目序号 |
| `id`、`serial` | 记录标识唯一，暂存删除不分配正式 ID |
| `attachment`、`original` | 使用现有附件引用和原始名称；图标与 File 对象不入库 |
| `captureNote` | 可选字符串；缺失时按无备注处理，不解析正文 |
| `todo`、`star`、`done`、`later`、`due` | 仍支持同时为收藏和待办。日期是可选文本，与分组独立 |
| `pinnedIds`、`usedIds` | 置顶上限三条，最近排除置顶后最多再显示三条 |

## 构建、验收和回退

- 生产环境加载 `ui`，不依赖设计目录或演示脚本。`ui/reference.html` 保留原型原文件。WebChannel 只增加固定事件名称，不增加通用文件权限。
- 开发前通过 [工程规范](04-engineering-standard.md) 选择局部重构范围。完成后以隔离临时目录分别验证正常、空态、取消、并发返回、写入失败和重启。保留菜单退出确认和超时保护。
- 正式程序在用户目录保存本地数据。回退时先正常退出并另存数据库与附件，再用已验证源码启动。新功能不改变工作区版本，旧版仍能显示卡片和原始截止日期。回退不需要删除现有日志、附件或用户数据。
- 截图、测试记录与原型差异单独交付。桌面实装与 HTML 共享设计值，数据、原生行为和验收各自独立。
