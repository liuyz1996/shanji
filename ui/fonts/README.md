# 闪记桌面版中文字体

`NotoSansSC-UI.woff2` 是 [Noto Sans SC 2.004](https://github.com/google/fonts/tree/731277002495d04cd9790f1ae3eddd88ec55a887/ofl/notosanssc) 的精简版，保留可变字重。原字体版权归 Adobe 所有，按 [SIL Open Font License 1.1](OFL.txt) 分发。发布软件时请随字体保留许可文件。

该文件包含 GB 2312 的 6,763 个汉字及全角字符、中文标点，共 6,930 个码位。英文和数字使用系统界面字体，其他字符由系统字体补足。闪记不会扫描用户文档来生成字表。

## 维护说明

使用 FontTools 4.69.1 和 Brotli 1.2.1 从上游 `NotoSansSC[wght].ttf` 生成 WOFF2。以 GB 2312 的汉字区为基础，加入 U+3000–303F、U+FF01–FF60、U+FFE0–FFE6 及界面文案中的汉字。保留字体的字重轴，移除网格微调指令和本界面不需要的排版特性。运行闪记无需安装这些工具。

| 文件 | SHA-256 |
| --- | --- |
| 上游 TTF | `a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da` |
| 桌面版 WOFF2 | `11c69e1e49b57abef40bef48ab691c76d2db46108261ef1d8246f94f2bda6f86` |
