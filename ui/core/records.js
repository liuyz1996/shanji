/* exported taskTags, taskView, fileActions, putMany */
function taskTags(v) {
  return '<div class="tag"><button data-act="project">' + dot(v.p) + esc(projectName(v.p)) +
    '</button>' + (!v.done ? '<button data-act="when" title="点击切换今天或稍后">' + groupName(v) + ' ' +
    ic('ArrowLeftRight', 12) + '</button>' : '') + (v.priority == '重要' ?
    '<button class="late" data-act="more">重要</button>' : '') + (v.due ?
    '<button data-act="more" class="due">' + esc(v.due) + '</button>' : '') + '</div>';
}

function taskView(a) {
  const b = a.filter(scope);
  return ['今天', '稍后', '已完成'].map((h, i) => {
    const vs = b.filter(v => groupName(v) == h).sort((x, y) => Number(!!y.pin) - Number(!!x.pin) ||
      Number(y.priority == '重要') - Number(x.priority == '重要'));
    return '<section class="group" data-group="' + i + '"><div class="head">' + ic(['Sun',
      'CalendarDays', 'CircleCheck'][i], 15) + h + ' <strong>' + vs.length + '</strong>' + (i < 2 ?
      '<button data-new="' + i + '">' + ic('Plus', 15) + ' 添加</button>' : '') + '</div>' +
        vs.map(card).join('') + (!vs.length ?
      '<div class="sub" style="padding:3px 8px 9px">暂无任务</div>' : '') + '</section>';
  }).join('');
}

function shift(v, i) {
  const old = groupName(v);
  v.done = i == 2;
  if (!v.done) {
    v.later = i == 1;
  }
  log(v.t, old + ' → ' + groupName(v), v);
  render();
  msg('已移到' + groupName(v));
}

function editTask(v, fresh = false) {
  const status = ['今天', '稍后', '已完成'].map(name =>
    '<option ' + (name === groupName(v) ? 'selected' : '') + '>' + name + '</option>');
  const remove = '<button class="ic" title="删除任务" id="delT">' + ic('Trash2') + '</button>';
  const caption = fresh ? '' : '<div class="srcbox">' + esc(v.src) + ' · ' + esc(v.time) +
    (v.sub ? '　' + esc(v.sub) : '') + (v.original ? '<p>' + esc(v.original) + '</p>' : '') +
    (v.img ? '<img src="' + esc(v.img) + '" alt="截图原图">' : '') + '</div>';
  dialog(fresh ? '新建待办' : '任务详情',
    '<textarea aria-label="任务标题" id="titleTask" placeholder="准备做什么？">' + esc(v.t) + '</textarea>' +
    '<div class="opts"><label>归属项目<input type="hidden" id="ep" value="' + (v.p ?? -2) + '">' +
    '<button type="button" id="epPick">' + esc(projectName(v.p)) + ic('ChevronDown', 14) +
    '</button></label><label>处理状态<select id="ew">' + status.join('') +
    '</select></label><label>截止时间<input id="ed" placeholder="可不填" value="' + esc(v.due || '') +
    '"></label><label>优先级<select id="ei"><option>普通</option><option ' +
    (v.priority === '重要' ? 'selected' : '') + '>重要</option></select></label></div>' +
    '<div class="row"><button id="saveT" class="act">保存任务</button><span class="sp"></span>' +
    (fresh ? '' : remove) + '</div>' + caption);
  $('#epPick').onclick = () => {
    const wrap = document.createElement('div');
    wrap.id = 'taskChooser';
    wrap.innerHTML = '<div class="row"><strong>归属项目</strong><span class="sp"></span>' +
      '<button id="backTask" class="act">返回</button></div><div id="taskFind"></div>';
    popup.append(wrap);
    $('#backTask').onclick = () => wrap.remove();
    renderChooser($('#taskFind'), false, p => {
      $('#ep').value = p;
      $('#epPick').innerHTML = esc(projectName(p)) + ic('ChevronDown', 14);
      wrap.remove();
    }, false, +$('#ep').value);
  };
  $('#saveT').onclick = () => {
    const t = $('#titleTask').value.trim();
    if (!t) {
      return $('#titleTask').focus();
    }
    const state = $('#ew').value;
    if (t != v.t) {
      v.verb = '';
    }
    Object.assign(v, {
      t,
      p: +$('#ep').value,
      due: $('#ed').value.trim(),
      priority: $('#ei').value,
      done: state == '已完成',
      later: state == '稍后' || state == '已完成' && !!v.later
    });
    if (fresh) {
      items.unshift(v);
    }
    popup.hidden = true;
    log(t, fresh ? '添加待办' : '更新待办', v);
    recentP(v.p);
    if (project != -1 && project != v.p) {
      selectP(v.p);
    }
    if (origin != v.src) {
      origin = '';
    }
    go(1);
    reveal(v);
    msg('已保存 · ' + projectName(v.p));
  };
  if (!fresh) {
    $('#delT').onclick = () => {
      const i = items.indexOf(v);
      items.splice(i, 1);
      popup.hidden = true;
      render();
      msg('已删除任务', () => items.splice(i, 0, v));
    };
  } else {
    $('#titleTask').focus();
  }
}

