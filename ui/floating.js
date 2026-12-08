// A stable origin keeps the title bar stationary when lists and dialogs change height.
window.mountFloating = function(host, panel) {
  const css = document.createElement('style');
  css.textContent = `
    #shelf {left:240px!important;top:26px!important;transform:none!important}
    body:not(.importing) #shelf {width:var(--panel-w,356px)!important;height:var(--panel-h,572px)!important}
    body.importing #shelf {width:372px!important;height:436px!important}
    #popup {box-sizing:border-box;overflow:auto;scrollbar-width:thin}
    #popup .finder .ffoot {flex-wrap:wrap}
    #shelf button:active,#popup button:active,#toast button:active,#drop button:hover,#drop button.over {transform:none!important}
    #shelf nav {display:grid;grid-template-columns:repeat(4,minmax(0,1fr))}
    #shelf nav button {min-width:0;white-space:nowrap}
    #shelf #list {overscroll-behavior:contain;overflow-anchor:none}
    #shelf header .ic {flex:none}
    #shelf #bar {flex:0 1 auto;min-width:0}
    #shelf header .sp {min-width:12px}
    #shelf #windowPin[aria-pressed=true] {background:#e6efff;color:#236ee7}
    #toast {bottom:auto;white-space:normal;overflow-wrap:anywhere;max-width:328px;
      transform:translate(-50%,-100%);width:max-content}
    .resize-grip {position:absolute;z-index:10;touch-action:none;user-select:none}
    body.importing .resize-grip {display:none}
    #shelf .resize-grip[data-edge=se]::after {content:"";position:absolute;right:7px;bottom:7px;
      width:10px;height:10px;background:repeating-linear-gradient(135deg,transparent 0 2px,#98a3b7 2px 3px);
      clip-path:polygon(100% 0,100% 100%,0 100%)}
  `;
  document.head.append(css);
  const pin = document.createElement('button');
  pin.className = 'ic'; pin.id = 'windowPin'; pin.innerHTML = ic('Pin',17);
  document.querySelector('#pin').before(pin);
  function paint(value) {
    pin.setAttribute('aria-pressed', String(value));
    pin.title = value ? '取消固定，贴边时自动隐藏' : '固定在最前并保持展开';
    pin.setAttribute('aria-label',pin.title);
  }
  function size(w,h) {
    if (w > 0 && h > 0) {
      panel.style.setProperty('--panel-w',w+'px');
      panel.style.setProperty('--panel-h',h+'px');
    } else {
      panel.style.removeProperty('--panel-w');
      panel.style.removeProperty('--panel-h');
    }
  }
  const config = window.sjWindowConfig;
  size(config.width,config.height); paint(config.pinned);
  pin.onclick = () => {
    const value = pin.getAttribute('aria-pressed') !== 'true';
    paint(value); host.pinPanel(value);
  };
  autoHide = false;
  shelf.onmouseleave = null;
  const reset = document.querySelector('#resetpos');
  document.querySelector('#autohide').hidden = true;
  reset.hidden = false; reset.textContent = '恢复默认大小与位置';
  reset.onclick = () => { menu.hidden = true; size(0,0); host.resetPanel(); };
  let dragging = false;
  function gesture(el, edge) {
    el.onpointerdown = e => {
      if (e.button || quickActive || e.target.closest('button,input,select')) return;
      const x=e.screenX, y=e.screenY, w=panel.offsetWidth, h=panel.offsetHeight;
      const minW=336, minH=320, maxW=Math.max(minW,Math.min(860,screen.availWidth-28));
      const maxH=Math.max(minH,Math.min(764,screen.availHeight-32));
      el.setPointerCapture(e.pointerId);
      e.preventDefault();
      el.onpointermove = f => {
        const dx=f.screenX-x, dy=f.screenY-y;
        if (!dragging && Math.hypot(dx,dy)<4) return;
        if (!dragging) { dragging=true; menu.hidden=true; host.beginDrag(edge); }
        if (!edge) { host.movePanel(dx,dy); return; }
        const width=Math.min(maxW,Math.max(minW,w+(edge.includes('w')?-dx:edge.includes('e')?dx:0)));
        const height=Math.min(maxH,Math.max(minH,h+(edge.includes('n')?-dy:edge.includes('s')?dy:0)));
        size(width,height);
      };
      el.onlostpointercapture = () => {
        el.onpointermove = null;
        if (dragging) host.endDrag(panel.offsetWidth,panel.offsetHeight);
        dragging=false;
      };
    };
  }
  gesture(panel.querySelector('header'),'');
  for(const edge of ['n','s','e','w','nw','ne','se','sw']) {
    const grip=document.createElement('div');
    grip.className='resize-grip'; grip.dataset.edge=edge;
    const corner=edge.length===2;
    Object.assign(grip.style,{cursor:edge+'-resize',
      width:corner?'23px':/[we]/.test(edge)?'6px':'calc(100% - 46px)',
      height:corner?'23px':/[ns]/.test(edge)?'6px':'calc(100% - 46px)',
      [edge.includes('e')?'right':'left']:/[we]/.test(edge)?'0':'23px',
      [edge.includes('s')?'bottom':'top']:/[ns]/.test(edge)?'0':'23px'});
    panel.append(grip); gesture(grip,edge);
  }
  // A shortcut ends the temporary picker only. Keep the same main panel alive.
  const hidePanel = close;
  close = () => {
    if (!quickActive) return hidePanel();
    endQuick(); stop(); menu.hidden=true; popup.hidden=true;
    document.activeElement.blur(); open();
  };
  return function measure() {
    const rect=panel.getBoundingClientRect();
    const toast=document.querySelector('#toast');
    toast.style.left=rect.x+rect.width/2+'px';
    toast.style.top=rect.bottom-66+'px';
    if (!popup.hidden) {
      popup.style.width=Math.min(408,rect.width-12)+'px';
      popup.style.maxHeight=(rect.height-12)+'px';
      popup.style.left=rect.x+rect.width/2+'px';
      popup.style.top=rect.y+rect.height/2+'px';
    }
    return !popup.hidden || !drop.hidden || !menu.hidden || !toast.hidden ||
      Boolean(panel.querySelector('input:focus,textarea:focus,select:focus'));
  };
};
