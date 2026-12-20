'use strict';
const ICONS = {
  bolt: '<path fill="currentColor" stroke="none" d="M13.1 1.8a1 1 0 0 1 1.8.9l-1.7 6.4h5.7a1.1 1.1 0 0 1 .8 1.9L10.6 22a1 1 0 0 1-1.8-.9l1.8-6.6H4.9a1.1 1.1 0 0 1-.8-1.9z"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  next:'<path d="m9 6 6 6-6 6"/>',
  search:'<circle cx="10.7" cy="10.7" r="7.6"/><path d="m16.1 16.1 5 5"/>',
  pin:'<path d="M7.6 3h8.8a1 1 0 0 1 .8 1.6L16 6.3V11l2.5 2.5a1 1 0 0 1-.7 1.7H6.2a1 1 0 0 1-.7-1.7L8 11V6.3L6.8 4.6A1 1 0 0 1 7.6 3ZM12 16v5"/>',
  more:'<g fill="currentColor" stroke="none"><circle cx="4.6" cy="12" r="1.9"/><circle cx="12" cy="12" r="1.9"/><circle cx="19.4" cy="12" r="1.9"/></g>',
  minus:'<path d="M5 12h14"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  star:'<path d="M12 2.7 15 9l6.9.8-5 4.8 1.3 6.8-6.2-3.3-6.2 3.3 1.3-6.8-5-4.8L9 9Z"/>',
  note:'<path d="M5 21h10l4-4V5q0-2-2-2H6Q4 3 4 5v14q0 2 1 2Zm9 0v-5h5M8 8h7m-7 4h5"/>',
  chat:'<path d="M21 11.2a8.7 8.7 0 0 1-9 8.6 9 9 0 0 1-4-.9l-5 1.6 1.5-4.7A8 8 0 0 1 3 11.2a9 8.6 0 0 1 18 0Z"/><path stroke-width="2.6" d="M8.5 11.3h.1m3.4 0h.1m3.4 0h.1"/>',
  sheet:'<path d="M6 2.5h8l5 5v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-15a2 2 0 0 1 2-2Zm8 0V8h5M8 12h7m-7 3h7m-7 3h7m-4-6v6"/>',
  send:'<path stroke-width="2.1" d="M12 20V4m-7 7 7-7 7 7"/>',
  folder:'<path d="M4.5 5h5.1l2 2h7.9a2 2 0 0 1 2 2v8.5a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Zm-2 5h19"/>',
  plus:'<path d="M4 12h16M12 4v16"/>',
  done:'<path d="m5 12 4.5 4.5L19 7"/>',
  circ:'<circle cx="12" cy="12" r="9"/><path d="m7.5 12 3 3 6-6"/>',
  exit:'<path d="M10 4H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h5M8 12h13m-5-5 5 5-5 5"/>',
  close:'<path d="m6 6 12 12M6 18 18 6"/>',
  link:'<path d="m9 15 6-6M10 7l2.5-2.5a5 5 0 0 1 7 7L17 14m-3 3-2.5 2.5a5 5 0 0 1-7-7L7 10"/>',
  tray:'<path d="m2.5 13 3-8h13l3 8v5a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2ZM3 13h5l2 3h4l2-3h5"/>',
  key:'<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M9 15h6"/>',
  trash:'<path d="M3 6h18m-16 0 1 13a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2l1-13M9 6V4q0-1.5 1.5-1.5h3Q15 2.5 15 4v2m-5 4v7m4-7v7"/>',
  log:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 11h8m-8 4h4"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/>',
  cursor:'<path d="m4 3 16 7-7 2 4 7-2.8 1.6-4-7L6 19Z"/>',
  export:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  expand:'<path d="M14 4h6v6M10 20H4v-6M4 10V4h6m4 16h6v-6"/>',
  external:'<path d="M14 4h6v6m0-6L9 15M9 5H5v14h14v-4"/>',
  tune:'<path d="M4 6h9m4 0h3M4 18h3m4 0h9M4 12h5m4 0h7"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="18" r="2"/><circle cx="11" cy="12" r="2"/>'
};
function glyph(name,size=17){
  return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" stroke="currentColor" stroke-width="var(--line,1.7)" fill="none" stroke-linejoin="round" stroke-linecap="round">'+ICONS[name]+'</svg>';
}
function mark(){return '<i class="appmark">'+glyph('bolt',21)+'</i>';}
Object.assign(ICONS,{
  mail:'<rect x="2.5" y="4.5" width="19" height="15" rx="2.5"/><path d="m4 7 8 6 8-6"/>',
  picture:'<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="1.7"/><path d="m4 18 4-4 3 2 5-6 5 6"/>',
  web:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c-5 5-5 13 0 18 5-5 5-13 0-18"/>'
});

