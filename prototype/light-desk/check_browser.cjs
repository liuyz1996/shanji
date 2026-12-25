// Isolated browser checks. This only opens the bundled page with a temporary profile.
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');
const sleep = ms => new Promise(resolve => setTimeout(resolve,ms));
const html = pathToFileURL(path.resolve(process.argv[2] || path.join(__dirname,'index.html'))).href;
const tile = n => '#library [data-record="'+n+'"]';
const project = n => '.file-tab[data-id="'+n+'"]';
const command = cmd => '#peek [data-peek="'+cmd+'"]';
const errors = [];
async function main(extraChecks){
  const browser = await chromium.launch({headless:true,channel:'msedge',
    args:['--disable-background-networking','--disable-sync','--no-default-browser-check']});
  const context = await browser.newContext({viewport:{width:1440,height:900},locale:'zh-CN',
    reducedMotion:'no-preference',offline:true});
  const page=await context.newPage();
  page.setDefaultTimeout(9600);
  page.on('pageerror',e=>errors.push(String(e)));
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('External request')});
  const l=selector=>page.locator(selector).first();
  const is=selector=>l(selector).isVisible();
  const rect=selector=>l(selector).boundingBox();
  const lastKind=()=>l('#peek').getAttribute('data-kind');
  async function at(selector,fracX=.5,fracY=.5){
    const b=await rect(selector);
    assert.ok(b,'No rectangle for '+selector);
    return {x:b.x+fracX*b.width,y:b.y+fracY*b.height};
  }
  async function move(p,steps=1){await page.mouse.move(p.x,p.y,{steps})}
  async function cross(a,b,n=14,ms=20){
    for(let i=1;i<=n;i++){
      await page.mouse.move(a.x+(b.x-a.x)*i/n,a.y+(b.y-a.y)*i/n);
      await sleep(ms);
    }
  }
  async function click(s,button='left'){const p=await at(s);await page.mouse.click(p.x,p.y,{button})}
  async function drag(a,b){
    await move(a);await page.mouse.down();await move(b,8);await page.mouse.up();await sleep(115);
  }
  async function open(target,kind){
    await move(await at(target));
    await l('#peek:not([hidden])').waitFor();
    await page.waitForFunction(kind=>document.querySelector('#peek').dataset.kind===kind,kind);
    await sleep(370);
    assert.equal(await is('#peekMain'),true);
  }
  const esc=()=>page.keyboard.press('Escape');
  const park=async()=>{await move({x:40,y:45});await sleep(500)};
  const snap=async(name)=>{
    if(process.env.HOVER_QA)await page.screenshot({path:path.join(process.env.HOVER_QA,name+'.png')});
  };
  try {
    async function restart(){
      await page.goto('about:blank');
      await page.setViewportSize({width:1440,height:900});
      await page.goto(html+'#manage');
      await page.waitForFunction(()=>document.querySelector('.is-board img')?.naturalWidth>10);
      await page.evaluate(()=>document.fonts.ready.then(()=>true));await sleep(420);
    }
    await restart();
    console.log('Browser',browser.version(),await page.title());
    if(extraChecks){
      await extraChecks({page,click,move,drag,at,open,rect,is,l,park,restart,snap,esc,tile,command,sleep});
      assert.deepEqual(errors,[]);
      return;
    }
    // The full segmented control must act like its labels, including the edges.
    {
      const field='#capturePick input',q=l(field);
      const use=m=>'#capturePick [data-purpose='+m+']';
      const take=async key=>{
        await l('.source-row[data-source='+key+'] .take-source').click();
        await q.waitFor();await sleep(110);
      };
      const pressed=async m=>{
        const chosen=await page.locator('.light-use [aria-pressed=true]').evaluateAll(nodes=>nodes.map(n=>n.dataset.purpose));
        assert.deepEqual(chosen,[m]);assert.ok(await is('#drop'));
      };
      const undo=async()=>{await click('#toast [data-act=undo]');await sleep(150)};
      const centreClick=async(m,part)=>click(use(m)+' '+part);
      const focus=()=>q.evaluate(n=>[n===document.activeElement,n.value,n.selectionStart,n.selectionEnd]);
      await take('message');await pressed('data');
      await q.fill('宏达门禁');await q.evaluate(n=>n.setSelectionRange(1,3));
      const pos=await rect(field),prior=await focus();
      for(const [mode,part] of [['todo','svg'],['star','span'],['data','span'],['star','svg']]){
        await centreClick(mode,part);await pressed(mode);
        assert.deepEqual(await focus(),prior);assert.deepEqual(await rect(field),pos);
      }
      for(const [m,x,y] of [['todo',.025,.5],['star',.975,.5],['data',.5,.075],['star',.5,.92]]){
        const pt=await at(use(m),x,y);await page.mouse.click(pt.x,pt.y);await pressed(m);
        assert.deepEqual(await focus(),prior);
      }
      await q.press('Enter');
      assert.match(await l('#toast').innerText(),/宏达.*门禁.*收藏/);
      assert.equal(await l('#library [data-record="30"] [data-act=star]').getAttribute('aria-label'),'取消收藏');
      await click('#toast [data-act=reroute]');await q.waitFor();
      await pressed('star');await click(use('todo'));
      await q.fill('宏达门禁');await q.press('Enter');await sleep(160);
      assert.match(await l('#toast').innerText(),/待办/);await undo();await undo();
      await take('bom');await click(use('todo'));await q.fill('青禾照明');
      assert.ok(await is('#folderQuery'));await click('#capturePick [data-act=by-project]');
      await pressed('todo');assert.equal(await q.inputValue(),'青禾照明');
      await click('#capturePick .light-folder');await pressed('todo');
      await q.press('Enter');await sleep(160);assert.match(await l('#toast').innerText(),/青禾.*待办/);await undo();
      await take('shot');await click(use('star'));await click('.polaroid');await esc();await pressed('star');
      await l(use('star')).focus();await page.keyboard.press('ArrowLeft');await pressed('todo');
      await page.keyboard.press('Enter');assert.ok(await q.evaluate(n=>n===document.activeElement));
      await q.fill('宏达门禁');await q.press('Enter');await sleep(140);
      assert.match(await l('#toast').innerText(),/宏达.*待办/);await undo();
      await take('mail');await click(use('todo'));await click(use('data'));
      await l('#capturePick .pick-row[data-id="6"] .pick-name').click();await sleep(160);
      assert.match(await l('#toast').innerText(),/门禁.*资料/);await undo();
      await click('#multi');await click('.source-row[data-source=mail]');await click('.source-row[data-source=pdf]');
      await click('#takeMany');await q.waitFor();await click(use('star'));
      await q.fill('宏达商务');await q.press('Enter');await sleep(170);
      assert.match(await l('#toast').innerText(),/2 条收藏/);await undo();
      console.log('Buttons, edges, caret, keyboard, all three purposes, files, photo, corrections and batch passed.');
    }
    await restart();
    // Drag from simulated messages to several destinations.
    {
      const row=k=>'.source-row[data-source="'+k+'"]';
      const handle=k=>row(k)+' .src-grip';
      const count=()=>l('#remaining').innerText();
      const ctrl=async(s,k)=>l(s).press(k);
      async function grab(k){
        await move(await at(handle(k)));
        await page.mouse.down();const p=await at(handle(k));
        await move({x:p.x+64,y:p.y-3},6);
        await l('#stage.transferring').waitFor();
        assert.equal(await is('#transferTargets'),false);
        await sleep(90);
      }
      async function sendTo(sel){
        await move(await at(sel),10);await sleep(100);await page.mouse.up();await sleep(295);
      }
      assert.equal(await count(),'12');
      await l('#quick').fill('正在编辑宏达门禁');
      await l('#quick').evaluate(e=>e.setSelectionRange(2,4));
      await grab('message');
      await move(await at(project(6)),10);
      assert.ok(await is(project(6)+'.over-dest'));
      await sleep(250);await snap('dragLight');
      await page.mouse.up();await sleep(330);
      assert.equal(await count(),'11');
      assert.equal(await is('#drop'),false);
      assert.match(await l('#toast').innerText(),/门禁.*资料/);
      assert.ok(await is(tile(30)));
      assert.equal(await is(row('message')+'.was-saved'),true);
      await snap('receivedLight');
      assert.deepEqual(await l('#quick').evaluate(n=>[n.value,n.selectionStart,n.selectionEnd,document.activeElement===n]),['正在编辑宏达门禁',2,4,true]);
      await click('#toast [data-act=undo]');await sleep(210);
      assert.equal(await count(),'12');assert.equal(await is(tile(30)),false);
      await click(row('mail')+' .take-source');await l('#capturePick input').waitFor();
      await click('.light-use [data-purpose=todo]');
      await l('#capturePick input').fill('青禾照明');await ctrl('#capturePick input','Enter');await sleep(180);
      assert.match(await l('#toast').innerText(),/青禾.*待办/);
      assert.equal(await l('.project-name b').innerText(),'门禁');
      await click('#toast [data-act=view-saved]');await sleep(200);
      assert.equal(await l('.project-name b').innerText(),'智能照明');
      assert.match(await l('#library').innerText(),/照明样板需要两套/);
      await click(project(6));await sleep(260);
      await click('.category button[data-id=data]');
      await grab('pdf');await sendTo(project(2));
      assert.match(await l('#toast').innerText(),/恒大.*资料/);
      await click('#toast [data-act=view-saved]');await sleep(190);
      assert.match(await l('#library').innerText(),/12V 电源原理图/);
      assert.match(await l('#library').innerText(),/关联原件/);
      await click(project(6));await sleep(210);
      await click(row('lock')+' .take-source');
      await l('#capturePick input').waitFor();
      const y0=(await rect('#capturePick input')).y;
      await l('#capturePick input').fill('宏达商物');await sleep(200);
      const y1=(await rect('#capturePick input')).y;assert.ok(Math.abs(y1-y0)<1,'Moving input');
      await ctrl('#capturePick input','Tab');await ctrl('#capturePick input','Enter');await sleep(140);
      assert.match(await l('#toast').innerText(),/宏达.*商务/);
      await grab('bom');await sendTo('#sourceFoot');
      assert.equal(await is('#drop'),false);assert.equal(await count(),'9');
      console.log('Drag, transfer, route, todo, PDF, cancel, undo and text selection passed.');
    }
    await restart();
    // Check when moving across items to a preview or compact shelf.
    {
      const toggle='#islandToggle',shelf='.island-shelf';
      const source=k=>'.source-row[data-source="'+k+'"]';
      const mode=async n=>{await click('#scenes [data-act=manager-'+n+']');await sleep(365)};
      const holding=async key=>{await page.keyboard.down('Alt');try{await click(source(key)+' .sample-text','right')}finally{await page.keyboard.up('Alt')}await l('#capturePick input').waitFor()};
      const wrap=await rect('#manager');
      await open(tile(1),'board');
      await cross(await at(tile(1)),await at(command('pin')),16,18);
      await click(command('pin'));await park();
      assert.ok(await is('#peek.locked'));await esc();
      await click('.window-bar [data-act=min]');await sleep(340);
      const init=await rect('#manager');assert.equal(init.height,548);assert.equal(init.width,410);
      assert.ok(await is(shelf));assert.ok(await is(tile(1)));assert.ok(await is('#quick'));
      await move(await at(toggle));await sleep(315);await park();
      assert.deepEqual(await rect('#manager'),init);assert.ok(await is(tile(1)));
      await snap('floatingManager');
      if(await is('#draftPage'))assert.ok((await rect('#draftPage')).x+(await rect('#draftPage')).width<=(await rect(shelf)).x+1);
      await cross(await at(toggle),await at(tile(1)),13,20);
      await l('#peekMain').waitFor();await sleep(390);
      await snap('islandPeek');
      await cross(await at(tile(1)),await at(command('pin')),17,21);await click(command('pin'));await park();
      assert.ok(await is('#peek.locked'));await esc();await move({x:67,y:47});await sleep(610);
      assert.ok(await is(shelf));assert.deepEqual(await rect('#manager'),init);
      await click('.orbit-actions [data-id=todo]');await sleep(350);
      assert.ok(await is(shelf));assert.ok(await is(tile(7)));
      await snap('orbitTodo');
      await click('.orbit-actions [data-id=data]');await sleep(315);
      await l('#quick').fill('原项目草稿');
      await esc();await sleep(140);assert.ok(await is(shelf));
      const start=await at('.window-handle');
      await drag(start,{x:start.x-120,y:start.y-110});
      const placed=await rect('#manager');
      assert.ok(Math.abs(placed.x-init.x+120)<2);
      await click('.island-core [data-act=manager-big]');await sleep(260);
      assert.equal(await l('#quick').inputValue(),'原项目草稿');
      const full=await rect('#manager');
      assert.ok(Math.abs(wrap.x-full.x)<1);
      await mode('mini');assert.deepEqual(await rect('#manager'),placed);
      await holding('message');
      assert.match(await l('#previewPane').innerText(),/12V/);
      await l('#capturePick input').fill('宏达商务');await page.keyboard.press('Enter');await sleep(240);
      assert.match(await l('#toast').innerText(),/宏达.*商务/);
      assert.deepEqual(await rect('#manager'),placed);
      await click('#toast [data-act=view-saved]');await sleep(330);
      assert.ok(await is(shelf));assert.match(await l('#library').innerText(),/重新报价/);
      console.log('Hover, crossing, pin, compact task, moved position, shortcut, draft and review passed');
    }
    await restart();
    // Shortcuts, focus, source filters, mixed content, and window position.
    {
      const mode=async n=>{await click('#scenes [data-act=manager-'+n+']');await sleep(270)};
      const s=k=>'.source-row[data-source="'+k+'"]';
      const shortcut=async sel=>{
        await page.keyboard.down('Alt');try{await click(sel,'right')}finally{await page.keyboard.up('Alt')}
        await l('#capturePick input').waitFor();
      };
      const toggle='#islandToggle',shelf='.island-shelf',q='#quick',field='#capturePick input';
      await click('.source-choose');await click('.filter-popover [data-origin=wechat]');
      assert.equal(await page.locator('.reading-row').count(),1);
      await mode('mini');await park();
      assert.match(await l('.source-choose').innerText(),/微信/);
      await click('.source-choose');await click('.filter-popover [data-origin=all]');await sleep(240);
      assert.equal(await page.locator('.reading-row').count(),7);
      await page.keyboard.press('Control+f');await page.keyboard.type('BOM');
      await park();
      assert.ok(await is('.stop-find'));
      assert.equal(await page.locator('.reading-row').count(),1);
      await click('.stop-find');await sleep(290);
      assert.equal(await page.locator('.reading-row').count(),7);
      await l(q).fill('收回时保留的草稿123');
      await l(q).evaluate(e=>e.setSelectionRange(2,5));
      const selected=()=>l(q).evaluate(e=>[document.activeElement===e,e.selectionStart,e.selectionEnd,e.value]);
      const old=await selected();await shortcut(s('message')+' .sample-text');
      await esc();await sleep(240);
      assert.deepEqual(await selected(),old);
      await shortcut(s('message')+' .sample-text');
      await l(field).fill('宏达商务');await page.keyboard.press('Enter');await sleep(280);
      assert.deepEqual(await selected(),old);
      assert.ok(await is(shelf));await click('#toast [data-act=undo]');await sleep(270);
      await esc();await sleep(140);
      console.log('Compact filter, keyboard search, clear, edit focus after escape and confirm passed.');
      await l('#draft').fill('青禾照明方案仍在编辑');await l('#draft').evaluate(n=>n.setSelectionRange(2,6));
      await shortcut('#draft');
      assert.equal(await l('.light-excerpt p').innerText(),'照明方案');await esc();await sleep(220);
      assert.deepEqual(await l('#draft').evaluate(n=>[n.selectionStart,n.selectionEnd,n.value]),[2,6,'青禾照明方案仍在编辑']);
      await l(s('message')+' .sample-text').evaluate(n=>{
        const t=n.firstChild,a=t.textContent.indexOf('12V');
        window.getSelection().setBaseAndExtent(t,a,t,a+3);
      });
      await shortcut(s('message')+' .sample-text');
      assert.equal(await l('.light-excerpt p').innerText(),'12V');
      await click('[data-purpose=todo]');
      await l(field).fill('青禾');
      await click('.pick-row[data-id="1"] .pick-name');await sleep(160);
      assert.match(await l('#toast').innerText(),/青禾.*待办/);
      await click('#toast [data-act=undo]');await sleep(140);
      await page.evaluate(()=>getSelection().removeAllRanges());
      await click('#multi');await click(s('pdf'));await click(s('mail'));
      await click('#takeMany');await l(field).waitFor();assert.match(await l('.light-excerpt').innerText(),/共 2 条/);
      await click('[data-purpose=star]');await l(field).fill('宏达门禁');await page.keyboard.press('Enter');
      assert.match(await l('#toast').innerText(),/2 条收藏/);
      await click('#toast [data-act=undo]');await sleep(110);
      assert.equal(await l('#remaining').innerText(),'12');
      await click('.feed-tools [data-act=pretendShot]');await sleep(125);assert.equal(await is('#drop'),false);
      await page.keyboard.press('Alt');await sleep(90);await page.keyboard.press('Alt');
      await l('.polaroid img').waitFor();await click('.polaroid');await l('#loupe img').waitFor();
      await esc();await sleep(100);await esc();await sleep(200);
      console.log('Exact text, local draft, project and task choice, batch, double key and image roundtrip passed.');
      const pos=await rect('#manager'),from=await at('.window-handle');
      await drag(from,{x:from.x-64,y:from.y+71});
      const place=await rect('#manager');
      assert.ok(Math.abs(place.x-pos.x+64)<1&&Math.abs(place.y-pos.y-71)<1);
      assert.ok(await is(shelf));
      await click('.island-core [data-act=min]');await sleep(220);assert.ok(await is('#edge'));
      await click('.etag[data-id="6"]');await sleep(270);
      assert.ok(await is(toggle));
      const recentPos=await rect('#manager');
      assert.ok(Math.abs(recentPos.x-place.x)<1&&Math.abs(recentPos.y-place.y)<1);
      console.log('Dragging from title and edge return passed.');
    }
    await restart();
    // Check marked-up HTML and cross-mode location.
    {
      const p='#capturePick input';
      await click('#scenes [data-act=manager-mini]');await sleep(320);
      assert.ok(await is('.island-shelf'));
      await l('#quick').fill('PRIVATE_DRAFT_BV_123');
      await page.keyboard.down('Alt');await click('.source-row[data-source=message] .src-grip','right');await page.keyboard.up('Alt');
      await l(p).fill('宏达商物');await sleep(230);
      const target=await rect('.pick-results');
      await click('#annotate');await sleep(100);
      await drag({x:target.x+21,y:target.y+7},{x:target.x+171,y:target.y+44});
      const note='确认鼠标旁的候选词';
      await l('.fr-dialog textarea').fill(note);await l('.fr-dialog button[type=submit]').click();
      await sleep(100);await click('#notes');await l('.fr-jump').waitFor();
      const [artifact]=await Promise.all([page.waitForEvent('download'),l('.fr-html').click()]);
      const raw=await require('node:fs/promises').readFile(await artifact.path(),'utf8');
      assert.ok(raw.includes(note));assert.equal(raw.includes('PRIVATE_DRAFT_BV_123'),false);
      await click('.fr-jump');await sleep(490);
      assert.ok(await is('#islandToggle'));
      assert.equal(await l(p).inputValue(),'宏达商物');
      console.log('Annotation export, draft exclusion and restored palette passed.');
    }
    // Sweep the offline motion film at each frame.
    {
     await page.goto('about:blank');await page.goto(html+'#film');await page.waitForFunction(()=>!!window.__motionFilm);
     await page.evaluate(()=>document.fonts.ready.then(()=>true));await sleep(300);
     for (const [width,height] of [[1440,900],[1280,720],[1024,768],[768,600],[390,844]]){
       await page.setViewportSize({width,height});await sleep(200);
       const stats=await page.evaluate(()=>{
         let jump=0,out=0,at=0,last=null,missing=0,widths=[],confirmed=false,pre=false,project=false;
         const $=s=>document.querySelector(s),box=s=>$(s).getBoundingClientRect();
         const film=window.__motionFilm;
         for(let frame=0;frame<film.duration*.03;frame++){
           const t=frame*1000/30;film.seek(t);
           const p=box('#demoPointer'),rect=box('#stage');
           if(p.y+3<0||p.y+3>rect.height||p.x+4<0||p.x+4>rect.width)out++;
           if(last){const step=Math.hypot(p.x-last.x,p.y-last.y);if(step>jump){jump=step;at=Math.round(t)}}
           if(!$('#manager')?.offsetWidth||!$('#sourceApp')?.offsetWidth)missing++;
           if(frame===30)widths=[box('#manager').width,box('#manager').height,box('#library').height];
           if(frame===121&&!$('#demoPointer.alt-demo'))throw Error('Missing right click cue');
           if(frame===156){
             widths.push(box('#drop').width,box('#drop').height);
             if(!$('#folderQuery')||!$('#previewPane')?.innerText.includes('12V 电源原理图.pdf'))throw Error('No file at shortcut');
           }
           if(frame===240&&!$('#library [data-record="30"]')?.innerText.includes('原理图'))throw Error('Linked file not in floating window');
           if(frame===383)pre=$('#capturePick [aria-pressed=true][data-purpose]')?.dataset.purpose==='star'&&
             $('#capturePick input')?.value==='hdmj'&&!!$('#capturePick .ambiguous')&&!$('#capturePick .pick-row.current')&&
             !!$('#capturePick .pick-row[data-id="6"]')&&!!$('#capturePick .pick-row[data-id="37"]');
           if(frame===455)confirmed=!!$('#library [data-record="31"] .starred')&&$('#library [data-record="31"]')?.innerText?.includes('12V');
           if(frame===554&&!$('.island-shelf.over-dest'))throw Error('Missing floating window highlight');
           if(frame===625&&!$('#capturePick [data-purpose=todo][aria-pressed=true]'))throw Error('Wrong task choice');
           if(frame===753)project=$('#peekMain')?.innerText?.includes('照明样板需要两套');
           if(frame===892&&(!$('.file-tab.over-dest')||$('.demo-snippet')||$('#transferTargets')||!$('#library')?.offsetWidth))throw Error('Management list was replaced');
           if(frame===925&&!$('#toast')?.innerText.match(/恒大.*已收为资料/))throw Error('Folder did not save a material');
           last=p;
         }
         return [Math.round(jump),at,out,missing,widths,pre,confirmed,project];
       });
       console.log(width,JSON.stringify(stats));
       assert.ok(stats[0]<70&&stats[2]===0&&stats[3]===0);
       assert.deepEqual(stats.slice(5),[true,true,true]);
     }
    }

    assert.deepEqual(errors,[]);
  }catch(err){
    console.error('Scene',await l('#stage').getAttribute('data-scene'),'Preview',await lastKind(),await is('#peek'),'Errors',errors);
    await snap('failure');
    throw err;
  } finally{
    await context.close();await browser.close();
  }
}
module.exports=main;
if(require.main===module)main().catch(err=>{console.error(err);process.exitCode=1});
