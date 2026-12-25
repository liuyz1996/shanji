// Run against a standalone local HTML file in a temporary, offline profile.
const assert=require('node:assert/strict');
const run=require('./check_browser.cjs');

async function checkComfort({page,l,at,move,click,rect,esc,tile,open,park,sleep,is,restart}){
  {

    const src=k=>'.source-row[data-source='+k+']';
    const wait=ms=>sleep(ms||220);
    async function choose(sel){await l(sel).click();await wait()}
    const mode=name=>choose('#scenes [data-act=manager-'+name+']');
    async function openPrefs(){await choose('.side-menu');await l('#sheet [data-act=set-reading]').waitFor()}
    const fresh=()=>l('#remaining').innerText();
    const font=sel=>l(sel).evaluate(n=>parseFloat(getComputedStyle(n).fontSize));
    const hasTarget=selector=>l(selector).evaluate(n=>{const r=n.getBoundingClientRect();return n.contains(document.elementFromPoint(r.x+r.width*.5,r.y+r.height*.5))});
    assert.equal(await font('.source-row .sample-text'),17);assert.equal(await font('.record-name b'),17);
    await l('#quick').fill('继续检查 12V 供电部分');
    await choose('.type-button');await choose('.size-pop [data-id=large]');
    assert.equal(await font('.record-name b'),19);await esc();
    await page.reload();await l('.reading-row').waitFor();await wait(360);
    assert.equal(await font('.record-name b'),19);
    await openPrefs();await choose('#sheet [data-id=standard]');assert.equal(await font('.record-name b'),15);
    await choose('#sheet [data-id=comfort]');await esc();await wait(180);
    await choose('.side-title [data-act=new-project]');
    assert.equal(await l('#sheetHeading').innerText(),'新建项目');
    assert.ok(await is('#projectPicker .pick-field.creating'));
    await l('#projectPicker input').fill('海风 · 设计样件');await l('#projectPicker input').press('Enter');
    await wait(220);assert.equal(await is('#sheet'),false);await restart();
    await choose('.all-projects');assert.equal(await page.locator('#projectPicker .pick-row').count(),50);
    await choose('#sheet [data-act=close-sheet]');
    await choose('.source-choose');await choose('[data-origin=word]');
    assert.ok(await is('.filtered-empty'));assert.match(await l('.filtered-empty').innerText(),/没有符合条件/);
    await choose('[data-act=clear-filters]');assert.equal(await page.locator('.reading-row').count(),7);
    console.log('Typography 15/17/19, persistence, distinct project entry and filter clear passed.');
    await open(tile(1),'board');await wait(170);
    for(const k of ['message','mail','pdf','lock','shot','bom'])assert.ok(await hasTarget(src(k)+' .take-source'),'Occluded '+k);
    await click(src('message')+' .take-source');await l('#capturePick input').waitFor();await esc();await wait();
    for(const sel of ['.identity','.side-space','.side-menu','.category [data-id=history]',
      '.category [data-id=todo]','.category [data-id=star]','.all-projects']){
      const start=await at(src('mail')+' .src-grip');
      await move(start);await page.mouse.down();await move(await at(sel),9);
      await l('#stage.transferring').waitFor();
      assert.equal(await is('#drop'),false);
      assert.equal(await is('#transferTargets'),false);
      assert.equal(await is('.over-dest'),false);
      await page.mouse.up();await wait(125);
      assert.equal(await fresh(),'12','Wrongly filed by '+sel);
    }
    await mode('mini');await park();
    console.log('Exposed sources and quiet non-folder drop cancellation passed.');
    await move(await at('#islandToggle'));await wait(560);
    assert.equal(await l('#islandToggle').getAttribute('aria-pressed'),'false');await click('#islandToggle');await wait(270);await park();
    assert.ok(await is('.island-shelf'));assert.equal(await l('#islandToggle').getAttribute('aria-pressed'),'true');
    await choose('.island-head [data-act=menu]');await choose('[data-act=to-edge]');
    assert.ok(await is('#edge'));assert.equal(await is('#sheet'),false);
    await choose('.etag');await mode('big');await l('#quick').fill('继续核对进口器件');
    await choose('.window-bar [data-act=menu]');await choose('#sheet [data-act=exit]');await choose('#sheet [data-act=end-session]');
    assert.ok(await is('dialog.exit-screen'));assert.equal(await is('#sheet'),false);assert.equal(await is('#manager'),false);
    await choose('dialog.exit-screen button');assert.ok(await is('#manager'));
    assert.equal(await l('#quick').inputValue(),'继续核对进口器件');
    console.log('Manual hold, edge, simulated exit and resume passed.');
  }
  await restart();
  {
    const src=k=>'.source-row[data-source='+k+']';
    const tab=n=>'.file-tab[data-id="'+n+'"]';
    const count=()=>l('#remaining').innerText();
    const clickWait=async s=>{await l(s).click();await sleep(210)};
    const start=async s=>{
      const p=await at(s);await move(p);await page.mouse.down();
      await move({x:p.x+54,y:p.y},5);
      await l('#stage.transferring').waitFor();await sleep(100);
    };
    const arrive=async s=>{await move(await at(s),9);await sleep(115)};
    const stop=async()=>{await page.mouse.up();await sleep(215)};
    const undo=()=>clickWait('#toast [data-act=undo]');
    await page.goto(page.url().split('#')[0]);await sleep(420);
    await l('.orb-receive').waitFor();
    assert.equal(await is('#manager.light-library'),false);
    assert.equal(await l('#islandToggle b').innerText(),'宏达·门禁');
    await clickWait('.orb-receive');
    assert.ok(await is('#drop .polaroid img'));await esc();await park();
    await start(src('mail')+' .src-grip');await arrive('#islandToggle');
    assert.ok(await is('.island-core.over-dest'));assert.equal(await is('#drop'),false);
    await stop();await l('#capturePick input').waitFor();
    assert.match(await l('#previewPane').innerText(),/照明样板/);
    assert.equal(await count(),'12');
    await clickWait('[data-purpose=todo]');
    await l('#capturePick input').fill('青禾照明');await page.keyboard.press('Enter');await sleep(220);
    assert.match(await l('#toast').innerText(),/青禾.*待办/);
    assert.match(await l('#islandToggle b').innerText(),/宏达/);await undo();
    await clickWait('#multi');await clickWait(src('mail'));await clickWait(src('pdf'));
    await clickWait('.orb-receive');assert.match(await l('.batch-toggle').innerText(),/2 条.*2 家客户/);
    await esc();await sleep(170);
    await clickWait('.island-core [data-act=manager-big]');await park();
    await start(src('mail')+' .src-grip');await arrive(tab(1));await stop();
    assert.ok(await is('#batchReview'));assert.equal(await count(),'12');
    await esc();await sleep(120);assert.equal(await page.locator('.chosen-source').count(),2);
    await clickWait('#multi');
    const pos=()=>page.locator('.project-tree .file-tab,#library .reading-row').evaluateAll(nodes=>
      nodes.map(n=>{const r=n.getBoundingClientRect();return [r.x,r.y,r.width,r.height]}));
    const before=await pos();
    await start(src('mail')+' .src-grip');
    for(const id of [6,1,2,1]){
      await arrive(tab(id));
      assert.equal(await page.locator('.over-dest').count(),1);
      assert.ok(await is(tab(id)+'.over-dest'));
      assert.equal(await page.locator('#transferTargets,.dest-zone,.drop-flow,.drop-uses').count(),0);
      assert.equal(await is('#drop'),false);
      assert.equal(await is('#carryLabel'),false);
      assert.deepEqual(await pos(),before);
    }
    await stop();assert.match(await l('#toast').innerText(),/青禾.*资料/);
    assert.equal(await l('.project-name b').innerText(),'门禁');await undo();
    await start(src('pdf')+' .src-grip');await arrive(tile(2)+' .record-name');await stop();
    assert.match(await l('#toast').innerText(),/门禁.*资料/);await undo();
    // Moving an existing record never creates a second copy or deletes on undo.
    await start(tile(2)+' .record-art');await arrive(tab(1));await stop();
    assert.equal(await is(tile(2)),false);assert.equal(await count(),'12');
    assert.match(await l('#toast').innerText(),/已移至.*青禾/);await undo();
    assert.ok(await is(tile(2)));assert.ok(await is(tile(2)+' .starred'));
    await clickWait('.category [data-id=todo]');
    const oldCount=await l('.category [data-id=todo] small').innerText();
    await l(tile(10)).scrollIntoViewIfNeeded();
    await start(tile(10)+' .record-name b');await arrive(tab(1));await stop();
    assert.equal(await is(tile(10)),false);await undo();
    assert.ok(await is(tile(10)+'.finished'));assert.equal(await l('.category [data-id=todo] small').innerText(),oldCount);
    console.log('Floating capture, mixed clients, unchanged manager layout, default filing, move and undo passed.');
  }
  await restart();
  {
    await page.goto(page.url().split('#')[0]);await sleep(420);
    const row=k=>'.source-row[data-source='+k+']';
    const press=async s=>{await l(s).click();await sleep(210)};
    const openPicked=async text=>{
      await press('.orb-receive');await l('#capturePick input').waitFor();
      const snippet=await l('#previewPane p').innerText();
      assert.equal(snippet,text);
      await esc();await park();
    };
    await l(row('message')+' .sample-text').evaluate(n=>{const t=n.firstChild,i=t.data.indexOf('12V');window.getSelection().setBaseAndExtent(t,i,t,i+3)});
    await openPicked('12V');await page.evaluate(()=>window.getSelection().removeAllRanges());
    await l('#draft').fill('甲版样机已复核，改为5V。');await l('#draft').evaluate(e=>e.setSelectionRange(0,7));await openPicked('甲版样机已复核');
    await press('#islandToggle');await park();
    assert.equal(await l('#islandToggle').getAttribute('aria-pressed'),'true');
    const toss=async(to)=>{const a=await at(row('mail')+' .src-grip');await move(a);await page.mouse.down();await move(await at(to),13);await sleep(130)};
    await toss('.orb-receive');await esc();await page.mouse.up();await sleep(250);
    assert.equal(await is('#drop'),false);assert.equal(await is('#stage.transferring'),false);assert.equal(await l('#remaining').innerText(),'12');
    await press('#scenes [data-act=manager-big]');await press('#multi');await press(row('mail'));await press(row('pdf'));
    const setUp=async()=>{await toss('.file-tab[data-id="1"]');await page.mouse.up();await l('#batchReview').waitFor();await sleep(160);};
    await setUp();const q=l('#capturePick input');assert.equal(await page.locator('.pick-results .pick-row.current').count(),1);
    assert.match(await q.inputValue(),/青禾.*智能照明/);
    await press('.batch-only[aria-label*="宏达"]');assert.equal(await q.inputValue(),'');await esc();await sleep(145);
    await setUp();await q.press('Enter');await sleep(280);assert.match(await l('#toast').innerText(),/青禾.*2 条资料/);
    console.log('Escape while holding, linked client, switch client, preset and explicit confirmation passed.');
  }
  await restart();
  {
    const press = async s=>{await l(s).click();await sleep(125)};
    const action=a=>press('#sheet [data-act="'+a+'"]');
    const draft='确认 B 项目供电 5V，这句话没有保存。';
    const submit=async name=>{
      await l('#capturePick input').waitFor();
      await l('#capturePick input').fill(name);await page.keyboard.press('Enter');await sleep(335);
    };
    const activate=async()=>{await page.keyboard.press('Alt');await sleep(90);await page.keyboard.press('Alt');await sleep(145)};
    await press(tile(2));await l('#edit-title').fill(draft);
    await activate();await submit('青禾照明');assert.equal(await l('#edit-title').inputValue(),draft);
    await press('#toast [data-act=view-saved]');
    await l('#draftGuard').waitFor();await action('draft-continue');assert.equal(await l('#edit-title').inputValue(),draft);
    await action('edit-project');await press('#scenes [data-act=manager-quick]');
    assert.equal(await is('#drop'),false);
    await esc();await sleep(140);assert.equal(await l('#edit-title').inputValue(),draft);
    console.log('Protected editor while viewing receipt and while a nested project choice is open.');
    await restart();await press('.source-row[data-source=message] .take-source');await submit('宏达门禁');
    await press('.source-row[data-source=message] .retake-source');await submit('青禾照明');
    await press(tile(30));await l('#edit-title').fill('客户确认 5V');await press('#editor .blue-btn');await press(tile(30));
    await action('sample-copy');if(await is('#sheet'))await esc();await sleep(140);
    await press(tile(30));await l('#edit-title').fill('最终 3.3V');await press('#editor .blue-btn');await activate();
    assert.equal(await l('#previewPane p').innerText(),'客户确认 5V');
    await submit('青禾照明');
    assert.match(await l('#toast').innerText(),/青禾/);
    await press('#toast [data-act=view-saved]');
    assert.match(await l('#library').innerText(),/客户确认 5V/);
    assert.match(await l('#library').innerText(),/电源从 24V 改为 12V/);
    console.log('Copy keeps the 5V snapshot and a distinct 12V record, even after a 3.3V edit.');
  }
  await restart();
  {

   const widths=[[1920,1080],[1440,900],[1366,768],[1280,720],[1152,720],[1024,768],[900,700],[768,600],[760,600],[680,680],[390,844],[360,660],[320,600]];
   const issues=[];
   for(const [id,px] of [['comfort',17],['large',19],['standard',15]]){
     await page.setViewportSize({width:1440,height:900});await sleep(220);
     await l('.type-button').click();await l('.size-pop [data-id='+id+']').click();await esc();
     for(const [width,height] of widths){
       await page.setViewportSize({width,height});
       // A compositor under load can deliver resize after the timer from
       // the previous frame. Measure only after this viewport has been laid out.
       await page.waitForFunction(([w,h])=>{
         const stage=document.querySelector('#stage');
         if(innerWidth!==w||innerHeight!==h||stage.clientWidth!==w)return false;
         return w>=760?!stage.classList.contains('stacked-desk'):
           parseFloat(stage.style.getPropertyValue('--desk-side'))===Math.min(w-20,620);
       },[width,height]);
       await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(true)))));
       const result=await page.evaluate(()=>{
         const $=s=>document.querySelector(s),all=s=>Array.from(document.querySelectorAll(s)),r=n=>n.getBoundingClientRect(),shown=n=>n.offsetWidth&&getComputedStyle(n).visibility!=='hidden';
         const hit=n=>{const b=r(n);return n.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))};
         const bad=[];
         for(const n of all('#manager .category button,#manager .project-tree .file-tab,#manager .all-projects,#manager .side-menu,.window-bar .tools button,.project-name,#multi,#quick,.taskbar button')){
           if(shown(n)&&!hit(n))bad.push((n.dataset.act||n.id||n.className)+' missed');
         }
         for(const n of all('.window-bar .project-name b,.window-bar .project-name small,#manager .category button span,.project-tree .file-tab b,.project-tree .file-tab small,.src-heading small')){
           if(!n.getClientRects().length||n.scrollWidth<=n.clientWidth+2)continue;
           bad.push(n.innerText+' '+n.scrollWidth+'→'+n.clientWidth);
         }
         const row=$('#manager .reading-row .record-name b'),source=$('.source-row .sample-text');
         if(r($('#sourceApp')).right>r($('#manager')).left+.8&&innerWidth>=760)bad.push('overlap');
         const sz=n=>parseFloat(getComputedStyle(n).fontSize);
         if(!shown($('.src-heading small')))bad.push('customer missing');
         const act=(sel)=>$(sel).click();
         const type=[sz(row),sz(source)];
         act('.source-row[data-source=message] .take-source');
         for(const n of all('#capturePick .pick-path,#capturePick [data-purpose],#drop .pick-foot button')){
           if(n.scrollWidth>n.clientWidth+1)bad.push('palette '+n.textContent+' '+n.scrollWidth+'→'+n.clientWidth);
         }
         const d=r($('#drop'));if(d.x<0||d.right>innerWidth+1||d.bottom>r($('#stage')).bottom+1)bad.push('drop out');
         const out=[...type,sz($('.pick-name')),d.width,d.height];
         document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
         return {bad:[...new Set(bad)].slice(0,12),out};
       });
       if(result.bad.length)issues.push([id,width,result.bad]);
       if(width===1440)assert.deepEqual(result.out.slice(0,2),[px,px]);
     }
   }
   assert.deepEqual(issues,[]);
   console.log('Three reading sizes across thirteen viewport sizes, names and pointer targets passed.');
  }
}
run(checkComfort).catch(e=>{console.error(e);process.exitCode=1});