Object.assign(ICONS,{
  compare:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16m6-16v16"/>',
  inspect:'<rect x="3" y="3" width="18" height="16" rx="3" stroke-dasharray="4 4"/><path d="m11 18 8-8 2 2-8 8-3 1z" fill="white"/>',
  pencil:'<path d="m15 5 4 4m2-2-4-4L4 16l-1 5 5-1Z"/>',
  help:'<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 4.4 1.6C13 11.6 12 12 12 13.5M12 16.5h.01"/>',
  reset:'<path d="M4 10a8 8 0 1 1 0 6M4 4v6h6"/>',
  enter:'<path d="M20 5v7q0 3-3 3H4l5-5M4 15l5 5"/>',
  sidebar:'<rect x="2.5" y="3.5" width="19" height="17" rx="3"/><path d="M14.5 4v16"/>',
  target:'<path d="M9 3H5a2 2 0 0 0-2 2v4m12-6h4a2 2 0 0 1 2 2v4M9 21H5a2 2 0 0 1-2-2v-4m12 6h4a2 2 0 0 0 2-2v-4"/><circle cx="12" cy="12" r="3"/>',
  drag:'<path stroke-width="3.3" d="M9 6h.1M15 6h.1M9 12h.1M15 12h.1M9 18h.1M15 18h.1"/>',
  back:'<path d="m10 5-7 7 7 7M3 12h18"/>',
  undo:'<path d="M3 10h12a5 5 0 1 1 0 10h-3M3 10l5-5m-5 5 5 5"/>',
  moreVert:'<path stroke-width="3.4" d="M12 5h.1M12 12h.1M12 19h.1"/>',
  doc:'<path d="M6 2.5h8l5 5v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-15a2 2 0 0 1 2-2Zm8 0V8h5M8 12h7m-7 4h5"/>',
  arrow:'<path d="M3 12h18m-6-6 6 6-6 6"/>',
  light:'<path d="M9 18h6m-5 3h4M9 15c0-3-3.5-3-3.5-7a6.5 6.5 0 0 1 13 0c0 4-3.5 4-3.5 7Z"/>',
  bookmark:'<path d="M5 21V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16l-7-5Z"/>',
  bubbles:'<path d="M9 16a8 8 0 0 1-2-.4L3 17l1-3A6.8 6.8 0 0 1 2 9c0-4 4-7 8-7 3.5 0 6.5 1.9 7.5 5M7 8h.1m5-.1h.1"/><path d="M22 14.8c0 1.5-.6 2.9-1.8 4l.6 2.6-3.2-1a7.5 7.5 0 0 1-2 .2c-3.6 0-6.5-2.6-6.5-5.8S12 9 15.6 9c3.5 0 6.4 2.6 6.4 5.8Zm-8.6-1h.1m4.1 0h.1"/>',
  spin:'<path d="M18 7V3m0 4h-4m4 0a8 8 0 1 0 2 9"/>',
  archive:'<path d="M4 9v10a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9M2 4h20v5H2Z M9 13h6"/>',
  layers:'<path d="m2 8 10-5 10 5-10 5-10-5Zm0 5 10 5 10-5M2 17l10 5 10-5"/>'
});
