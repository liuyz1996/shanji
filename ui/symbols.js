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
  const square = 'M8.2 2.8h7.6c3.5 0 5.4 1.9 5.4 5.4v7.6c0 3.5-1.9 5.4-5.4 5.4H8.2c-3.5 0-5.4-1.9-5.4-5.4V8.2c0-3.5 1.9-5.4 5.4-5.4Z';
  // These fifteen actions follow the same 03.1 artwork at all UI sizes.
  function actionGlyphs() {
    return {
      Library: panel('library',
        '<path class="tint" d="M3 6H18V12H3Z" stroke="none" fill="currentColor" opacity=".2"/>'+
        path('M3 12V6.8Q3 4 5.6 4H9L11.2 6.5H18Q21 6.5 21 9.5V12')+
        form('M2.2 12.3Q2 10 4.3 10H19.7Q22 10 21.8 12.3L21 18Q20.7 20.6 18 20.6H6Q3.3 20.6 3 18Z')+
        detail('M9.5 14h5')),
      Task: panel('task',
        form('M9 4H7Q4 4 4 7V18Q4 21 7 21H17Q20 21 20 18V7Q20 4 17 4H15')+
        path('M10.5 2.3H13.5Q15 2.3 15 4V6H9V4Q9 2.3 10.5 2.3Z')+
        detail('M8.2 13l2.5 2.6 5.1-5.5')),
      Star: panel('star',
        form('M10.7 3.4Q12 1.2 13.3 3.4L15.6 7.8 20.6 8.6Q23 9 21.1 11L17.6 14.6 18.4 19.4Q18.8 22 16.5 20.8L12 18.6 7.5 20.8Q5.2 22 5.6 19.4L6.4 14.6 2.9 11Q1 9 3.4 8.6L8.4 7.8Z')+
        '<path class="tint" d="M12 4L12 17L7 19L8 14L4 10L10 9Z" stroke="none" fill="currentColor" opacity=".2"/>'),
      History: panel('history',
        form('M5 6A9.2 9.2 0 1 1 3.2 14')+
        path('M3 3.7V8H7.4')+
        detail('M12.3 7.4V12L15.4 14.1')),
      CaptureIn: panel('collect',
        path('M4.4 9L2.5 14V18Q2.5 20.5 5.1 20.5H18.9Q21.5 20.5 21.5 18V14L19.6 9M3 14H8L9.3 16H14.7L16 14H21')+
        '<path class="downpart" d="M12 2.5V12M8 8L12 12 16 8"/>'),
      OpenManager: panel('open',
        form('M5.5 4H18.5Q21 4 21 6.5V17.5Q21 20 18.5 20H5.5Q3 20 3 17.5V6.5Q3 4 5.5 4Z')+
        path('M9.3 4V20M13 9H17.5M13 13H16')+
        '<path class="tint" d="M4 5H9V19H4Z" stroke="none" fill="currentColor" opacity=".2"/>'),
      Pin: panel('pin',
        '<g transform="rotate(32 12 12)">'+
        form('M7 3.4H17L16 10.8Q19.3 12.8 19 15H5Q4.7 12.8 8 10.8Z')+
        '<path d="M12 15V21" stroke-width="2.25"/>'+
        path('M6 3.4H18')+
        '</g>'),
      Search: panel('search',
        '<circle class="sj-form" cx="10.3" cy="10.3" r="7.15"/>'+
        '<path d="M15.7 15.7L21 21" stroke-width="2.25"/>'),
      Sliders: panel('filter',
        path('M3 6H21M6.5 12H17.5M10 18H14')),
      Folder: panel('folder',
        form('M2.2 7c0-2.2 1.1-3.3 3.3-3.3h3.2c1.2 0 1.7.25 2.5 1.1l1.1 1.3h6.2c2.2 0 3.3 1.1 3.3 3.3V17c0 2.2-1.1 3.3-3.3 3.3h-13c-2.2 0-3.3-1.1-3.3-3.3Z')+
        path('M3 9.2H21')+
        '<path class="tint" d="M4 10H20V17H4Z" stroke="none" fill="currentColor" opacity=".2"/>'),
      ArrowUp: panel('send',
        solid('M2.5 10 20 2.8Q22 2 21.4 4L15.9 21Q15.2 22.4 14.2 21L10.6 14.2 17.8 6.8 9 12.5 2.6 11.8Q.8 11.5 2.5 10')),
      Paperclip: panel('attachment',
        path('M19.8 11L11.6 19.2C6.2 24.6-1.1 17.5 4.3 12L13.2 3.1C17-0.7 22.8 4.5 18.6 8.7L10 17.3C8.2 19 5.7 16.7 7.5 14.8L15 7.3')),
      AllProjects: panel('grid',
        '<rect class="sj-form" x="3" y="3" width="7.3" height="7.3" rx="2.1"/>'+
        '<rect class="sj-form" x="3" y="13.7" width="7.3" height="7.3" rx="2.1"/>'+
        '<rect class="sj-form" x="13.7" y="3" width="7.3" height="7.3" rx="2.1"/>'+
        '<rect class="sj-form" x="13.7" y="13.7" width="7.3" height="7.3" rx="2.1"/>'),
      Plus: panel('plus',
        '<path d="M12 4.7V19.3M4.7 12H19.3" stroke-width="2.25"/>'),
      Ellipsis: panel('more',
        '<circle cx="4.8" cy="12" r="1.95" fill="currentColor" stroke="none"/>'+
        '<circle cx="12" cy="12" r="1.95" fill="currentColor" stroke="none"/>'+
        '<circle cx="19.2" cy="12" r="1.95" fill="currentColor" stroke="none"/>'),
    };
  }
  Object.assign(icons, actionGlyphs(), {
    Inbox: panel('inbox',form('M5.4 5.4C5.9 4.3 6.6 4 7.8 4h8.4c1.2 0 1.9.3 2.4 1.4l3 7.1v4.7q0 3-3 3H5.4q-3 0-3-3v-4.7Z')+
      detail('M2.9 12.6H8c.4 2 1.8 3 4 3s3.6-1 4-3h5.1')),
    Mini: panel('mini',path('M4 5h16v14H4z')+form('M11 10h7v7h-7Z')),
    PanelLeftClose: panel('eye',path('M1.8 12C4.7 6.9 8.1 4.8 12 4.8S19.3 6.9 22.2 12C19.3 17.1 15.9 19.2 12 19.2S4.7 17.1 1.8 12Z')+dot(12,12,3.3)),
    Minus: panel('minus',path('M4.5 12h15')),
    Check: panel('check',path('m4.5 12.5 5 5 10-11')),
    X: panel('close',path('m5.8 5.8 12.4 12.4M18.2 5.8 5.8 18.2')),
    ChevronDown: panel('chevron',path('m5.7 9 6.3 6.2L18.3 9')),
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
  icons.FolderOpen=icons.Folder;
  window.sjMark=()=>'<img class="sj-mark" src="shanji.svg" alt="" draggable="false">';
  // These buttons were drawn by the original template before Qt injected us.
  for(const [selector,name] of [['#find','Search'],['#pin','Ellipsis'],['#hide','Minus'],
    ['#quick button','ArrowUp'],['#search button','X']]){
    const target=document.querySelector(selector);
    if(target) target.innerHTML=ic(name,18);
  }
})();
