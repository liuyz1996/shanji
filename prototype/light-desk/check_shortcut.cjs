// Offline Edge gesture tests. Only the built-in feed, document and simulated
// clipboard are touched. Native menus are checked via the DOM cancellation flag.
const assert=require('node:assert/strict');
const run=require('./check_browser.cjs');

async function exercise({page,l,is,click,at,rect,sleep,esc}){
  const file='.source-row[data-source=pdf]';
  const icon=file+' .src-grip';
  const title=file+' .src-heading b';
  const filename=(await l(title).textContent()).trim();
  const excerpt=l('#previewPane .light-excerpt p');
  const field=l('#capturePick input');
  const remaining=await l('#remaining').textContent();
  assert.ok(await is('#manager.light-library'),'Open the full manager first');

  // Observe trusted context-menu events after dispatch, including cancellation
  // by listeners that execute later. Never cancel events from this test.
  const menu=await page.evaluateHandle(()=>{
    const pending=[];
    const observe=e=>{if(e.isTrusted)pending.push(e)};
    window.addEventListener('contextmenu',observe,{capture:true,passive:true});
    return {
      read:()=>pending.splice(0).map(e=>e.defaultPrevented),
      close:()=>window.removeEventListener('contextmenu',observe,true)
    };
  });
  async function gesture(point,modifier,button='right'){
    await menu.evaluate(probe=>probe.read());
    if(modifier)await page.keyboard.down(modifier);
    try{await page.mouse.click(point.x,point.y,{button})}
    finally{if(modifier)await page.keyboard.up(modifier)}
    await sleep(70);
    return menu.evaluate(probe=>probe.read());
  }
  async function idle(point,modifier,button='right'){
    const flags=await gesture(point,modifier,button);
    const label=(modifier||'unmodified')+' '+button;
    assert.equal(await is('#drop'),false,label+' unexpectedly captured a source');
    if(button==='right'){
      assert.ok(flags.length>0,label+' did not produce a native contextmenu event');
      assert.ok(flags.every(flag=>!flag),label+' lost its ordinary context menu');
    }
  }
  async function capture(point,modifier,text){
    const flags=await gesture(point,modifier);
    await field.waitFor();
    // Chromium may omit contextmenu after a cancelled pointerdown. If it does
    // send the event, the matching native menu must have been suppressed.
    assert.ok(flags.every(Boolean),modifier+' right click leaked a context menu');
    assert.equal(await excerpt.textContent(),text);
    assert.equal(await field.evaluate(n=>n===document.activeElement),true);
  }
  async function cancel(){
    await esc();await l('#drop').waitFor({state:'hidden'});
  }
  async function setKey(key){
    await l('#manager .side-menu[data-act=preferences]').click();
    await l('#new-key').selectOption(key);
    assert.equal(await l('#new-key').inputValue(),key);
    await esc();await l('#sheet').waitFor({state:'hidden'});
  }
  async function rowBlank(){
    // The hit must be on the article itself, not on its text, art or button.
    return l(file).evaluate(row=>{
      const b=row.getBoundingClientRect();
      for(const dy of [4,b.height-4,b.height/2]){
        for(let dx=7;dx<b.width-7;dx+=4){
          const x=b.x+dx,y=b.y+dy;
          if(document.elementFromPoint(x,y)===row)return {x,y};
        }
      }
      throw Error('No directly hittable file-row padding');
    });
  }
  async function verifyKey(key,previous){
    await setKey(key);
    const point=await at(title);
    await idle(point,previous);
    await idle(point,key,'left');
    await capture(point,key,filename);
    await cancel();
    await idle(point,null);
  }

  try{
    await l(file).scrollIntoViewIfNeeded();
    await idle(await at(icon),null);
    await idle(await at(icon),'Alt','left');
    for(const point of [await at(icon),await at(title),await rowBlank()]){
      await capture(point,'Alt',filename);
      assert.ok(await is('#folderQuery'));
      assert.match(await l('#previewPane').innerText(),/仅关联原件/);
      await cancel();
      // Repeat the ordinary action at the exact same coordinates.
      await idle(point,null);
    }
    console.log('File icon, title, padding, native menu and modified left click passed');

    const message=l('.source-row[data-source=message] .sample-text');
    await message.scrollIntoViewIfNeeded();
    const selected=await message.evaluate(el=>{
      const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
      let node;
      while((node=walker.nextNode())){
        const start=node.data.indexOf('12V');
        if(start<0)continue;
        const range=document.createRange();
        range.setStart(node,start);range.setEnd(node,start+3);
        const selection=getSelection();
        selection.removeAllRanges();selection.addRange(range);
        const b=range.getBoundingClientRect();
        return {x:b.x+b.width/2,y:b.y+b.height/2};
      }
      throw Error('Missing 12V fixture');
    });
    await capture(selected,'Alt','12V');
    await cancel();

    await click('#scenes [data-act=manager-mini]');
    await l('#draft').waitFor();await sleep(280);
    const draft=l('#draft'),sample='青禾照明方案仍在编辑';
    await draft.fill(sample);await draft.evaluate(n=>n.setSelectionRange(2,6));
    const b=await rect('#draft');
    await capture({x:b.x+64,y:b.y+13},'Alt','照明方案');
    await cancel();
    assert.deepEqual(await draft.evaluate(n=>[n===document.activeElement,n.value,n.selectionStart,n.selectionEnd]),
      [true,sample,2,6]);
    console.log('WeChat excerpt, exact document range and restored caret passed');

    await click('#scenes [data-act=manager-big]');await sleep(290);
    await verifyKey('F8','Alt');
    await verifyKey('Control','F8');
    await idle(await at(title),'Alt');
    await verifyKey('Alt','Control');
    console.log('F8, Ctrl, reverted Alt and retired shortcut bindings passed');

    await click('.feed-tools [data-act=pretendShot]');
    assert.equal(await is('#drop'),false);
    await capture(await at(icon),'Alt',filename);
    await page.keyboard.press('Alt');await page.keyboard.press('Alt');
    assert.equal(await excerpt.textContent(),filename);
    assert.ok(await is('#folderQuery'));
    assert.equal(await is('#previewPane .polaroid'),false);
    await cancel();
    await page.keyboard.press('Alt');await sleep(90);
    assert.equal(await is('#drop'),false,'Modified click counted as a clipboard tap');

    // A fresh pair, separated from prior input, must still work.
    await sleep(420);
    await page.keyboard.press('Alt');await sleep(70);await page.keyboard.press('Alt');
    await l('#previewPane .polaroid img').waitFor();await cancel();
    assert.equal(await l('#remaining').textContent(),remaining);
    console.log('Pointer shortcut and deliberate clipboard double tap remained independent');
  }finally{
    await menu.evaluate(probe=>probe.close());await menu.dispose();
  }
}

run(exercise).catch(error=>{console.error(error);process.exitCode=1});
