// Resolve a native drop only while its original picker, project and target still exist.
window.sjFileBatch = (() => {
  let active = null;
  // Draft-only metadata. It must not follow file names into storage or logs.
  const exclusions = new WeakMap();
  function describe(omitted = {}) {
    const labels = [];
    if (omitted.folders) labels.push(omitted.folders + ' 个文件夹');
    if (omitted.unavailable) labels.push(omitted.unavailable + ' 个失效或不可读项');
    if (omitted.unsupported) labels.push(omitted.unsupported + ' 个不支持的路径');
    const message = labels.length ? ['已跳过 ' + labels.join('、')] : [];
    if (omitted.overflow) {
      const next = omitted.nextName ? '，从「' + omitted.nextName.slice(0,48) + '」起另选' : '，请分批收取';
      message.push('本次最多 ' + omitted.limit + ' 项，另有 ' + omitted.overflow + ' 项未加入' + next);
    }
    return message.join(' · ');
  }

  function mark(rows, packet) {
    if (!packet.skipped) return '';
    const reasons = packet.omissions;
    const message = describe(reasons) || '已跳过 ' + packet.skipped + ' 个无法关联的项目';
    const detail = {message};
    for (const row of rows) exclusions.set(row, detail);
    return message;
  }

  function summary(rows) {
    const unique = new Set(rows.map(row=>exclusions.get(row)).filter(Boolean));
    return [...unique].map(entry=>entry.message).join(' · ');
  }

  function context(point) {
    const target = Number.isFinite(point.x) ? document.elementFromPoint(point.x, point.y) : null;
    const destination = target?.closest('[data-project],[data-to],[data-cmd]');
    return [project, tab, quickActive, drop.hidden, selected, queued, queued?.length,
            popup.hidden, popup.firstElementChild, drop.firstElementChild,
            target, destination?.dataset.project, destination?.dataset.to, destination?.dataset.cmd];
  }

  function clear() {
    active.listeners.abort();
    active.status.remove();
    active = null;
  }

  function cancel(ticket) {
    if (active?.ticket !== ticket) return;
    const pointed = Number.isFinite(active.point.x);
    clear();
    if (pointed) sjDesktop.fileHover('dragleave', 0, 0);
  }

  // Install before the desktop mounts its panel-close Escape handlers.
  window.addEventListener('keydown', event => {
    if (!active || event.isComposing || event.key !== 'Escape') return;
    event.preventDefault();
    event.stopImmediatePropagation();
    cancel(active.ticket);
  }, true);

  function begin(ticket, total, point) {
    if (active) cancel(active.ticket);
    if (document.querySelector('#logManager')) return;
    const status = document.createElement('div');
    status.id = 'sjFileProgress';
    status.setAttribute('role','status');
    status.style.cssText = 'position:fixed;z-index:2147483647;background:#203652;color:white;' +
      'pointer-events:none;padding:7px 12px;border-radius:10px;font:13px system-ui;';
    const box = (popup.hidden ? shelf : popup).getBoundingClientRect();
    status.style.left = (box.left + 12) + 'px';
    status.style.top = (box.top + 12) + 'px';
    const listeners = new AbortController();
    active = {ticket, total, point, original:context(point), status, listeners};
    const interrupt = () => cancel(ticket);
    for (const type of ['pointerdown','input','keydown','wheel']) {
      window.addEventListener(type, interrupt, {capture:true, signal:listeners.signal});
    }
    if (total > 1) document.body.append(status);
    update(ticket, 0);
  }

  function update(ticket, count) {
    if (active?.ticket !== ticket) return false;
    if (context(active.point).some((value, i) => value !== active.original[i])) {
      cancel(ticket);
      return false;
    }
    active.status.textContent = '检查文件 ' + count + ' / ' + active.total + '　Esc 取消';
    return true;
  }

  function finish(ticket, packet) {
    if (!update(ticket, active?.total)) return false;
    clear();
    sjDesktop.importFiles(packet);
    return true;
  }

  return {begin, update, cancel, finish, describe, mark, summary};
})();
