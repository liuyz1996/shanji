// Extend the existing prototype's stroke icons. All controls keep text labels or accessible names.
Object.assign(ICONS,{
  check:ICONS.done, x:ICONS.close, chevron:ICONS.next, comment:ICONS.chat,
  checkSquare:'<rect x="3" y="3.5" width="18" height="17.5" rx="4"/><path d="m7 12 3.5 3.5L17 9"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>',
  clip:'<path d="m21 11-9 9a6 6 0 0 1-8.5-8.5l8.8-8.8a4 4 0 0 1 5.7 5.7l-9 9a2 2 0 0 1-2.8-2.8l8-8"/>',
  lasso:'<path d="M8 4H5a1 1 0 0 0-1 1v3m8-4h4m4 4V5a1 1 0 0 0-1-1M4 12v4m0 3a1 1 0 0 0 1 1h3m10-10 4 4-7 7-5 1 1-5zM16 12l4 4"/>',
  monitor:'<rect x="2" y="4" width="20" height="14" rx="2.5"/><path d="M12 18v3m-4 0h8"/>',
  strip:'<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M8 5v14M16 5v14"/>',
  folderOpen:'<path d="M3 18V6a2 2 0 0 1 2-2h4.7l2.1 2.5H18A2 2 0 0 1 20 8m-17 9 2-5a2 2 0 0 1 2-1.5h14.5l-2 8a2 2 0 0 1-2 1.5h-13a1.8 1.8 0 0 1-1.5-3Z"/>',
  focus:'<path d="M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m8 0h3a2 2 0 0 0 2-2v-3"/><rect x="7" y="7" width="10" height="10" rx="2"/>',
  calendar:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4m8-4v4M8 14h1m3 0h1m3 0h1M8 17h1"/>',
  copy:'<rect x="8" y="8" width="13" height="13" rx="3"/><path d="M5 16H4a1.8 1.8 0 0 1-1-2V5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v.5"/>',
  wechat:'<g stroke="none" fill="currentColor"><path d="M1 9.7C1 5.9 4.6 3 9 3s7.6 2.4 8 5.8a7.3 7.3 0 0 0-8.1 7.6Q7 16.3 6 16l-3.1 1.6.8-2.9A6.2 6.2 0 0 1 1 9.7Z"/><path d="M23.3 15c0 1.8-1 3.2-2.4 4.4l.6 2.3-2.8-1.3q-1.1.3-2.4.3c-3.6 0-6.3-2.6-6.3-5.7 0-3 3-5.4 6.6-5.4s6.7 2.4 6.7 5.4Z"/></g><path d="M6 8h.1m5.5 0h.1m2.6 6h.1m4.4 0h.1" stroke="#fff" stroke-width="2"/>',
  prev:'<path d="m14.5 5-7 7 7 7"/>',
  arrow:'<path d="M4 12h15m-6-6 6 6-6 6"/>',
  move:'<path d="M3 7h18m-4-4 4 4-4 4M21 17H3m4-4-4 4 4 4"/>',
  list:'<path d="M9 6h12M9 12h12M9 18h12M3 6h1M3 12h1M3 18h1"/>',
  text:'<path d="M4 5h16M4 10h16M4 15h11M4 20h6"/>',
  flag:'<path d="M5 21V4q4-3 8-1t8 0v10q-4 2-8 0t-8 0"/>',
  dots:'<path stroke-width="3.2" d="M9 6h.01m6 0h.01M9 12h.01m6 0h.01M9 18h.01m6 0h.01"/>',
  power:'<path d="M12 2v10M6.1 5.8a9 9 0 1 0 11.8 0"/>'
});
const icon=(name,size=18)=>glyph(ICONS[name]?name:'note',size);
const $=(s,parent=document)=>parent.querySelector(s);
const $$=(s,parent=document)=>Array.from(parent.querySelectorAll(s));
const escapeHTML=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const act=(action,name,title,id='',size=18,cls='')=>`<button type="button" class="ico ${cls}" data-act="${action}" data-id="${id}" aria-label="${escapeHTML(title)}" title="${escapeHTML(title)}">${icon(name,size)}</button>`;
const cap=(action,name,label,id='',cls='')=>`<button type="button" class="label-btn ${cls}" data-act="${action}" data-id="${id}">${icon(name,16)}<span>${escapeHTML(label)}</span></button>`;
