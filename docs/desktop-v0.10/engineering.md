# 闪记 v0.10.0　架构与复测

[整改记录](README.md) · [使用手册](../../README.md)

## 工作流与交互验收

1. 用户在项目 A 的编辑器中工作，选中另一客户的文字。只有主动点选或触发收取动作才读取这一次内容。不监听聊天应用，普通复制不弹窗。图片先给出缩略图，文件默认只关联。
2. 悬浮导入窗只显示三个置顶和三个最近使用的不同项目。输入“宏达商务”可匹配“宏达科技 / 商务”。完整项目编号优先，方向键改变当前候选，Tab 接受模糊联想，回车确认。模糊结果未采纳时，直接回车按输入原字新建虚拟项目。客户简称冲突时要求补全或点选。
3. 真实目录和虚拟项目分开处理。创建磁盘目录必须核对上级路径并确认。闪记不向目的目录写原文件或快捷方式。只有明确选择、类型和内容符合要求、大小不超过 1,000,000 字节的文本和图片文件可附带本地副本。
4. 批量收取保留标题、用户标记和顺序。先选客户组或明确选择合收。确认回执按有效条目计算，部分成功仍然可以查看和撤销。多选中的文字保持独立。单条未标记文字后再加附件仍可作备注。
5. 操作完成或取消后恢复原项目和编辑位置。大窗负责搜索、移动和编辑，小窗保持相同数据。全部项目中的同名任务显示所属客户。项目星标与置顶三个常用项目互不影响。

## 运行组件

| 所有者 | 输入与职责 | 出错时 |
| --- | --- | --- |
| `shanji/app.py` | 依赖组装、运行锁、启动命令与退出顺序 | 启动时的指令获排队或冲突回执，关闭前等待内容写入结束 |
| `shanji/windows/`、`shanji/services/` | 按键状态、点选、主动剪贴板、文件检查和超时 | 按来源隔离执行资源，不完整或过期的结果不入库 |
| `shanji/desktop/` | Qt 窗口、托盘、WebChannel、图标和控制器 | 异常配置逐字段回退，渲染页丢失时用 Qt 原生入口处理 |
| `ui/shell.html`、`ui/core/` | 空工作区、基础事件、视图与记录 | 产品入口不执行演示页面的示例脚本 |
| `ui/suggestions.js`、`ui/shared/` | 维护候选、项目编号与输入法状态 | 明确命中优先，歧义不猜客户 |
| `ui/review.js`、`ui/importing.js` | 当前收取会话、用途、勾选、分批与撤销 | 失效原件重新选择，跨组新建需再次核对 |
| `ui/workspace.js`、`shanji/storage/` | 编码、内容事务、视图状态、原件身份和附件清单 | 失败保留重试，旧回调不得覆盖下一次提交 |

### 保存顺序

- 正文、待办、星标等改变共用有序提交。达到 128,000 个 JavaScript 字符或存在原件关联时，由独立写入线程自建 SQLite 连接。每次只有一份业务快照在途，确认前到达的后续修改合并为下一次写入。恢复到原值也是修改。
- 纯导航只更新 `workspace_view` 中的 `project`、`tab`、`usedIds`。旧客户端写入业务记录时，SQLite 触发器使独立视图失效。无效视图回到最近的有效业务状态。
- 记录和历史中的图片预览不会写入正文。关联原件的令牌在确认和入库时核验。附件进入正式路径前登记清单，正文与已提交标记在同一事务确认。正式副本只按名称、长度和目录条件核对，未做内容同一性证明。
- 界面变化不代表提交成功。导入意图在 `web.activity` 记录。提交后按 `workspace.import_result` 的 `command` 核对，`added` 为当次真正新增数，`submitted` 不含预先去重项。一个 `save-N` 可以含多次内容提交，以 `commit_no` 区分。没有结果的操作仍需查异常和重试记录。
- 退出等待保存，失败后回到窗口。渲染器不可用时先停收、失效旧请求、提示未提交风险，再由用户选退出或重启。旧进程已开始的写入结束后才释放实例锁。

### 文件与模块边界

文件身份和本机元数据由 `shanji/local_metadata.py` 管理。副本规则和候选按键契约分别在 `file_policy.py` 与 `shortcut_policy.py`。存储包与 Windows 包不直接互相导入。界面由一个渲染入口依序调用布局、变更识别、检索与装饰。详情以同样方式依序调用各扩展。剩余共享状态与兼容层保留测试约束，仍可继续拆分。

## 附件核对

从源码根目录运行 `python -B -m tools.attachment_report "D:\演练\已退出后的备份"`。命令中的路径是示例。只对**完整的离线备份**使用，先退出闪记，再一起备份 `shanji.sqlite3` 和 `attachments`。不读取关联原件或副本正文。为确认历史和恢复快照的引用，工具会在本机只读解析备份数据库。

