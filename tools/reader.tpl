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
      <a class="try" href="../prototype/standalone.html">体验原型 <span aria-hidden="true">↗</span></a>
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
        <p class="edition">WINDOWS　 /　0.5.0　 ·　 项目手册</p>
        <h1>把材料放进项目，<br>凭一句话找回来。</h1>
        <p class="lead">用一条客户留言、两份同名报价和一张校样，走完收集、核对、查找与跟进。适合同时推进几个项目的个人工作台。</p>
        <div class="links">
          <a href="../prototype/standalone.html"><b>试用 HTML 原型</b><span>50 个模拟项目，刷新重置</span></a>
          <a href="compare.html"><b>看七组画面对照</b><span>并排查看或拖动分隔线</span></a>
          <a href="#s-07-results"><b>查看最终验收</b><span>测试证据与未验证范围</span></a>
        </div>
        <a href="../prototype/standalone.html" class="poster"><img src="assets/prototype.png" alt="模拟客户会话、待归档附件及项目选择面板"></a>
        <div class="how">
          <h2>第一次使用</h2>
          <p>运行包请完整解压，打开 <code>Shanji.exe</code>。从源码运行请用 <code>run.cmd</code>。若旧版仍在托盘，请先保存并退出。只有浏览器时可以直接打开上方原型。</p>
          <p>在标题栏创建常用项目，置顶不超过三个。拖入材料后直接选资料、待办或收藏。暂时不确定去向的内容可先放未分类，随后点蓝色数字分配。搜索时按 <kbd>Ctrl</kbd> + <kbd>F</kbd> 输入当初那句话。</p>
        </div>
        <p class="note">目录按开发顺序排列。首轮和复测数字分别保留，最终结论以<a href="#s-07-results">最终验收</a>为准。正文和图片可离线阅读，外部参考与源码链接需要网络。</p>
      </section>
      <!-- DOCUMENTS -->
      <footer><a href="#start">返回概览 ↑</a><a href="https://github.com/liuyz1996/shanji">GitHub 仓库 ↗</a></footer>
    </main>
  </div>
</body>
</html>
