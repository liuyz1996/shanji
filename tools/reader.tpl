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
      <a class="try" href="../prototype/intent/index.html">体验原型 <span aria-hidden="true">↗</span></a>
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
        <p class="edition">WINDOWS　 /　0.7.0　 ·　 项目手册</p>
        <h1>收下眼前的消息，<br>继续手头的工作。</h1>
        <p class="lead">按住 Alt 左击选区或文件，连按两下 Alt 收刚复制的图片。输入几个字找到项目，确认后保存。临时切到别的项目，正在写的草稿仍留在原处。</p>
        <div class="links">
          <a href="#s-15-same-key-images"><b>试试同键收藏</b><span>快捷键、缩略图与联想</span></a>
          <a href="#s-09-collection"><b>试一次真实收集</b><span>选定范围、搜索和关联</span></a>
          <a href="#s-16-usability"><b>电脑易用性测试</b><span>测试证据与未验证范围</span></a>
        </div>
        <div class="collection-pair">
          <a href="#s-15-same-key-images"><img src="media-v0.7/clipboard.png" alt="桌面收取图片时显示六个常用项目"></a>
          <a href="#s-16-usability"><img src="media-v0.7/suggestion.png" alt="输入近音字后可用 Tab 接受建议"></a>
        </div>
        <div class="how">
          <h2>第一次使用</h2>
          <p>运行包请完整解压，打开 <code>Shanji.exe</code>。从源码运行请用 <code>run.cmd</code>。若旧版仍在托盘，请先保存并退出。只有浏览器时可以直接打开上方原型。</p>
          <p>按住 Alt 点文件，首次选择一个真实项目的上级目录。输入名称后核对完整路径，回车确认。除明确新建空目录外，闪记不往目标目录写入任何文件。回查备注按 <kbd>Ctrl</kbd> + <kbd>F</kbd> 输入当初那句话。</p>
        </div>
        <p class="note">前两章记录新版的操作方法和验证范围。其他阶段可以在<a href="../prototype/stages.html">五阶段原型</a>中体验。正文和图片可离线阅读，外部参考与源码链接需要网络。</p>
      </section>
      <!-- DOCUMENTS -->
      <footer><a href="#start">返回概览 ↑</a><a href="https://github.com/liuyz1996/shanji">GitHub 仓库 ↗</a></footer>
    </main>
  </div>
</body>
</html>