- 输出中的 `key` 是本地副本目录标识的前 12 位，`sources` 区分当前、历史和恢复记录，`state` 表示是否确认。输出不含正文、原件路径和标题。
- `check` 会标明多个候选、临时分块、名称或长度不符、缺失、无清单等情况。异常记录只计数。结果不会触发修复、移动或清理。没有当前引用也可能仍有历史用途。
- 若备份带有未合并的 SQLite 日志、数据库缺失或根目录是链接，停止核对并返回非零状态。不要为了通过核对手工删除这些文件。应在应用正常退出后重新制作一致的备份。

## 可复现交付

| 类别 | 位置 | 规则 |
| --- | --- | --- |
| 运行 | `main.py`、`shanji/`、`ui/`、`requirements.txt` | Python 3.13.2 x64、PySide6 6.12.1、comtypes 1.5.0。字典、字体、图标和许可保留在程序包中 |
| 验证 | `tests/`、`qa/`、`tools/` | 数据只由测试生成。离线 UI 对照需要完整原型目录 |
| 历史 | `ui/reference.html`、`prototype/`、`docs/desktop-v*/` | 比对用冻结页面和历次文档保留。参考模式单独启动 |
| 可重建 | `build/`、`dist/`、测试输出和发行压缩包 | 全部从干净快照重建。发布目录不携带日志、工作库、个人设置或虚拟环境 |

构建使用 PyInstaller 6.22.3，hooks 2026.11。生产资源清单按载入顺序校验，文本只归一化 CRLF/LF，二进制逐字节比对。压缩包从通过自检的目录按清单创建。这里只要求功能和资源相符，未宣称在不同电脑上重建的 EXE 字节完全相同。

### 验证顺序

在独立测试目录设置进程级 `LOCALAPPDATA`、`APPDATA`、`TEMP`、`TMP` 和 `SHANJI_QA_HOME`，不改系统变量。从源码根目录运行。静态检查使用 tools/requirements-check.txt 中的依赖、Node 和 ESLint 9.39.4，按实际安装位置调整 ESLint 路径。命令中 `out` 为新建的测试证据目录。

```powershell
python -B -m unittest discover -s tests -v
python -B -m unittest -v qa.risk qa.surface
python -B -m unittest discover -s qa -p "test_*.py" -v
python -B -m qa.matrix
python -B -m qa.desktop_parity out/parity
python -B -m qa.favorite_scenes out/favorites
python -B -m qa.repair_scenes out/repairs
python -B tools/runtime_assets.py
python -B tools/quality.py --eslint "node_modules/eslint/bin/eslint.js"
python -B tools/check_bundle.py dist/Shanji
```

缩放矩阵在四个独立进程内重放重点用例。桌面测试用 Qt 自身的输入与合成文件。普通版应用不会因为执行验证而接入系统微信、真实选区或日常工作区。真机跨应用及混合缩放双屏另行记录，不能以离屏结果代替。

### 追加专项

以下为独立验证，未并入前三组 620 项和四档缩放的执行数。需要一个尚未使用的输出目录。每个压测命令请分别运行，保留运行环境、版本号和是否同时运行其他测试的记录。

```powershell
python -B -m unittest -v qa.architecture_contract qa.intake_stress
python -B -m qa.benchmark_library out/regular --count 1000
python -B -m qa.benchmark_library out/large --count 100000
python -B -m qa.benchmark_library out/check-poll --count 10000 --clock qtest --focus-star
python -B -m qa.benchmark_library out/check-event --count 10000 --clock event --focus-star
```

- `qa.architecture_contract` 从业务 Python 文件解析仓库内静态依赖，检查拓扑排序、渲染和详情阶段的执行次序。对真实列表输入搜索词后，既不能同步保存正文，也不能向后台队列提交业务内容。
- `qa.intake_stress` 在未提交的草稿和 15 万字符的随手写同时存在时，依次模拟 180 条新消息和 12 条重复。每次检查返回项目、用途和草稿，最后按 SQLite 中的编号、用途、正文和命令回执核对。
- `qa.benchmark_library` 从同一生成算法构造 100、1,000、10,000、50,000 或 100,000 条记录。前两个项目占 25% 和 10%。测量实际按钮回调、帧回调和显式保存等待，完成后重开并做完整性检查。目录内有本轮生成的样本、诊断日志和 measurement.json，不要指定日常工作区。
- `qtest` 用旧审计的 QTest 等待方式。这个方法可以对照旧结果，但频繁轮询会影响工作线程。`event` 以 Qt 事件循环交给后台任务执行。选 `--focus-star` 缩短其他场景，预热后执行 20 次收藏和取消。报告中的交叉复测每种组合重复两轮。
- 上述脚本是复测入口。旧版审计和新版性能报告来自相同动作与数据分布的专用探针。机器负荷和实际调用顺序会改变测量值。不要把某一台机器的延迟直接写成固定通过阈值。
