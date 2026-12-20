// Palette proposals for Shanji. No vendor UI color is presented as an official token.
const THEMES = [
  {
    "id": "A",
    "name": "雾蓝玻璃",
    "short": "清透",
    "source": "apple",
    "note": "冷白浮层带一点桌面色，蓝色只强调焦点和当前项。",
    "trade": "适合悬在文档上方。壁纸太花时，先提高底色不透明度。",
    "base": "#F7FAFF",
    "layer": "#FFFFFF",
    "field": "#F0F5FC",
    "ink": "#17243B",
    "dim": "#52627B",
    "accent": "#155BCB",
    "tint": "#E1EDFF",
    "stroke": "#D3DFEF",
    "risk": "#BA3549",
    "good": "#137251",
    "notice": "#1E304A",
    "noticeInk": "#FFFFFF",
    "undo": "#85D5FF",
    "glow": "#467BCA",
    "radius": 21,
    "alpha": 90,
    "blur": 26,
    "line": 1.65,
    "weight": 460,
    "shadow": 17,
    "material": "glass",
    "warnInk": "#865002",
    "warnBase": "#FFF0CB"
  },
  {
    "id": "B",
    "name": "暖杏纸色",
    "short": "温暖",
    "source": "bear",
    "note": "杏白、深咖和陶土橙，分隔线像浅色纸纹。",
    "trade": "适合长时间读便签。橙色和删除红要留出足够色差。",
    "base": "#FFFAF1",
    "layer": "#FFFCF7",
    "field": "#F6EEE4",
    "ink": "#382F28",
    "dim": "#736051",
    "accent": "#A24818",
    "tint": "#FCE7D4",
    "stroke": "#E6D8C6",
    "risk": "#AE243F",
    "good": "#3C6946",
    "notice": "#F9E8C7",
    "noticeInk": "#513E28",
    "undo": "#8A3B0B",
    "glow": "#8B542C",
    "radius": 14,
    "alpha": 100,
    "blur": 0,
    "line": 1.8,
    "weight": 475,
    "shadow": 14,
    "material": "paper",
    "warnInk": "#794912",
    "warnBase": "#FBE8C9"
  },
  {
    "id": "C",
    "name": "墨灰青绿",
    "short": "深色",
    "source": "linear",
    "note": "炭灰层层提亮，青绿色只占很小面积。",
    "trade": "适合暗色桌面。浅色文档旁会形成很强的窗口轮廓。",
    "base": "#1D2229",
    "layer": "#2A3038",
    "field": "#292F38",
    "ink": "#F2F6FA",
    "dim": "#AFBCCB",
    "accent": "#58DBCB",
    "tint": "#1A4144",
    "stroke": "#3C454F",
    "risk": "#FF9299",
    "good": "#7DE4B7",
    "notice": "#303C45",
    "noticeInk": "#F0FBFC",
    "undo": "#61E3D2",
    "glow": "#060D16",
    "radius": 13,
    "alpha": 99,
    "blur": 12,
    "line": 1.65,
    "weight": 440,
    "shadow": 28,
    "material": "ink",
    "warnInk": "#FFD186",
    "warnBase": "#523715"
  },
  {
    "id": "D",
    "name": "淡紫云母",
    "short": "柔和",
    "source": "mica",
    "note": "灰紫外框、近白内容面和靛紫选中项，轮廓更利落。",
    "trade": "接近 Windows 的浅色窗口层次。网页用色块模拟云母，不读取系统壁纸。",
    "base": "#EFEFF9",
    "layer": "#FDFDFF",
    "field": "#F1F1F9",
    "ink": "#262634",
    "dim": "#606079",
    "accent": "#5A45BB",
    "tint": "#EAE6FF",
    "stroke": "#DEDCED",
    "risk": "#B42942",
    "good": "#1B674A",
    "notice": "#E4DFFF",
    "noticeInk": "#322E56",
    "undo": "#4B37A9",
    "glow": "#524F86",
    "radius": 10,
    "alpha": 100,
    "blur": 0,
    "line": 1.6,
    "weight": 465,
    "shadow": 15,
    "material": "mica",
    "warnInk": "#7A540A",
    "warnBase": "#F9ECCA"
  },
  {
    "id": "E",
    "name": "瓷白亮蓝",
    "short": "素净",
    "source": "things",
    "note": "白底、石墨字、冷灰细线，亮蓝集中在小图标和细下划线。",
    "trade": "适合全天办公，文字边缘稳定。浅色桌面上需要细描边区分窗口。",
    "base": "#FFFFFF",
    "layer": "#FFFFFF",
    "field": "#F3F5F7",
    "ink": "#202329",
    "dim": "#626972",
    "accent": "#0067C4",
    "tint": "#E6F3FF",
    "stroke": "#E1E5E9",
    "risk": "#C12E3E",
    "good": "#177754",
    "notice": "#262C35",
    "noticeInk": "#FFFFFF",
    "undo": "#95D4FF",
    "glow": "#435364",
    "radius": 16,
    "alpha": 100,
    "blur": 0,
    "line": 1.75,
    "weight": 450,
    "shadow": 12,
    "material": "matte",
    "warnInk": "#804D0B",
    "warnBase": "#FFF0CD"
  },
  {
    "id": "F",
    "name": "青瓷松绿",
    "short": "低饱和",
    "source": "acrylic",
    "note": "浅青灰配深松绿，菜单和输入框用更亮的一层白。",
    "trade": "适合喜欢低饱和色的人。完成态用勾号辅助，避免只靠绿色传达状态。",
    "base": "#F0F8F4",
    "layer": "#FBFFFC",
    "field": "#E7F2ED",
    "ink": "#1B362E",
    "dim": "#4B675D",
    "accent": "#086954",
    "tint": "#CFEDE0",
    "stroke": "#C9E1D7",
    "risk": "#AF3542",
    "good": "#08634D",
    "notice": "#134D43",
    "noticeInk": "#F1FFFA",
    "undo": "#ABECD4",
    "glow": "#264A3E",
    "radius": 18,
    "alpha": 96,
    "blur": 16,
    "line": 1.7,
    "weight": 465,
    "shadow": 16,
    "material": "celadon",
    "warnInk": "#785212",
    "warnBase": "#F9EAC6"
  }
];

