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
      <a class="compare" href="desktop-v0.8.1/index.html">原型对照</a>
      <a class="try" href="../prototype/light-desk/index.html">体验原型 <span aria-hidden="true">↗</span></a>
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
        <p class="edition">WINDOWS　 /　0.8.1　 ·　 项目手册</p>
        <h1>收下眼前的消息，<br>继续手头的工作。</h1>
        <p class="lead">按住 Alt 右击选区或文件，连按两下 Alt 收刚复制的图片。输入几个字找到项目，确认后保存。临时切到别的项目，正在写的草稿仍留在原处。</p>
        <div class="links">
          <a href="#s-17-desktop"><b>桌面端入门</b><span>悬浮窗口、资料管理、按键收取</span></a>
          <a href="desktop-v0.8.1/index.html"><b>原型和实测对照</b><span>六个场景并排、叠图比较</span></a>
          <a href="#s-18-desktop-tests"><b>桌面端验收</b><span>测试证据与未验证范围</span></a>
        </div>
        <div class="collection-pair">
          <a href="#s-17-desktop"><img src="desktop-v0.8.1/import-desktop.png" alt="收取文字时确认用途与项目"></a>
          <a href="#s-18-desktop-tests"><img src="desktop-v0.8.1/image-desktop.png" alt="图片收取与缩略图"></a>
        </div>
        <div class="how">
          <h2>第一次使用</h2>
          <p>运行包请完整解压，打开 <code>Shanji.exe</code>。从源码运行请用 <code>run.cmd</code>。若旧版仍在托盘，请先保存并退出。只有浏览器时可以直接打开上方原型。</p>
          <p>按住 Alt 右击文件，首次选择一个真实项目的上级目录。输入名称后核对完整路径，回车确认。除明确新建空目录外，闪记不往目标目录写入任何文件。回查备注按 <kbd>Ctrl</kbd> + <kbd>F</kbd> 输入当初那句话。</p>
        </div>
        <p class="note">前两章记录新版的操作方法和验证范围。旧版文档保留当时的快捷键。其他阶段可以在<a href="../prototype/stages.html">五阶段原型</a>中体验。正文和图片可离线阅读，外部参考与源码链接需要网络。</p>
      </section>
      <!-- DOCUMENTS -->
      <footer><a href="#start">返回概览 ↑</a><a href="https://github.com/liuyz1996/shanji">GitHub 仓库 ↗</a></footer>
    </main>
  </div>
</body>
</html>
