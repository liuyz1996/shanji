// The small manager must remain directly usable without a hover or extra click.
const assert=require('node:assert/strict');
const run=require('./check_browser.cjs');

async function work({page,l,at,drag,esc,sleep,park,rect,is}){
  const home=page.url().split('#')[0];
  const loadHome=async()=>{
    await page.goto('about:blank');await page.goto(home);
    await l('#manager.light-island #quick').waitFor();await sleep(340);
  };
  await loadHome();
  const hit=async sel=>{await l(sel).click();await sleep(190)};
  const file='.source-row[data-source=pdf]',ipt=l('#find');
  const reset=async()=>{await esc();await sleep(250)};
  const launch=async()=>{await page.keyboard.down('Alt');await l(file+' .src-grip').click({button:'right'});await page.keyboard.up('Alt');await l('#folderQuery').waitFor()};
  const selected=()=>ipt.evaluate(n=>[document.activeElement===n,n.selectionStart,n.selectionEnd,n.value]);
  await hit(file+' .src-grip');assert.ok(await is(file+'.pointed-source'));assert.equal(await is('#drop'),false);
  await hit('#scenes [data-act=manager-quick]');assert.match(await l('#previewPane').innerText(),/原理图.pdf/);await reset();
  await hit(file+' .src-heading');await hit('.orb-receive');assert.match(await l('#previewPane').innerText(),/原理图.pdf/);await reset();
  await l('#quick').fill('窗口草稿，继续编辑');
  await ipt.fill('BOM');await ipt.evaluate(n=>n.setSelectionRange(1,3));const before=await selected();
  await launch();await reset();assert.deepEqual(await selected(),before);
  await launch();await l('#folderQuery').fill('宏达商务');await l('#folderQuery').press('Enter');await sleep(215);
  assert.deepEqual(await selected(),before);
  await hit('.island-core [data-act=manager-big]');await sleep(180);assert.deepEqual(await selected(),before);
  await hit('.window-bar [data-act=min]');await sleep(180);assert.deepEqual(await selected(),before);assert.equal(await l('#quick').inputValue(),'窗口草稿，继续编辑');
  await reset();
  const handle=await at('.window-handle'),target={x:362,y:handle.y};await drag(handle,target);await park();const left=await rect('#manager');
  await hit('.island-core [data-act=min]');await sleep(240);
  assert.ok((await rect('.etag')).x<100);
  await hit('.etag[data-id="6"]');await park();assert.deepEqual(await rect('#manager'),left);
  console.log('Picked source, search selection, draft and left edge restoration passed.');
  await loadHome();

  const sizes=[[1920,1080],[1440,900],[1366,768],[1280,720],[1152,720],[1024,768],[900,700],[768,600],[760,600],[680,680],[390,844],[360,660],[320,600],[320,510]];
  const errors=[];
  for(const preset of ['comfort','large','standard']){
    await page.setViewportSize({width:1440,height:900});await sleep(220);
    await l('.island-core [data-act=menu]').click();await l('#sheet [data-act=preferences]').click();await l('#sheet [data-id='+preset+']').click();
    await esc();await park();
    for(const [width,height] of sizes){
      await page.setViewportSize({width,height});
      await page.waitForFunction(()=>{const stage=document.querySelector('#stage');return innerWidth<760?
         stage.classList.contains('stacked-desk')&&parseFloat(stage.style.getPropertyValue('--desk-side'))===Math.min(innerWidth-20,620):!stage.classList.contains('stacked-desk')});
      await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(true)))));
      const report=await page.evaluate(()=>{
        const b=e=>e.getBoundingClientRect(),$=q=>document.querySelector(q);
        const outside=(r,c)=>r.left<c.left-.5||r.top<c.top-.5||r.right>c.right+.5||r.bottom>c.bottom+.5;
        const bad=[],box=b($('#manager')),stage=b($('#stage'));
        const overlap=(r,c)=>Math.min(r.right,c.right)>Math.max(r.left,c.left)+1&&Math.min(r.bottom,c.bottom)>Math.max(r.top,c.top)+1;
        if(outside(box,stage))bad.push('outside');
        if(overlap(box,b($('#sourceApp')))||overlap(box,b($('#draftPage'))))bad.push('overlap');
        const list=b($('#library'));if(list.height<55)bad.push('short list '+list.height);
        for(const n of document.querySelectorAll('.island-core button,.category button,.island-head .source-choose,#quick,#compose button,.orb-receive,#find,.size-grip,.window-handle')){
          if(!n.offsetWidth)continue;
          const r=b(n),under=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
          if(outside(r,box)||!n.contains(under))bad.push([n.id||n.dataset.act||n.className,under?.id||under?.className]);
          if(n.tagName==='BUTTON'&&n.scrollWidth>n.clientWidth+2)bad.push('clipped: '+n.innerText);
        }
        for(const n of document.querySelectorAll('#islandToggle b,#islandToggle small,.category button span,.source-choose span')){
          if(n.offsetWidth&&n.scrollWidth>n.clientWidth+1)bad.push([n.innerText,n.scrollWidth,n.clientWidth]);
        }
        return bad;
      });
      if(report.length)errors.push([preset,width,height,report]);
    }
  }
  assert.deepEqual(errors,[]);
  console.log('The floating window stayed reachable in 42 combinations of screen and type size.');
}
run(work).catch(e=>{console.error(e);process.exitCode=1});