function reveal(v) {
  list.querySelector('[data-id="' + v.id + '"]')?.scrollIntoView({block: 'nearest'});
}

function moreCard(v) {
  dialog('更多操作', '<div class="actionlist">' + [['more', 'Pencil', v.todo ? '编辑待办' : '查看详情与编辑'],
    ['purpose', 'Layers', '更改用途'], ['project', 'Folder', '移动到项目'], ...(v.todo ? [] : [['todo',
      'SquareCheckBig', '转为待办']]), ['fav', 'Pin', v.pin ? '取消置顶' : '置顶']].map(([a, i,
    t]) => '<button data-option="' + a + '">' + ic(i) + t + '</button>').join('') + '</div>');
  popup.querySelectorAll('[data-option]').forEach(b => b.onclick = () => {
    popup.hidden = true;
    act(v, b.dataset.option);
  });
}

function source(v) {
  return v.origin || (['微信', '邮件', '网页', '截图', '文件'].includes(v.src) ? v.src : v.k == 'link' ?
    '网页' : v.k == 'file' || v.k == 'img' ? '文件' : '手动');
}

function scope(v) {
  return (project == -1 || v.p == project) && (!origin || source(v) == origin);
}

function role(v) {
  return v.todo ? '待办' : '资料';
}

function purposeLabel(v) {
  return role(v) + (v.star ? ' · 已收藏' : '');
}

function putNotice(rows, m, undo) {
  if (quickActive) {
    close();
  }
  const v = rows[0];
  const label = (rows.length > 1 ? rows.length + ' 项 · ' : '') + projectName(v.p) + ' / ' + (m == 2 ?
    '已收藏' + (v.todo ? '待办' : '资料') : purposeLabel(v));
  msg(label, undo);
  const a = $('#toast');
  const b = document.createElement('button');
  b.textContent = '改用途';
  b.className = 'doit';
  b.onclick = () => {
    a.hidden = true;
    chooseUse(rows);
  };
  a.insertBefore(b, a.firstElementChild);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => a.hidden = true, 5200);
}

function chooseUse(rows) {
  const v = rows[0];
  dialog('更改用途', '<div class="intentname">' + esc(projectName(v.p)) + ' · ' + esc(v.original || v.t) +
    (rows.length > 1 ? ' 等 ' + rows.length + ' 项' : '') + '</div><div class="intentrow">' + [ ['Folder',
    '资料', '保存原件信息，不列入待办'], ['SquareCheckBig', '待办', '保留来源，添加可勾选的任务'], ['Star', v.star ? '取消收藏' : '加入收藏',
    '只切换星标，不改变待办状态'] ].map(([i, t, desc], m) => '<button data-purpose="' + m + '">' + ic(i, 21) +
      '<span><strong>' + t + '</strong><small>' + desc + '</small></span><span class="flag">' +
      (m == (v.todo ? 1 : 0) ? '当前' : m == 2 && v.star ? '已收藏' : '') + '</span></button>').join('') +
      '</div>');
  popup.querySelectorAll('[data-purpose]').forEach(b => b.onclick = () => {
    popup.hidden = true;
    changeUse(rows, +b.dataset.purpose, v.p, true);
  });
}

