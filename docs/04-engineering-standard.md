# 04B · 开发规范与质量检查

适用闪记 Windows v0.5.0。目标是在现有 Python、JavaScript 工程中执行可公开核对的华为相关工程要求，并留下可复跑证据。

## 适用依据

| 公开依据 | 能够核实的要求 | 本轮如何执行 |
| --- | --- | --- |
| [华为云 CodeArts Check 预置规则集](https://support.huaweicloud.com/usermanual-codecheck/devcloud_hlp_00116.html) | Python 与 JavaScript 均有华为预置规则集。 | 分语言检查语法、错误、复杂度和可读性，记录实际启用的工具和版本。 |
| [华为云 CodeArts Check 质量门禁](https://support.huaweicloud.com/usermanual-codecheck/codecheck_01_1004.html) | 按项目的质量标准设定检查阈值。 | 本地执行下列合入条件，留存失败与复测记录。 |
| [昇思 MindSpore Transformers 贡献指南](https://www.mindspore.cn/mindformers/docs/zh-CN/r1.8.0/contribution/mindformers_contribution.html) | Python 采用 PEP 8，建议使用 PyLint 与 Lizard。该社区使用非注释代码行数 100、圈复杂度 20 的阈值。 | 以这些数值作为本工程生产函数的上限，超过就拆分、复测。 |
| [OpenHarmony 应用样例代码提交检查单](https://github.com/openharmony/applications_app_samples/blob/master/CodeCommitChecklist.md) | JS 命名、双空格缩进、显式条件块、提前返回、避免无意义数字和提交验证信息。 | 新增业务模块采用动宾小驼峰命名、常量大写、两空格缩进、条件块加花括号。提交附场景、步骤、结果。 |

华为云的公开页面没有给出全部内部条款。此处单列了社区实践与闪记自己的检查口径。本轮未获企业内部规则配置，未连接企业 CodeArts 租户；不声称已通过华为官方全规则扫描、认证或内部评审。不会为检查而把源码或工作区上传到其他平台。

## 本工程合入条件

1. Python 使用四空格缩进、模块和函数蛇形命名、类名大驼峰。Qt 约定的虚方法和对外 WebChannel 接口可以保留已有拼写。新函数应能说明输入、返回与异常路径。新增代码优先控制在每行 100 字符内，确需更长时优先拆分表达式。
2. 生产范围为 `main.py`、`shanji/**/*.py` 和 `ui/*.js`。Python 编译、Node 语法、Ruff 选定规则、Pylint 错误级检查、Lizard 函数阈值、空白检查均须通过。嵌入的历史 HTML、冻结的演示前端以及第三方字体不参与生产复杂度统计；原型用独立脚本验证。Pylint 允许分析 PySide6 扩展，Qt 动态信号的 `connect` 由真实 Qt 集成测试覆盖。
3. 识别外部输入与可信常量，DOM 中用户文本使用 textContent 或统一转义。页面不得任意打开本机路径。日志只记录白名单事件与位置。磁盘读写、系统图标提取都不能进入高频鼠标回调。
4. 每项产品要求至少一个正向用例和一个取消或失败用例。对模块边界、保存一致性和回退风险做独立复核。必须解决的数据丢失、越权、启动失败和核心流程阻断问题清零后才给出通过结论。
5. 按阶段提交文档、代码和验收记录。公开仓库仅放模拟数据。排除真实日志、工作区、原始用户截图、本地路径、构建缓存和早期包含私人信息的材料。推送后核对主分支与开发分支的提交号，不做强制覆盖。

## 开发前测量

在 `618d6cf` 上使用 Lizard 1.26.2，按 `-T nloc=100 -C 20` 检查。以下六处圈复杂度超限。NLOC 只计函数自身非注释代码行，不能以包含嵌套函数的物理跨度替代。

| 函数 | NLOC | 圈复杂度 | 拆分方向 |
| --- | ---: | ---: | --- |
| `Desktop.fit` | 55 | 35 | 面板过渡、恢复与显示 |
| `LogArchive.entries` | 40 | 25 | 校验、读取分卷、匹配与分页 |
| `validate` | 52 | 36 | 项目、卡片、历史与附件规则 |
| `HotClick.mouse` | 35 | 22 | 修饰键匹配、按下和松开 |
| `app.run` | 82 | 23 | 单实例转发、服务器和启动 |
| `document.ondrop` | 40 | 22 | 弹窗投放、落点识别、确认或暂存 |

Ruff 选定的 E4、E7、E9、F、B 检查初测通过。Pylint 在配置 Qt 动态成员之后仍报告 Windows 图标函数的可调用性，需要显式校验。开发和验收记录将报告复测数字和仍然存在的限制。