const SCENES = [
  {
    "id": "home",
    "name": "主浮窗",
    "focus": "正文和来源能否一眼分开，图标是否抢过文字。"
  },
  {
    "id": "quick",
    "name": "快捷弹窗",
    "focus": "输入框、联想底色和键帽在浅色、深色桌面上的清晰程度。"
  },
  {
    "id": "menu",
    "name": "更多菜单",
    "focus": "菜单与底层之间靠明度、描边和阴影拉开距离。"
  },
  {
    "id": "remove",
    "name": "移除菜单",
    "focus": "只用一处警示色，把红色留给移除文字和图标。"
  },
  {
    "id": "undo",
    "name": "撤销提示",
    "focus": "提示与面板的明暗差，以及撤销文字在色块上的对比度。"
  },
  {
    "id": "todo",
    "name": "待办",
    "focus": "完成、重要、日期与普通任务的颜色和字重。"
  },
  {
    "id": "prefs",
    "name": "设置",
    "focus": "开关、滑轨、数值、分隔线和分组标题的层次。"
  },
  {
    "id": "logs",
    "name": "日志",
    "focus": "时间、正文和错误级别的字号，留意小字对比度。"
  }
];

const REFERENCES = [
  {
    "id": "apple",
    "product": "Apple",
    "title": "Liquid Glass",
    "learn": "通透的轮廓与浅色高光",
    "why": "玻璃边缘接住环境颜色，图标和文字仍是画面的重心。",
    "apply": "A 把高光留在外圈，文字下方是一层接近实色的冷白。",
    "url": "https://www.apple.com/newsroom/2025/06/apple-introduces-a-delightful-and-elegant-new-software-design/",
    "img": "https://www.apple.com/newsroom/images/2025/06/apple-introduces-a-delightful-and-elegant-new-software-design/article/Apple-WWDC25-Liquid-Glass-Home-Screen-clear-look-250609_big.jpg.large.jpg"
  },
  {
    "id": "bear",
    "product": "Bear",
    "title": "Themes",
    "learn": "暖底和有色文字",
    "why": "主题样张中，奶油纸色搭配深色中文和蓝绿色标题，文字与底色一起变暖。",
    "apply": "B 用象牙白和深咖色，换成低饱和的陶土色强调。",
    "url": "https://bear.app/",
    "img": "https://bear.app/images/home/feature_spot_3.png"
  },
  {
    "id": "linear",
    "product": "Linear",
    "title": "Light & Dark",
    "learn": "深灰的层次和克制的彩色",
    "why": "官方对比图把背景、面板、选中行分成细微灰阶，状态图标保留少量色彩。",
    "apply": "C 采用偏蓝的炭灰，青绿色留给重点。避免纯黑底配整片高饱和色。",
    "url": "https://linear.app/now/how-we-redesigned-the-linear-ui",
    "img": "https://webassets.linear.app/images/ornj730p/production/b7551ae44d0365c0ed87d7e5e23aeb0421233ba5-2352x1656.png?auto=format&dpr=2&q=95"
  },
  {
    "id": "mica",
    "product": "Windows 11",
    "title": "Mica",
    "learn": "带环境色的框架与稳定的内容面",
    "why": "云母是结合壁纸和系统主题的动态不透明材质。示例中的浅色内容区比外框更素。",
    "apply": "D 用固定的灰紫色模拟外框和内容区的色差，圆角收小。",
    "url": "https://learn.microsoft.com/en-us/windows/apps/design/style/mica",
    "img": "https://learn.microsoft.com/en-us/windows/apps/design/style/images/materials/mica-light-theme.png"
  },
  {
    "id": "things",
    "product": "Things",
    "title": "Things 3",
    "learn": "留白与少量彩色图标",
    "why": "浅灰侧栏、白色正文和小面积蓝色，彩色图标被限制在小区域里。",
    "apply": "E 沿用白底和冷灰字阶，蓝色用于图标、细线和选中项。",
    "url": "https://culturedcode.com/things/",
    "img": "https://culturedcode.com/things/2024-01-20/images/whatsnew-collage-io60.png"
  },
  {
    "id": "acrylic",
    "product": "Windows 11",
    "title": "Acrylic",
    "learn": "浮层的细描边与透色",
    "why": "官方菜单样图中，背景色在浮层边缘轻微透出，文字仍有清晰的深色轮廓。",
    "apply": "F 采用自主调配的青瓷色，只给边缘少量透色，菜单提高不透明度。",
    "url": "https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic",
    "img": "https://learn.microsoft.com/en-us/windows/apps/design/style/images/acrylic-transient-context-menu.png"
  }
];

