// Page-local only. Keep the source selection intact until the import sheet
// has copied the highlighted range. Do not consume an ordinary context menu.
let acceptedRightPress=null;
function receivePointer(event){
  acceptedRightPress=null;
  const held=trigger.pointer(event.button,performance.now());
  const key=state.key;
  const keys={Alt:event.altKey,Control:event.ctrlKey,Shift:event.shiftKey,Meta:event.metaKey};
  const mods=Object.keys(keys).filter(name=>keys[name]);
  const matched=mods.length?mods.length===1&&mods[0]===key:held&&!['Alt','Control','Shift'].includes(key);
  if(!matched||event.getModifierState?.('AltGraph')||capture||modal||playing||reviewing()||
     !$('#loupe').hidden||carrying||dragging)return false;
  const hit=event.target.closest('#samples .source-row[data-source],#draft[data-source]');
  if(!hit)return false;
  // A modified primary click is not a capture request. Keep mouse selection
  // native while suppressing only the same press's synthetic click.
  if(event.button===0){blockClick=true;return false}
  if(event.button!==2||event.pointerType==='touch')return false;
  const now=performance.now();
  acceptedRightPress={x:event.clientX,y:event.clientY,time:now};
  originHint={...viewPoint(event),time:now};
  const selected=$('.pointed-source');
  if(selected&&selected!==hit)selected.classList.remove('pointed-source');
  event.preventDefault();
  event.stopImmediatePropagation();
  fromSource(hit.dataset.source,hit);
  return true;
}
function hookCaptureGesture(){
  window.addEventListener('contextmenu',event=>{
    const press=acceptedRightPress;
    acceptedRightPress=null;
    if(!press||event.button!==2||performance.now()-press.time>1600)return;
    if(Math.abs(event.clientX-press.x)<=6&&Math.abs(event.clientY-press.y)<=6)event.preventDefault();
  },true);
  const clear=()=>{acceptedRightPress=null};
  window.addEventListener('pointercancel',clear,true);
  window.addEventListener('blur',clear);
}
function selectSourceRow(row){
  for(const old of $$('#samples .source-row.pointed-source'))old.classList.remove('pointed-source');
  row.classList.add('pointed-source');
}
