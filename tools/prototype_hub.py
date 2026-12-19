"""Build the five standalone demonstrators into one offline, state-preserving switcher."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = [
    ("collect", "手动收集", "同名文件夹，怎么选对？",
     "点模拟文件，选择多个搜索范围后输入「验收资料」。核对完整路径，按回车关联。换一个不存在的名称，检查新建目录之前的确认。"),
    ("batch", "核对与总结", "哪句话可以写进汇报？",
     "核对三个项目的待收资料，切换重复项、保留有争议的时间，确认后再看简报。点来源回到原话，尝试撤销。"),
    ("writing", "文档写作", "把以前的电路图找回来",
     "试写「12V」，再写「12V 电源电路如下图所示」。对比提示时机。Tab 采纳，Esc 忽略，方向键切换候选。"),
    ("assistant", "桌面助手", "工作被打断后继续写",
     "从模拟微信或邮件选择一句话，唤起候选，核对归属。尝试切换到另一个项目、取消或采用手动回退。"),
    ("addins", "Excel 与 PPT", "确认前先看范围和页面",
     "在表格试着输入 SUM，核对推荐区域后确认。再切换到演示文稿，预览和插入历史素材。最后试试无插件时哪些操作仍然可用。"),
]


def build():
    pages = []
    for key, name, title, instructions in INPUTS:
        source = ROOT / "prototype" / key / "index.html"
        pages.append(dict(id=key, label=name, title=title, how=instructions,
                          page=source.read_text(encoding="utf8")))
    template = (ROOT / "tools/prototype-hub.tpl").read_text(encoding="utf8")
    data = json.dumps(pages, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("__DATA__", data)


if __name__ == "__main__":
    (ROOT / "prototype/stages.html").write_text(build(), encoding="utf8", newline="\n")