function asPurpose(v, m) {
  if (m == 2) {
    v.star = true;
    return;
  }
  if (m == 1 && !v.todo) {
    v.original = v.t;
    v.t = v.savedTitle || v.task || (v.k == 'file' ? '处理 ' + v.t : v.t);
    v.todo = true;
    v.done = false;
    v.priority = v.priority || '普通';
    v.later = v.later ?? /明天|下周|下个月/.test(v.original);
  }
  if (m == 0 && v.todo) {
    v.savedTitle = v.t;
    v.t = v.original || v.t;
    v.todo = false;
    v.done = false;
  }
}

function changeUse(rows, m, p, toggle = false, keepView = false) {
  const before = rows.map(v => ({...v})), unstar = m == 2 && toggle && rows.every(v => v.star);
  for (const v of rows) {
    v.p = p;
    if (unstar) {
      v.star = false;
    } else {
      asPurpose(v, m);
    }
    log(v.t, (unstar ? '取消收藏' : m == 2 ? '加入收藏' : m == 1 ? '设为待办' : '归入资料') + ' · ' + projectName(p), v);
  }
  const v = rows[0];
  if (keepView) {
    render();
  } else {
    selectP(p);
    go(unstar ? (v.todo ? 1 : 0) : m);
    reveal(v);
  }
  putNotice(rows, unstar ? 0 : m, () => {
    rows.forEach((x, i) => {
      for (const k of Object.keys(x)) {
        delete x[k];
      }
      Object.assign(x, before[i]);
      log(x.t, '撤销变更', x);
    });
    if (keepView) {
      render();
    } else {
      selectP(v.p);
      go(v.todo ? 1 : 0);
      reveal(v);
    }
  });
}

function setFileAction(v, verb) {
  v.t = verb + ' ' + (v.original || v.t);
  v.verb = verb;
  log(v.t, '更新任务', v);
  render();
  reveal(v);
}

function fileActions(v) {
  if (!v.todo || v.k != 'file' || v.done) {
    return '';
  }
  return '<div class="fileact">' + ['审阅', '修改', '发送'].map(t => '<button class="' + (v.verb == t ?
    'chosen' : '') + '" data-act="verb' + t + '">' + t + '</button>').join('') +
      '<button data-act="more">自定义</button></div>';
}

function putMany(values, m, p) {
  if (!values.length) {
    return;
  }
  if (p == -3) {
    newWithFiles(values, m);
    return;
  }
  if (values.length == 1) {
    saveDrop(values[0], m, p);
    return;
  }
  const first = serial;
  for (const v of values) {
    add({...v, p, explicit: true}, m, true);
  }
  const last = serial;
  selectP(p);
  go(m);
  putNotice(items.filter(x => x.id >= first && x.id < last), m, () => {
    items = items.filter(x => x.id < first || x.id >= last);
  });
}

function saveDrop(v, m, p) {
  if (!v) {
    return;
  }
  if (items.includes(v)) {
    return changeUse([v], m, p);
  }
  add({...v, p, explicit: true}, m);
}

function add(v, mode = 0, quiet = false, keepView = false) {
  if (!v.t.trim()) {
    return;
  }
  const p = v.explicit ? v.p : (project != -1 ? project : v.p ?? -2);
  const a = {
    ...v,
    id: serial++,
    time: now(),
    pin: false,
    done: false,
    p,
    src: v.src || ({file: '文件', img: '图片', link: '网页', text: '手动'})[v.k]
  };
  asPurpose(a, mode);
  items.unshift(a);
  log(a.t, ['收下资料', '添加待办', '加入收藏'][mode] + ' · ' + projectName(p), a);
  if (!quiet) {
    if (keepView) {
      render();
    } else {
      selectP(p);
      go(mode);
      reveal(a);
    }
    putNotice([a], mode, () => {
      items = items.filter(x => x !== a);
      log(a.t, '已撤销', a);
    });
  }
}

