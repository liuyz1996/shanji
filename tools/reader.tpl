<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>闪记 · Windows 项目手册</title>
  <link rel="icon" href="../ui/shanji.svg">
  <link rel="stylesheet" href="design/reader.css">
  <script src="design/reader.js" defer></script>
</head>
<body>
  <header class="top">
    <a class="brand" href="#start"><img src="../ui/shanji.svg" alt="">闪记 <span>项目手册</span></a>
    <div><button id="contents" aria-controls="outline" aria-expanded="false">目录</button>
      <a class="compare" href="compare.html">原型对照</a>
      <a class="try" href="../prototype/stages.html">体验原型 <span aria-hidden="true">↗</span></a>
    </div>
  </header>
  <div class="layout">
    <aside id="outline">
      <nav aria-label="手册目录">
        <a class="home" href="#start">交付概览</a>
        <!-- CHAPTERS -->
      </nav>
    </aside>
    <main>
      <section id="start">
        <p class="edition">WINDOWS　 /　0.6.0　 ·　 项目手册</p>
        <h1>把材料放进项目，<br>凭一句话找回来。</h1>
        <p class="lead">先从一份文件开始。点选、输入目录名、确认，原件留在原处。手动收集已接入 Windows，批量核对、写作、桌面助手和办公插件可在原型里试用。</p>
        <div class="links">
          <a href="../prototype/stages.html"><b>看五阶段原型</b><span>单文件切换五个工作场景</span></a>
          <a href="#s-09-collection"><b>试一次真实收集</b><span>选定范围、搜索和关联</span></a>
          <a href="#s-14-validation"><b>查看最终验收</b><span>测试证据与未验证范围</span></a>
        </div>
        <a href="../prototype/stages.html" class="poster"><img src="assets/collect-hub.png" alt="模拟文件与手动收集界面"></a>
        <div class="how">
          <h2>第一次使用</h2>
          <p>运行包请完整解压，打开 <code>Shanji.exe</code>。从源码运行请用 <code>run.cmd</code>。若旧版仍在托盘，请先保存并退出。只有浏览器时可以直接打开上方原型。</p>
          <p>按住 Alt 点文件，首次选择一个真实项目的上级目录。输入名称后核对完整路径，回车确认。除明确新建空目录外，闪记不往目标目录写入任何文件。回查备注按 <kbd>Ctrl</kbd> + <kbd>F</kbd> 输入当初那句话。</p>
        </div>
        <p class="note">目录前六章为本轮交付，其后为 v0.5.0 历史资料。复制规则和产品边界以<a href="#s-14-validation">最终验收</a>为准。正文和图片可离线阅读，外部参考与源码链接需要网络。</p>
      </section>
      <!-- DOCUMENTS -->
      <footer><a href="#start">返回概览 ↑</a><a href="https://github.com/liuyz1996/shanji">GitHub 仓库 ↗</a></footer>
    </main>
  </div>
</body>
</html>
