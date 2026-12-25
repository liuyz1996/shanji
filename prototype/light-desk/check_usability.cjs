// Extended usability checks. The base runner provides an offline Edge page.
const run=require('./check_browser.cjs');
const assert=require('node:assert/strict');
const path=require('node:path');
const {pathToFileURL}=require('node:url');

async function exercises(tools){
  const {page,click,move,drag,at,open,rect,is,l,park,restart,snap,esc,tile,command,sleep}=tools;
  // No default customer, update and roll back a complete intake.
  {
    const q=l('#capturePick input'),dataRow=k=>'.source-row[data-source="'+k+'"]';
    const take=async k=>{await click(dataRow(k)+' .take-source');await q.waitFor();await sleep(90)};
    const route=async (text,k='Enter')=>{await q.fill(text);await q.press(k);await sleep(170)};
    const toast=()=>l('#toast').innerText();
    const seq=()=>l('#remaining').innerText();
    const undo=()=>click('#toast [data-act=undo]');
    const fix=()=>click('#toast [data-act=reroute]');
    const oldIds=await page.locator('#library [data-record]').count();
    await take('message');await q.press('Enter');assert.ok(await is('#drop'));
    await route('hdsw');assert.ok(await is('#drop'));
    await sleep(130);await snap('ambiguous');
    await q.press('ArrowDown');await q.press('ArrowDown');await q.press('Enter');await sleep(120);
    assert.match(await toast(),/恒大.*商务/);assert.equal(await seq(),'11');
    await fix();await q.waitFor();assert.match(await l('#previewPane').innerText(),/改归属/);
    await snap('correcting');
    await route('宏达门禁');
    assert.match(await toast(),/宏达.*门禁/);
    assert.equal(await page.locator('#library [data-record]').count(),oldIds+1);
    assert.equal(await seq(),'11');assert.ok(await is(tile(30)));
    await undo();await sleep(150);assert.equal(await seq(),'11');
    assert.match(await toast(),/恒大.*商务/);assert.equal(await is(tile(30)),false);
    await undo();assert.equal(await seq(),'12');
    console.log('Empty Enter, initials, explicit arrow choice and intake correction round trip OK');
    await click('#multi');await click(dataRow('mail'));await click(dataRow('pdf'));
    await click('#takeMany');await q.waitFor();await route('宏达商务');
    await fix();await q.waitFor();
    await click('[data-purpose=todo]');await route('宏达门禁');
    assert.match(await toast(),/2 条待办/);assert.equal(await seq(),'10');
    assert.equal(await l('.category [data-id=todo] small').innerText(),'5');
    await undo();await sleep(120);
    assert.equal(await l('.category [data-id=todo] small').innerText(),'3');
    await undo();assert.equal(await seq(),'12');
    await take('mail');await route('宏达门禁');await fix();await q.waitFor();await esc();
    assert.match(await toast(),/宏达.*保留原归属/);assert.equal(await seq(),'11');
    await undo();assert.equal(await seq(),'12');
    console.log('2-item correction, undo and cancel preserved counts.');
    await click('.all-projects');await l('#projectPicker .pick-overview').click();await sleep(220);
    await click('.category button[data-id=todo]');await click('.task-group [data-act=new-task]');await sleep(180);
    assert.equal(await l('#taskProject').inputValue(),'-2');
    await l('#taskTitle').fill('先核对客户合同');await click('#newTask .blue-btn');await sleep(170);
    assert.match(await l('#library').innerText(),/先核对客户合同/);
    assert.match(await l('#toast').innerText(),/未分类/);
    console.log('Overview did not send task to the first client.');
  }
  await restart();
  // Distinguish hierarchies after two customers share a short name.
  {
   const q=l('#capturePick input'),go=async(k)=>{await click('.source-row[data-source="'+k+'"] .take-source');await q.waitFor();await sleep(125)};
   const confirm=async path=>{await q.fill(path);await q.press('Enter');await sleep(200)};
   const toast=()=>l('#toast').innerText(),count=()=>l('#remaining').innerText();
   const adjust=async path=>{await click('#toast [data-act=reroute]');await q.waitFor();await confirm(path)};
   const undo=async()=>{await click('#toast [data-act=undo]');await sleep(125)};
   await go('message');await confirm('宏达商务');await adjust('恒大商务');await adjust('青禾商务');
   assert.match(await toast(),/青禾.*商务/);
   await click('#play');await sleep(340);await esc();await sleep(180);
   assert.match(await toast(),/青禾.*商务/);
   await undo();assert.match(await toast(),/恒大.*商务/);assert.equal(await count(),'11');
   await undo();assert.match(await toast(),/宏达.*商务/);assert.equal(await count(),'11');
   await undo();assert.equal(await count(),'12');
   console.log('Two corrections, demo interrupt and three precise undo steps OK');
   await go('message');await confirm('宏达电子 / 商务');
   assert.match(await toast(),/宏达电子.*商务/);
   await go('mail');await confirm('宏达 / 商务');
   assert.ok(await is('#drop'));assert.equal(await l('.all-projects small').innerText(),'52');
   console.log('customer name choices',await l('#capturePick .pick-results').innerText());
   await snap('conflict');
   await esc();
   await go('mail');await confirm('宏达科技 / 商务 / 测试单');
   await click('#toast [data-act=view-saved]');await sleep(190);
   assert.match(await l('.project-name').innerText(),/宏达科技/);
   assert.match(await l('.file-tab.chosen').innerText(),/宏达科技/);
   await click('.tools [data-act=min]');await sleep(350);
   assert.match(await l('#islandToggle').innerText(),/宏达科技/);
   await click('#scenes [data-act=manager-big]');await sleep(320);
   await go('lock');await confirm('恒大电子 / 商务 / 测试单');
   await click('#toast [data-act=view-saved]');await sleep(200);
   assert.match(await l('.project-name').innerText(),/恒大电子/);
   await go('bom');await q.fill('测试单');await sleep(190);
   const names=await l('#capturePick').innerText();console.log('deep names',names);
   assert.match(names,/宏达科技/);assert.match(names,/恒大/);
   await snap('deep');
   await esc();
   await go('shot');const y=(await rect('#capturePick input')).y;
   await click('#capturePick .pick-all');await sleep(250);
   assert.ok(Math.abs((await rect('#capturePick input')).y-y)<1,'All projects shifted the input');
   await snap('allOpen');
   assert.equal(await page.locator('#capturePick .pick-row').count(),54);
   assert.ok((await rect('#capturePick .pick-results')).height>150);
   await q.fill('宏达门禁');await sleep(180);assert.ok(Math.abs((await rect('#capturePick input')).y-y)<1);
   console.log('Same-client aliases resolved with no customer duplication and deep routes labeled.');
  }
  await restart();
  // Locating an old annotation must never create a fresh copy.
  {
   const q=l('#capturePick input');
   await click('.source-row[data-source=message] .take-source');
   await q.fill('宏达门禁');await q.press('Enter');await sleep(120);
   assert.equal(await page.locator('#library .reading-row').count(),8);
   await click('#toast [data-act=reroute]');await q.fill('宏达商务');await sleep(200);
   const area=await rect('.pick-results');
   await click('#annotate');await sleep(130);await drag({x:area.x+8,y:area.y+4},{x:area.x+185,y:area.y+55});
   await l('.fr-dialog textarea').fill('回到改归属时不要重收');
   await l('.fr-dialog button[type=submit]').click();await sleep(180);
   await click('#notes');await l('.fr-jump').waitFor();
   const [artifact]=await Promise.all([page.waitForEvent('download'),l('.fr-html').click()]);
   await click('.fr-jump');await sleep(500);
   assert.match(await l('#previewPane').innerText(),/改归属/);
   assert.equal(await q.inputValue(),'宏达商务');
   await q.press('Enter');await sleep(300);
   assert.equal(await page.locator('#library .reading-row').count(),7);
   assert.equal(await l('#remaining').innerText(),'11');
   await click('#toast [data-act=view-saved]');await sleep(200);
   assert.equal(await page.locator('#library .reading-row').count(),3);
   const dir=await require('node:fs/promises').mkdtemp(path.join(require('node:os').tmpdir(),'review-'));
   const copy=path.join(dir,'sample.html');await artifact.saveAs(copy);
   await page.goto(pathToFileURL(copy).href);await l('.fr-jump').waitFor();await click('.fr-jump');await sleep(540);
   console.log('Reopened exported copy:',await is('#drop'),await l('#remaining').innerText(),await l('#toast').innerText());
   assert.equal(await is('#drop'),false);assert.equal(await l('#remaining').innerText(),'12');
   await page.goto('about:blank');
   await require('node:fs/promises').unlink(copy);
   await require('node:fs/promises').rmdir(dir);
   console.log('Same-session annotation corrects the original. Reopened edition cannot duplicate it.');
  }
  await restart();
  // The floating manager should remain fully usable when the mouse leaves.
  {
    const manager='#manager.light-island',shelf=manager+' .island-shelf';
    const handle=shelf+' .window-handle',grip=shelf+' .size-grip';
    const compact=async()=>{
      await click('#scenes [data-act=manager-mini]');await l(shelf).waitFor();await sleep(290);
    };
    const inBounds=async selector=>{
      const r=await rect(selector),stage=await rect('#stage');
      assert.ok(r&&r.x>=-1&&r.y>=-1&&r.x+r.width<=stage.width+1&&r.y+r.height<=stage.height+1,
        'Outside '+selector+': '+JSON.stringify([r,stage]));
    };
    const sameShape=async expected=>{
      for(const selector of [manager,shelf]){
        assert.ok(await is(selector),selector+' disappeared');
        const box=await rect(selector);
        for(const key of ['x','y','width','height']){
          assert.ok(Math.abs(box[key]-expected[key])<1,selector+' changed '+key+': '+JSON.stringify([box,expected]));
        }
      }
    };
    await compact();
    const fixed=await rect(manager);
    assert.deepEqual([fixed.width,fixed.height],[410,548]);
    await park();await sameShape(fixed);
    await page.evaluate(()=>window.dispatchEvent(new Event('blur')));
    await sleep(450);await sameShape(fixed);
    await click('.island-core #islandToggle');await l('#projectPicker input').waitFor();
    await esc();await sameShape(fixed);
    for(const part of ['todo','star','history','data']){
      const button=shelf+' .category [data-id="'+part+'"]';
      await click(button);await sleep(230);
      assert.equal(await l(button).getAttribute('aria-pressed'),'true');
      await sameShape(fixed);
    }
    await page.keyboard.press('Control+f');
    assert.ok(await l('#find').evaluate(n=>n===document.activeElement));
    await page.keyboard.type('BOM');await park();
    assert.equal(await page.locator('#library [data-record]').count(),1);
    assert.match(await l('#library').innerText(),/BOM/);
    await click('.stop-find');await l(tile(1)).waitFor();await sameShape(fixed);
    console.log('Floating window stayed open across mouse-out, blur, project menu, tabs and search.');

    await open(tile(1),'board');await click(command('pin'));await sleep(170);
    const h=await at('.peek-head',.4,.6),initialPeek=await rect('#peek');
    await drag(h,{x:h.x-initialPeek.x+36,y:h.y-initialPeek.y+50});
    const pinned=await rect('#peek');assert.ok(await is('#peek.locked'));
    await click('#draft');await page.keyboard.type('now');await sleep(420);
    assert.equal(await l('#draft').evaluate(n=>n===document.activeElement),true);
    assert.deepEqual(await rect('#peek'),pinned);assert.ok(await is('#peek.locked'));
    await page.mouse.click(15,15);await sleep(420);assert.ok(await is('#peek.locked'));
    await esc();assert.equal(await is('#peek'),false);await sameShape(fixed);
    console.log('Pinned preview stayed during document edits. Escape closed only the preview.');

    await restart();await compact();
    const start=await at(handle),before=await rect(manager);
    await move(start);await page.mouse.down();
    try{
      // Cross the former auto-flip boundary with small reversals.
      for(const dy of [24,26,24,26,24,60,58,20,0,-30]){
        await move({x:start.x-80,y:start.y+dy});await sleep(45);
        await sameShape({...before,x:before.x-80,y:before.y+dy});
      }
    }finally{await page.mouse.up()}
    const placed=await rect(manager);
    const corner=await at(grip);
    await drag(corner,{x:corner.x+40,y:corner.y+42});
    const resized={...placed,width:placed.width+40,height:placed.height+42};
    await park();await sameShape(resized);
    await click('.island-core [data-act=manager-big]');await sleep(285);
    await compact();await sameShape(resized);
    console.log('Window handle, 2 px movement and resize preserved geometry across modes.');

    await restart();await compact();
    await l('.orb-receive').focus();
    for(let i=0;i<4;i++){
      await page.keyboard.press('Shift+Tab');
      if(await l('#quick').evaluate(n=>n===document.activeElement))break;
    }
    assert.ok(await l('#quick').evaluate(n=>n===document.activeElement));
    await page.keyboard.type('hello input');await park();await sameShape(fixed);
    assert.ok(await l('#quick').evaluate(n=>n===document.activeElement));
    await page.keyboard.type(' 2');assert.equal(await l('#quick').inputValue(),'hello input 2');
    await l('#quick').evaluate(n=>n.setSelectionRange(2,5));
    await page.keyboard.down('Alt');
    try{await click('.source-row[data-source=message] .sample-text','right')}
    finally{await page.keyboard.up('Alt')}
    await l('#capturePick input').waitFor();await esc();await sleep(200);
    assert.deepEqual(await l('#quick').evaluate(n=>[document.activeElement===n,n.selectionStart,n.selectionEnd,n.value]),
      [true,2,5,'hello input 2']);
    await esc();await sameShape(fixed);
    console.log('Keyboard entry, Alt + right click and restored draft selection passed.');

    // Dropping inside the window opens a picker; merely crossing it does not.
    const source='.source-row[data-source=message] .src-grip';
    const leftCount=await l('#remaining').innerText();
    await move(await at(source));await page.mouse.down();
    try{
      await move(await at(shelf,.42,.43),14);await l(shelf+'.over-dest').waitFor();
      assert.equal(await is('#drop'),false);
    }finally{await page.mouse.up()}
    await l('#capturePick input').waitFor();
    assert.match(await l('#previewPane').innerText(),/12V/);
    assert.equal(await l('#remaining').innerText(),leftCount);
    await esc();await sameShape(fixed);
    assert.equal(await l('#remaining').innerText(),leftCount);

    for(const [width,height] of [[920,780],[759,740],[720,720],[390,844],[320,600],[1030,730]]){
      await restart();await page.setViewportSize({width,height});await sleep(220);await compact();
      const from=await at(handle),init=await rect(manager);
      const dx=Math.min(52,Math.floor(init.x/2)),dy=Math.min(92,Math.floor(init.y/2));
      await drag(from,{x:from.x-dx,y:from.y-dy});await sleep(170);
      await sameShape({...init,x:init.x-dx,y:init.y-dy});
      await inBounds(shelf);await inBounds(manager);
      console.log('Window travel',width,-dx,-dy);
    }
  }
  await restart();
  // Include the fourth (active, unpinned) project and a manually shortened board.
  {
    await click('.source-row[data-source=mail] .take-source');
    await l('#capturePick input').fill('宏达商务');await page.keyboard.press('Enter');
    await click('#toast [data-act=view-saved]');await sleep(180);
    const grip=await at('.size-grip');
    const boardHeight=(await rect('#manager')).height;
    await drag(grip,{x:grip.x,y:grip.y-boardHeight+318});
    assert.ok((await rect('#manager')).height<330);
    for(const [width,height] of [[1440,900],[900,700],[740,550],[680,620],[640,480],[390,844],[320,510]]){
      await page.setViewportSize({width,height});await sleep(145);
      for(const mode of ['big','mini']){
        await click('#scenes [data-act=manager-'+mode+']');await sleep(240);
        const start=await at('.source-row[data-source=message] .src-grip');
        await move(start);await page.mouse.down();
        await move({x:start.x+66,y:start.y},5);await l('#stage.transferring').waitFor();await sleep(140);
        assert.equal(await is('#transferTargets'),false);
        if(mode==='big'){
          const list=await rect('#library'),tree=await rect('.project-tree');
          const rows=await page.locator('.project-tree .file-tab').all();
          assert.equal(rows.length,4);
          // In a manually shortened manager the navigation list can scroll.
          for(const n of rows){
            await n.evaluate(el=>el.scrollIntoView({block:'nearest',behavior:'instant'}));
            const b=await n.boundingBox(),y=b.y+b.height/2;
            assert.ok(y>=tree.y&&y<=tree.y+tree.height);
            await move({x:b.x+b.width/2,y},5);
            assert.ok(await n.evaluate(el=>el.classList.contains('over-dest')),'Missed project at '+width);
            assert.deepEqual(await rect('#library'),list);
          }
        }else{
          await move(await at('.orb-receive'),6);
          assert.ok(await is('#manager.light-island .island-shelf.over-dest'));
          assert.equal(await is('#drop'),false);
        }
        await esc();await page.mouse.up();
        assert.equal(await is('#stage.transferring'),false);
        assert.equal(await is('#drop'),false);
      }
    }
    console.log('Existing folders and floating window remained usable at seven dimensions, with no drag panel.');
  }
  await restart();
  // Check pointer targets and input stability at thirteen viewport sizes.
  {
    const row=k=>'.source-row[data-source="'+k+'"]';
    const brief=async key=>{await click(row(key)+' .take-source');await l('#capturePick input').waitFor()};
    const open=async(n)=>{await click('#scenes [data-act=manager-'+n+']');await sleep(240)};
    const q=l('#capturePick input');
    const bounds=async(names)=>page.evaluate(sels=>{const stage=document.querySelector('#stage').getBoundingClientRect();
      return sels.flatMap(sel=>Array.from(document.querySelectorAll(sel))).filter(n=>n.offsetWidth).map(n=>{const b=n.getBoundingClientRect();return [n.className||n.id,Math.round(b.x),Math.round(b.y),Math.round(b.right),Math.round(b.bottom),n.clientHeight,n.scrollHeight]}).filter(([n,x,y,b,z])=>x< -1||y< -1||b>innerWidth+1||z>stage.bottom+1);
    },names);
    const report=[];
    for(const [width,height] of [[1920,1080],[1440,900],[1366,768],[1280,720],[1152,720],[1024,768],[900,700],[768,600],[760,600],[680,680],[390,844],[360,660],[320,600]]){
      await page.setViewportSize({width,height});await sleep(170);
      const check=async(label,sels)=>{const bad=await bounds(sels);if(bad.length)report.push([label,width,bad.slice(0,4)])};
      await check('manager',['#manager','#manager .file-tab','#manager .category button','#manager .side-menu','#manager .project-name','#sourceApp','.light-library .window-bar .tools','.project-tree .all-projects','#quick']);
      await brief('message');
      const reachable=await page.evaluate(()=>{
        const items=Array.from(document.querySelectorAll('.light-use button'));
        const top=document.querySelector('#capturePick input').getBoundingClientRect().top;
        return items.length===3&&items.every(item=>{
          const b=item.getBoundingClientRect();
          return b.width>=89.5&&b.height>=44&&b.bottom<=top&&item.scrollWidth<=item.clientWidth+1&&
            parseFloat(getComputedStyle(item).fontSize)>=14&&item.querySelector('svg')?.clientWidth>=18&&
            [[4,b.height/2],[b.width-4,b.height/2],[b.width/2,4],[b.width/2,b.height-4]]
              .every(([x,y])=>document.elementFromPoint(b.x+x,b.y+y)?.closest('button')===item);
        });
      });
      assert.ok(reachable,'Unreachable import purpose at '+width);
      const y=(await rect('#capturePick input')).y;await q.fill('hdsw');await q.press('Enter');await sleep(100);
      await check('ambiguous',['#drop','.light-use','.pick-foot','.pick-name','#previewPane']);
      await q.fill('');await click('#capturePick .pick-all');await sleep(100);
      await check('all',['#drop','#capturePick .pick-foot','#previewPane']);
      const delta=(await rect('#capturePick input')).y-y;
      if(Math.abs(delta)>1)report.push(['input shift',width,delta]);
      await esc();await esc();await sleep(80);
      await brief('message');await q.fill('宏达门禁');await q.press('Enter');await sleep(100);
      await check('toast',['#toast','#toast button']);
      if([1280,320].includes(width))await snap('small'+width);
      await click('#toast [data-act=undo]');await sleep(70);
      await open('mini');await l('#manager.light-island .island-shelf').waitFor();
      await check('island',['#manager','.island-shelf','.island-core','#quick','.island-head','.orb-receive','.island-shelf .size-grip']);
      await open('big');
    }
    console.log('Layout and input stability at 13 sizes',report.length?'failed':'passed');
    assert.deepEqual(report,[]);
  }
}
run(exercises).catch(error=>{console.error(error);process.exitCode=1});
