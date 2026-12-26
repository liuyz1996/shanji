// A single 24-unit grid for the desktop shell. The archived HTML keeps its
// original artwork. All clickable targets and names belong to the buttons.
(() => {
  const panel = (name, body) =>
    '<g class="sj-glyph sj-glyph-' + name + '" stroke-linecap="round" stroke-linejoin="round">' + body + '</g>';
  const form = outline => '<path class="sj-form" d="' + outline + '"/>';
  const detail = outline => '<path class="sj-detail" d="' + outline + '"/>';
  const solid = outline => '<path stroke="none" fill="currentColor" d="' + outline + '"/>';
  const dot = (x, y, r = 1.55) => '<circle cx="' + x + '" cy="' + y +
    '" r="' + r + '" fill="currentColor" stroke="none"/>';
  const path = d => '<path d="' + d + '"/>';
  const sheet = 'M3.1 16V6.5c0-2.4 1.1-3.7 3.6-3.7H16';
  const page = 'M7 10.6Q7 6.8 10.7 6.8h6.9q3.8 0 3.8 3.8v6.9q0 3.8-3.8 3.8h-6.9Q7 21.3 7 17.5Z';
  const square = 'M8.2 2.8h7.6c3.5 0 5.4 1.9 5.4 5.4v7.6c0 3.5-1.9 5.4-5.4 5.4H8.2c-3.5 0-5.4-1.9-5.4-5.4V8.2c0-3.5 1.9-5.4 5.4-5.4Z';
  const star = 'M10.8 3.5q1.2-2.25 2.4 0l2.3 4.7 5.1.8q2.3.4.6 2l-3.7 3.6.9 5.2q.36 2.25-1.7 1.18L12 18.5 7.3 21q-2.1 1.04-1.7-1.2l.9-5.2L2.8 11q-1.7-1.6.6-2l5.1-.8Z';
  const folder = 'M2.2 7c0-2.2 1.1-3.3 3.3-3.3h3.2c1.2 0 1.7.25 2.5 1.1l1.1 1.3h6.2c2.2 0 3.3 1.1 3.3 3.3V17c0 2.2-1.1 3.3-3.3 3.3h-13c-2.2 0-3.3-1.1-3.3-3.3Z';
  Object.assign(icons, {
    Library: panel('library',path(sheet)+form(page)+detail('M11.2 12.1h6m-6 4h4.1')),
    Task: panel('task',form(square)+detail('m7.4 12.2 3.1 3.1 6.2-6.7')),
    Star: panel('star',form(star)),
    History: panel('history',path('M3.2 8.9A9.2 9.2 0 1 1 4.5 17M2.8 4.4v5h5')+
      detail('M12.1 7.4V12l3.35 2.2')),
    Inbox: panel('inbox',form('M5.4 5.4C5.9 4.3 6.6 4 7.8 4h8.4c1.2 0 1.9.3 2.4 1.4l3 7.1v4.7q0 3-3 3H5.4q-3 0-3-3v-4.7Z')+
      detail('M2.9 12.6H8c.4 2 1.8 3 4 3s3.6-1 4-3h5.1')),
    Pin: panel('pin','<g transform="rotate(36 12 12)">'+
      form('M7.5 3h9q1.5 0 1.5 1.5T16.5 6H16v4.4c0 1.3 3.3 1.9 3.3 4.9H4.7c0-3 3.3-3.6 3.3-4.9V6h-.5Q6 6 6 4.5T7.5 3Z')+
      path('M12 15.4v6.3')+'</g>'),
    Search: panel('search','<circle cx="10.25" cy="10.25" r="7.25"/>'+path('m15.8 15.8 5.45 5.45')),
    Ellipsis: panel('more',dot(4.5,12,1.72)+dot(12,12,1.72)+dot(19.5,12,1.72)),
    OpenManager: panel('open',path('M10 4H6a2 2 0 0 0-2 2v12q0 2 2 2h12q2 0 2-2v-4M14 3h7v7m-.5-6.5L11 13')),
    Mini: panel('mini',path('M4 5h16v14H4z')+form('M11 10h7v7h-7Z')),
    PanelLeftClose: panel('eye',path('M1.8 12C4.7 6.9 8.1 4.8 12 4.8S19.3 6.9 22.2 12C19.3 17.1 15.9 19.2 12 19.2S4.7 17.1 1.8 12Z')+dot(12,12,3.3)),
    Minus: panel('minus',path('M4.5 12h15')),
    Plus: panel('plus',path('M4 12h16M12 4v16')),
    Check: panel('check',path('m4.5 12.5 5 5 10-11')),
    X: panel('close',path('m5.8 5.8 12.4 12.4M18.2 5.8 5.8 18.2')),
    ChevronDown: panel('chevron',path('m5.7 9 6.3 6.2L18.3 9')),
    ArrowUp: panel('send',path('M12 20.3V4m-7 7 7-7 7 7')),
    Sliders: panel('filter',path('M3.3 7.2H8M13 7.2h7.7M3.3 16.8H11M16 16.8h4.7')+
      '<circle cx="10.5" cy="7.2" r="2.5"/><circle cx="13.5" cy="16.8" r="2.5"/>'),
    AllProjects: panel('grid',[3,13.5].map(x=>[3,13.5].map(y=>
      '<rect x="'+x+'" y="'+y+'" width="7.5" height="7.5" rx="2.1"/>').join('')).join('')),
    CaptureIn: panel('collect',path('M3 13.3v4.2A2.5 2.5 0 0 0 5.5 20h13a2.5 2.5 0 0 0 2.5-2.5v-4.2M12 3v11m-4.5-4.4L12 14.2l4.5-4.6')),
    Paperclip: panel('attachment',path('m19.8 10.7-8.9 8.9a5.5 5.5 0 0 1-7.8-7.8l9-9a3.9 3.9 0 0 1 5.5 5.5l-9 9a2.12 2.12 0 0 1-3-3l8.3-8.3')),
    FolderOpen: panel('folder',form(folder)+detail('M2.5 10h19')),
    Folder: panel('folder',form(folder)+detail('M2.5 10h19')),
    Pencil: panel('pencil',form('m3.1 21 1.3-5.8L16.2 3.4q1.8-1.8 3.6 0l.8.8q1.8 1.8 0 3.6L8.8 19.6Z')+
      detail('m13.9 5.8 4.4 4.4M4.5 15.2l4.3 4.3')),
    Mail: panel('mail',form('M5.6 4.5h12.8q3 0 3 3v9q0 3-3 3H5.6q-3 0-3-3v-9q0-3 3-3Z')+
      detail('m3.6 6.6 7.1 5.5a2.1 2.1 0 0 0 2.6 0l7.1-5.5')),
    MessagesSquare: panel('chat',solid('M9 3C4.8 3 1.4 5.9 1.4 9.6a6.1 6.1 0 0 0 2.5 4.8l-.6 3.1 3.4-1.7 1.9.3C7.7 11.2 12 8 16.5 8 15.6 5.1 12.7 3 9 3Z')+
      solid('M16 9.7c3.8 0 6.7 2.5 6.7 5.5a5.2 5.2 0 0 1-2.2 4.1l.6 2.6-3-1.4-2.1.3c-3.7 0-6.6-2.5-6.6-5.6s2.9-5.5 6.6-5.5Z')+
      '<path d="M6.5 8.9h.1M11.2 8.9h.1M14 14.7h.1M18 14.7h.1" stroke="#fff" stroke-width="2.1"/>'),
    Globe: panel('web','<circle class="sj-form" cx="12" cy="12" r="9.5"/>'+
      path('M2.9 12h18.2M12 2.5c-2.6 2.8-3.8 6-3.8 9.5s1.2 6.7 3.8 9.5c2.6-2.8 3.8-6 3.8-9.5S14.6 5.3 12 2.5Z')),
    Image: panel('image',form(square)+dot(8.5,8.7,1.7)+
      detail('m4.5 18.3 4.2-4.4q1-1 2 0l1.9 2 3.7-4q1-1 2 0l2.8 3.2')),
    Files: panel('document',form('M7 2.5h7.2L20 8.3V18q0 3.5-3.5 3.5H7q-3.2 0-3.2-3.2V5.7Q3.8 2.5 7 2.5Z')+
      detail('M13.4 3.3v3.9q0 1.5 1.5 1.5h4.2M8 12.5h7.5M8 16.4h5.2')),
    Link2: panel('link',path('m13.6 6.4 1.2-1.2a4.75 4.75 0 0 1 6.7 6.7l-3 3a4.75 4.75 0 0 1-6.7 0M10.4 17.6l-1.2 1.2a4.75 4.75 0 0 1-6.7-6.7l3-3a4.75 4.75 0 0 1 6.7 0')),
    CalendarDays: panel('calendar',form('M5.8 5h12.4q3 0 3 3v10q0 3-3 3H5.8q-3 0-3-3V8q0-3 3-3Z')+
      path('M7.8 2.7v4.6m8.4-4.6v4.6M3 10.4h18')+dot(8,15,1)+dot(12,15,1)+dot(16,15,1)),
    CircleCheck: panel('done','<circle class="sj-form" cx="12" cy="12" r="9.25"/>'+detail('m7.7 12.1 3 3.2 5.8-6.2')),
    SquareCheckBig: panel('task',form(square)+detail('m7.4 12.2 3.1 3.1 6.2-6.7')),
    PanelsTopLeft: panel('panels',form('M6 3.5h12q3 0 3 3v11q0 3-3 3H6q-3 0-3-3v-11q0-3 3-3Z')+
      path('M3.5 8.5h17M9 9v11')),
    NotebookPen: panel('journal',form('M7 3h9q3 0 3 3v12q0 3-3 3H7q-2 0-2-2V5q0-2 2-2Z')+
      path('M3 7h4m-4 5h4m-4 5h4m4-10h4m-4 4h3')),
    ScanLine: panel('scan',path('M8 3H5q-2 0-2 2v3m13-5h3q2 0 2 2v3M3 16v3q0 2 2 2h3m8 0h3q2 0 2-2v-3')+
      form('M7 8.5h10v7H7Z'))
  });
  // These buttons were drawn by the original template before Qt injected us.
  for(const [selector,name] of [['#find','Search'],['#pin','Ellipsis'],['#hide','Minus'],
    ['#quick button','ArrowUp'],['#search button','X']]){
    const target=document.querySelector(selector);
    if(target) target.innerHTML=ic(name,18);
  }
})();
