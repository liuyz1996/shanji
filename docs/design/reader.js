(() => {
  'use strict';
  const button = document.querySelector('#contents');
  const nav = document.querySelector('#outline');
  const links = [...nav.querySelectorAll('a')];
  const chapters = links.map(link => document.querySelector(link.hash));
  const narrow = window.matchMedia('(max-width: 850px)');
  function toggle(visible) {
    nav.classList.toggle('open', visible);
    button.setAttribute('aria-expanded', String(visible));
  }
  button.addEventListener('click', () => toggle(!nav.classList.contains('open')));
  nav.addEventListener('click', event => {
    if (event.target.closest('a')) { toggle(false); }
  });
  window.addEventListener('keydown', event => {
    if (event.key === 'Escape' && nav.classList.contains('open')) {
      toggle(false);
      button.focus();
    }
  });
  document.addEventListener('pointerdown', event => {
    if (!nav.contains(event.target) && !button.contains(event.target)) { toggle(false); }
  });
  let active = -1;
  let frame = 0;
  function update() {
    frame = 0;
    let index = chapters.findLastIndex(item => item && item.getBoundingClientRect().top < 136);
    if (window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 3) {
      index = links.length - 1;
    }
    if (index === active || index < 0) { return; }
    active = index;
    for (const link of links) { link.removeAttribute('aria-current'); }
    const current = links[index];
    current.setAttribute('aria-current', 'location');
    if (!narrow.matches) {
      const pos = current.getBoundingClientRect();
      if (pos.bottom > innerHeight - 26 || pos.top < 83) {
        nav.scrollTop += pos.top - innerHeight / 2;
      }
    }
  }
  function scheduleUpdate() {
    if (!frame) { frame = requestAnimationFrame(update); }
  }
  window.addEventListener('scroll', scheduleUpdate, {passive:true});
  window.addEventListener('resize', scheduleUpdate);
  window.addEventListener('load', scheduleUpdate);
  update();
})();
