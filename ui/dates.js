// The input remains the source of truth until the existing task form is saved.
window.mountDates = function () {
  const DAYS_IN_WEEK = 7;
  const MONDAY = 1;
  const LOCAL_NOON = 12;
  const OPTIONS = [
    ['today', '今天'], ['tomorrow', '明天'], ['monday', '下周一'], ['clear', '清除']
  ];

  function localDates(now) {
    const monday = (MONDAY - now.getDay() + DAYS_IN_WEEK) % DAYS_IN_WEEK || DAYS_IN_WEEK;
    function afterDays(offset) {
      const date = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset, LOCAL_NOON);
      const pad = number => String(number).padStart(2, '0');
      return [date.getFullYear(), pad(date.getMonth() + 1), pad(date.getDate())].join('-');
    }
    return {today: afterDays(0), tomorrow: afterDays(1), monday: afterDays(monday), clear: ''};
  }

  function attachDates(field) {
    const group = document.createElement('div');
    group.className = 'sj-dates';
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', '快速设置截止时间');
    for (const [key, label] of OPTIONS) {
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.date = key;
      button.dataset.cmd = 'setDueDate';
      button.textContent = label;
      group.append(button);
    }
    let preferred;
    function updateSelection() {
      const dates = localDates(new Date());
      // On Sunday two buttons name the same day. Prefer the one just used.
      if (dates[preferred] !== field.value) {
        preferred = OPTIONS.find(([key]) => dates[key] === field.value)?.[0];
      }
      for (const button of group.children) {
        const key = button.dataset.date;
        const clear = key === 'clear';
        button.title = clear ? '清空截止时间' : dates[key];
        button.disabled = clear && !field.value;
        button.setAttribute('aria-pressed', String(!clear && key === preferred));
      }
    }
    group.onclick = event => {
      const button = event.target.closest('[data-date]');
      if (!button) {
        return;
      }
      // Recompute at click time in case the form was open over midnight.
      preferred = button.dataset.date;
      field.value = localDates(new Date())[preferred];
      field.dispatchEvent(new Event('input', {bubbles:true}));
      popup.querySelector('#saveT,#update').scrollIntoView({block:'nearest'});
    };
    field.closest('.opts').after(group);
    field.addEventListener('input', updateSelection);
    updateSelection();
  }

  window.sjAttachDates = attachDates;
  const showTask = editTask;
  editTask = (item, fresh = false) => {
    showTask(item, fresh);
    attachDates(popup.querySelector('#ed'));
    popup.querySelector('#titleTask').focus({preventScroll:true});
  };
};
