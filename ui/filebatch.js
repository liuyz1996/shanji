// Resolve a native drop only while its original picker, project and target still exist.
window.sjFileBatch = (() => {
  let active = null;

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

  return {begin, update, cancel, finish};
})();
