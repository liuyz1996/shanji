<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-src 'self' about:; img-src data: blob:; font-src data:; connect-src 'none'">
<title>闪记 · 五阶段体验</title>
<style>
:root{font:14px/1.5 'Segoe UI','Microsoft YaHei UI',sans-serif;color:#1b304d;background:#f3f6fc}
*{box-sizing:border-box}body{margin:0;height:100vh;height:100dvh;display:flex;flex-direction:column}
button,a{font:inherit;cursor:pointer;text-decoration:none;color:inherit}
button:focus-visible,a:focus-visible{outline:2px solid #70aeff;outline-offset:-2px}
header{display:flex;align-items:center;padding:7px 22px;gap:28px;background:#182942;color:#d6e0f0}
nav{display:flex;align-items:center;gap:6px;flex:1;overflow:auto;scrollbar-width:none}
nav a{display:flex;align-items:center;gap:7px;border-radius:8px;white-space:nowrap;padding:7px 12px;font-size:13px}
nav small{font-size:11px;color:#93aed1;font-weight:600;font-variant-numeric:tabular-nums}
nav a[aria-current]{background:#f5f8ff;color:#123c81;font-weight:600}
nav a[aria-current] small{color:#2865ba}
nav a:hover:not([aria-current]),header button:hover{background:#294569}
header strong{font-size:13px;letter-spacing:.07em;white-space:nowrap;color:#fff}
header button{white-space:nowrap;border:0;border-radius:8px;background:none;padding:7px 9px;font-size:13px}
main{flex:1;min-height:0;position:relative}
iframe{position:absolute;border:0;inset:0;width:100%;height:100%}
[hidden]{display:none!important}
dialog{margin:auto;border:1px solid #d8e4f4;border-radius:22px;padding:26px;max-width:min(440px,93vw);color:#182942;box-shadow:0 20px 80px #16274830}
dialog::backdrop{background:#0e25464f}
dialog small{font-weight:600;color:#3268b6}
dialog h2{margin:7px 0;font-size:22px}
dialog p{color:#4c617c;line-height:1.85;margin:8px 0}
dialog p.note{font-size:12px;border-top:1px solid #dde5ee;padding-top:13px;margin:16px 0}
dialog button{padding:8px 16px;border:0;border-radius:9px;background:#2465ce;color:white;float:right}
@media(max-width:970px){header{gap:8px;padding:6px 10px}header strong{display:none}nav{gap:3px}nav a{padding:6px 10px}}
@media(max-width:660px){nav a{font-size:12px;padding:6px 7px}nav small{display:none}header button{font-size:12px;padding:5px 6px}nav{mask-image:linear-gradient(90deg,#000 95%,transparent);padding-right:10px}}
</style>
</head>
<body>
<header>
<strong>原型导航</strong>
<nav id="nav" aria-label="五个阶段"></nav>
<button id="tips" type="button">怎么试</button>
</header>
<main id="samples"></main>
<dialog id="help" aria-labelledby="title">
<small id="type"></small><h2 id="title"></h2>
<p id="how"></p>
<p class="note">五个场景各自保留本页演示状态，刷新全部重置。原型只用虚构资料，不连接真实文件、微信、邮件或 AI。正式客户端本轮只实现手动收集。</p>
<form method="dialog"><button>继续体验</button></form>
</dialog>
<script>
const screens = __DATA__;
const nav = document.getElementById('nav');
const samples = document.getElementById('samples');
const stages = new Map();
for (const [i, screen] of screens.entries()) {
  const link = document.createElement('a');
  const order = document.createElement('small');
  order.textContent = String(i + 1).padStart(2,'0');
  link.append(order, screen.label);
  link.href = '#' + screen.id;
  nav.append(link);
  stages.set(screen.id, {screen,link});
}
function openPage(){
  const id = location.hash.slice(1);
  const current = stages.get(id) || stages.get('collect');
  for (const item of stages.values()) {
    item.link.removeAttribute('aria-current');
    if (item.frame) item.frame.hidden = item !== current;
  }
  current.link.setAttribute('aria-current','page');
  current.link.scrollIntoView({block:'nearest',inline:'nearest'});
  if (!current.frame) {
    const frame = document.createElement('iframe');
    frame.title = current.screen.label;
    frame.srcdoc = current.screen.page;
    samples.append(frame);
    current.frame = frame;
  }
  document.getElementById('type').textContent='闪记　/　'+current.screen.label;
  document.getElementById('title').textContent=current.screen.title;
  document.getElementById('how').textContent=current.screen.how;
  document.title='闪记 · '+current.screen.label;
}
window.addEventListener('hashchange', openPage);
document.getElementById('tips').onclick=()=>document.getElementById('help').showModal();
openPage();
</script>
</body>
</html>