function clip(v) {
  const t = v.t;
  const fallback = () => {
    const a = document.createElement('textarea');
    a.value = t;
    document.body.append(a);
    a.select();
    const ok = document.execCommand('copy');
    a.remove();
    if (ok) {
      msg('已复制');
    } else {
      detail(v);
    }
  };
  if (v.k == 'img' && navigator.clipboard && window.ClipboardItem) {
    const im = new Image();
    im.onload = () => {
      const c = document.createElement('canvas');
      c.width = im.width;
      c.height = im.height;
      c.getContext('2d').drawImage(im, 0, 0);
      c.toBlob(b => navigator.clipboard.write([new ClipboardItem({'image/png': b})])
        .then(() => msg('图片已复制')).catch(() => detail(v)));
    };
    im.src = v.img;
    return;
  }
  if (navigator.clipboard) {
    navigator.clipboard.writeText(t).then(() => msg(v.k == 'file' ?
      '已复制文件名' : '已复制')).catch(fallback);
  } else {
    fallback();
  }
}

function detail(v) {
  showRecord(v);
  desktopStages.fileDetail?.(v);
  desktopStages.sourceDetail?.(v);
  desktopStages.editor?.(v);
}

function showRecord(v) {
  if (v.todo) {
    return editTask(v);
  }
  const edit = v.k == 'text' || v.k == 'link';
  dialog('卡片详情', '<div class="sub">' + esc(projectName(v.p)) + ' · ' + esc(v.src) + ' ' + esc(v.sub ||
    '') + '</div>' + (v.img ? '<img src="' + esc(v.img) + '" alt="预览">' : '') + (edit ?
    '<textarea id="edit">' + esc(v.t) + '</textarea>' : '<p>' + esc(v.t) + '</p>') +
      '<div class="row">' + (edit ? '<button class="act" id="update">保存</button>' : '') +
      '<button class="act" id="copy">复制' + (v.k == 'file' ? '文件名' : '') +
      '</button><button class="act" id="write">放入随手写</button><button class="ic" id="remove" title="删除">' +
      ic('Trash2') + '</button></div>');
  if (edit) {
    $('#update').onclick = () => {
      if (!$('#edit').value.trim()) {
        return;
      }
      v.t = $('#edit').value.trim();
      popup.hidden = true;
      render();
    };
  }
  $('#copy').onclick = () => clip(v);
  $('#write').onclick = () => {
    popup.hidden = true;
    append(v);
  };
  $('#remove').onclick = () => {
    popup.hidden = true;
    const i = items.indexOf(v);
    if (i < 0) {
      return;
    }
    items.splice(i, 1);
    render();
    msg('卡片已移除', () => items.splice(i, 0, v));
  };
}

function act(v, a) {
  if (a == 'options') {
    return moreCard(v);
  }
  if (a == 'purpose') {
    return chooseUse([v]);
  }
  if (a == 'star') {
    return changeUse([v], 2, v.p, true, true);
  }
  if (a?.startsWith('verb')) {
    return setFileAction(v, a.slice(4));
  }
  if (a == 'project') {
    return picker(v);
  }
  if (a == 'when') {
    return shift(v, v.later ? 0 : 1);
  }
  if (a == 'check') {
    v.done = !v.done;
    log(v.t, v.done ? '完成待办' : '恢复待办', v);
    render();
  } else if (a == 'fav') {
    v.pin = !v.pin;
    render();
    if (v.pin) {
      list.scrollTop = 0;
    }
  } else if (a == 'todo') {
    changeUse([v], 1, v.p);
  } else if (a == 'more' || v.todo) {
    detail(v);
  } else {
    clip(v);
  }
}