const TOKENS = [
  [
    "base",
    "底色"
  ],
  [
    "ink",
    "正文"
  ],
  [
    "accent",
    "强调"
  ],
  [
    "tint",
    "选中底"
  ],
  [
    "dim",
    "次要字"
  ],
  [
    "layer",
    "浮层"
  ],
  [
    "field",
    "输入底"
  ],
  [
    "stroke",
    "细线"
  ],
  [
    "risk",
    "警示"
  ],
  [
    "good",
    "成功"
  ],
  [
    "notice",
    "提示底"
  ],
  [
    "noticeInk",
    "提示字"
  ],
  [
    "undo",
    "撤销字"
  ],
  [
    "glow",
    "阴影色"
  ],
  [
    "warnInk",
    "警告字"
  ],
  [
    "warnBase",
    "警告底"
  ]
];

const SKETCHES = [
  [
    "a-cloud",
    "冷白与蓝",
    "观察冷白面板在浅蓝背景上的轮廓，以及蓝色焦点线的面积。"
  ],
  [
    "b-paper",
    "米色与琥珀",
    "观察纸张底色、暖棕字和金色边缘，避免装饰抢过正文。"
  ],
  [
    "c-ink",
    "炭灰与青绿",
    "比较深色浮层、近白正文和青绿色短线的明度差。"
  ],
  [
    "light-popup",
    "浅底与叠层",
    "观察白色浮层放在亮色文档上时，细描边和阴影的可见度。"
  ],
  [
    "light-layers",
    "警示色与反馈色",
    "观察小面积红色、深色提示条和绿色勾号是否清晰。"
  ]
];
