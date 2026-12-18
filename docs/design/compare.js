(() => {
  'use strict';
  const scenes = [
    ['F1', '展开清单', '三份材料，两份同名', '两边都能按大小区分报价单。桌面版收紧了项目行，第三个置顶项目也能直接点到。'],
    ['F1-undo', '移出与撤销', '只收下正确的两份', '移出 176 KB 的报价单。保留 248 KB 的报价单和 620 KB 的校样，点撤销可以恢复原顺序。'],
    ['F2', '按原话查找', '用“蓝底”找到附件', '两边都高亮原话。桌面版把短备注整句显示，并在搜索框内保留独立的清空按钮。'],
    ['F2-detail', '附件详情', '查到后直接处理', '移动到项目和转为待办都能直接点。桌面版多一排常用操作。有实际副本时还可以定位文件。'],
    ['F3-menu', '菜单入口', '从“更多”进入待整理', '原型用简短菜单说明意图。桌面菜单还包含快捷键、背景透明度、日志和退出等实际操作。'],
    ['F3', '待整理', '资料和待办一起分配', '两个入口都能打开这份清单。点任意一行选择项目，原状态保留，移错后可以撤销。'],
    ['F4', '待办日期', '用两次点击保存日期', '点明天，再点保存。日期按本地日历计算，原分组不变。桌面版另有可搜索的项目选择和删除按钮。'],
  ];
  const $ = id => document.getElementById(id);
  const steps = $('steps');
  let current = 0;

  function show(index) {
    current = (index + scenes.length) % scenes.length;
    const [name, title, subject, description] = scenes[current];
    const [width, height] = name.startsWith('F1') ? [372, 436] : [356, 572];
    document.documentElement.style.setProperty('--width', width + 'px');
    $('size').textContent = width + ' × ' + height + ' 逻辑像素';
    $('subject').textContent = subject;
    $('description').textContent = description;
    $('current').textContent = (current + 1) + ' / ' + scenes.length;
    for (const [i, link] of Array.from(steps.children).entries()) {
      if (i === current) {
        link.setAttribute('aria-current', 'step');
      } else {
        link.removeAttribute('aria-current');
      }
    }
    for (const id of ['original', 'actual', 'under', 'over']) {
      const original = id === 'original' || id === 'under';
      const img = $(id);
      img.src = 'assets/compare/' + name + (original ? '-html.png' : '-qt.png');
      img.width = width;
      img.height = height;
      img.alt = title + (original ? ' · HTML 原型' : ' · Windows 实装');
    }
  }
  function byHash() {
    const index = scenes.findIndex(([key]) => '#' + key === location.hash);
    show(Math.max(0, index));
  }
  for (const [index, [key, title]] of scenes.entries()) {
    const link = document.createElement('a');
    const order = document.createElement('span');
    order.textContent = String(index + 1).padStart(2, '0');
    link.href = '#' + key;
    link.append(order, title);
    steps.append(link);
  }
  function mode(wipe) {
    $('stage').hidden = wipe;
    $('composite').hidden = !wipe;
    $('two').setAttribute('aria-pressed', String(!wipe));
    $('wipe').setAttribute('aria-pressed', String(wipe));
  }
  $('two').onclick = () => mode(false);
  $('wipe').onclick = () => mode(true);
  $('divide').oninput = event => {
    $('composite').style.setProperty('--clip', event.target.value + '%');
  };
  $('prev').onclick = () => { location.hash = scenes[(current + scenes.length - 1) % scenes.length][0]; };
  $('next').onclick = () => { location.hash = scenes[(current + 1) % scenes.length][0]; };
  window.addEventListener('hashchange', byHash);
  byHash();
  if (window.matchMedia('(max-width: 690px)').matches) { mode(true); }
})();
