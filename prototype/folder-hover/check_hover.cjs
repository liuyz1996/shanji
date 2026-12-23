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
async function main(){
  const browser = await chromium.launch({headless:true,channel:'msedge',
    args:['--disable-background-networking','--disable-sync','--no-default-browser-check']});
  const context = await browser.newContext({viewport:{width:1440,height:900},locale:'zh-CN',
    reducedMotion:'no-preference',offline:true});
  const page=await context.newPage();
  page.setDefaultTimeout(4800);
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
  async function click(s){const p=await at(s);await page.mouse.click(p.x,p.y)}
  async function go(name){await click('[data-scene-btn="'+name+'"]');await sleep(235)}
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
      await page.goto(html);
      await page.waitForFunction(()=>document.querySelector('.is-board img')?.naturalWidth>10);
      await page.evaluate(()=>document.fonts.ready.then(()=>true));await sleep(420);
    }
    await restart();
    console.log('Browser',browser.version(),await page.title());
    // Part 1. Actual mouse paths across the folder.
    {
      assert.equal(await is('.folder-mode'),true);
      assert.equal(await is('.strip-mode'),false);
      const folder=await rect('#manager');
      const photo=await rect(tile(1));
      const input=l('#quick');
      await input.fill('继续写 12V 供电方案');
      await input.evaluate(e=>e.setSelectionRange(2,5));
      // A skim must never create a preview. Track transient mounts as well.
      await page.evaluate(()=>{
        const p=document.querySelector('#peek');
        window.peeks=0;
        new MutationObserver(()=>{if(!p.hidden)window.peeks++}).observe(p,{attributes:true,attributeFilter:['hidden']});
      });
      await move(await at(tile(4)));
      await sleep(38);await park();
      assert.equal(await page.evaluate(()=>window.peeks),0);
      await open(tile(1),'board');
      assert.ok((await rect('#peekMain')).x>folder.x+folder.width);
      assert.deepEqual(photo,await rect(tile(1)));
      assert.deepEqual(folder,await rect('#manager'));
      const selected=()=>input.evaluate(e=>[document.activeElement===e,e.selectionStart,e.selectionEnd,e.value]);
      assert.deepEqual(await selected(),[true,2,5,'继续写 12V 供电方案']);
      const before=await rect('#peekMain');
      const start=await at(tile(1),.49,.78);
      await move(start,8);await sleep(265);
      assert.ok((await rect('#peekMain')).y>before.y+2);
      await cross(start,await at(command('pin')),28,22);
      assert.equal(await lastKind(),'board');
      assert.equal(await page.evaluate(()=>window.peeks),1);
      await click(command('pin'));
      await park();assert.ok(await is('#peek.locked'));
      const head=await at('.peek-head');
      const fixed=await rect('#peek');
      await drag(head,{x:head.x-154,y:head.y+88});
      const moved=await rect('#peek');
      assert.ok(Math.abs(moved.x-fixed.x+154)<2 && Math.abs(moved.y-fixed.y-88)<2);
      assert.deepEqual(folder,await rect('#manager'));
      await input.focus();await input.evaluate(e=>e.setSelectionRange(2,5));
      await click('#play');
      await l('#demoPointer').waitFor();
      await sleep(1590);
      assert.ok(await is('#peekMain'));
      await esc();await sleep(160);
      assert.equal(await is('#demoPointer'),false);
      assert.equal(await is('#peek.locked'),true);
      assert.deepEqual(moved,await rect('#peek'));
      assert.deepEqual(await selected(),[true,2,5,'继续写 12V 供电方案']);
      await esc();
      assert.equal(await is('#peek'),false);
      assert.equal(await is('#manager'),true);
      console.log('Skim, dwell, non-shifting source, tracking, safe corridor, pin, drag, tour, focus and Escape passed');
      await open(tile(3),'diagram');
      await cross(await at(tile(3)),await at(command('expand')),17,24);
      await click(command('expand'));
      await l('#loupe img').waitFor();
      await esc();await park();
      assert.equal(await is('#peek'),false);
      await open(tile(2),'text');
      assert.match(await l('#peekMain').innerText(),/12V/);
      await click(command('todo'));
      assert.match(await l('#toast').innerText(),/待办/);
      assert.equal(await is(tile(2)),false);
      await click('#toast [data-act=undo]');
      assert.ok(await is(tile(2)));
      await open(tile(4),'file');
      assert.ok(await is('.peek-spreadsheet'));
      await click(command('star'));
      assert.match(await l('#toast').innerText(),/已加入收藏/);
      await click('#toast [data-act=undo]');
      await open(tile(5),'file');
      assert.ok(await is('.peek-doc'));
      await click(command('detail'));
      await l('#sheet').waitFor();
      await esc();await park();
      console.log('Image zoom, message to task, spreadsheet favorite, PDF details and undo passed');
      await open(project(1),'project');
      assert.match(await l('#peek').innerText(),/青禾电器/);
      assert.equal(await l('.project-name b').innerText(),'门禁');
      await click(command('visit'));
      assert.equal(await l('.project-name b').innerText(),'智能照明');
      await click(project(6));
      await click('.tools [data-act=min]');await sleep(300);
      assert.equal(await is('#manager'),false);
      await open('#edge .etag','project');
      assert.equal(await l('#peek').getAttribute('data-side'),'left');
      await click(command('all'));
      await l('#projectPicker input').waitFor();
      await esc();await go('folder');
      await open('.shortcut[data-source=photo]','board');
      await click(command('take'));
      await l('#folderQuery').waitFor();
      assert.match(await l('#previewPane').innerText(),/仅关联原件/);
      await esc();await go('folder');
      console.log('Tab preview vs. switch, edge, all projects and file association passed');
    }
    await restart();
    // Part 2. Opposite edge, manual controls, feedback round trip.
    {
      const left=await rect('#manager');
      const grip=await at('.window-bar',.37,.41);
      const dx=1440-left.width-left.x-36;
      await drag(grip,{x:grip.x+dx,y:grip.y});
      const right=await rect('#manager');
      assert.ok(Math.abs(right.x-left.x-dx)<=1);
      await open(tile(5),'file');
      assert.equal(await l('#peek').getAttribute('data-side'),'left');
      const dest=await at(command('pin'));
      await cross(await at(tile(5)),dest,29,21);
      assert.ok(await is('.peek-doc'));
      // Grabbing the header without pinning should pin it automatically.
      const bar=await at('.peek-head',.49,.45);
      await drag(bar,{x:bar.x+105,y:bar.y+100});
      await park();assert.ok(await is('#peek.locked'));
      const pos=await rect('#peek');
      await move(await at('.peek-head'));
      await page.mouse.down();
      await page.evaluate(()=>window.dispatchEvent(new Event('blur')));
      await move({x:970,y:271},4);
      await page.mouse.up();
      assert.deepEqual(await rect('#peek'),pos);
      await click(command('close'));
      await park();assert.equal(await is('#peek'),false);
      await click('.toggle-peek');
      await move(await at(tile(2)));await sleep(510);assert.equal(await is('#peek'),false);
      assert.ok(await is(tile(2)+' .alt-eye'));
      await click(tile(2)+' .alt-eye');await sleep(390);
      assert.ok(await is('#peek.locked'));
      assert.equal(await lastKind(),'text');
      await esc();
      await l(tile(3)).focus();await page.keyboard.press('Space');await sleep(400);
      assert.ok(await is('#peek.locked'));
      assert.equal(await lastKind(),'diagram');
      await esc();assert.ok(await l(tile(3)).evaluate(n=>n===document.activeElement));
      await click('.tools [data-act=menu]');
      await l('#hoverEnabled').check();
      await l('#hoverFollows').uncheck();
      await l('#hoverTime').selectOption('420');
      await esc();await park();
      await move(await at(tile(1)));await sleep(250);assert.equal(await is('#peek'),false);
      await l('#peekMain').waitFor();await l('#peek .follows').waitFor();await sleep(75);const staticBox=await rect('#peekMain');
      await move(await at(tile(1),.76,.28),9);await sleep(210);
      const stationary=await rect('#peekMain');
      assert.ok(['x','y','width','height'].every(k=>Math.abs(stationary[k]-staticBox[k])<.25));
      await park();assert.equal(await is('#peek'),false);
      console.log('Left placement, reverse trip, automatic pin, interrupted drag, manual eye, keyboard and delay passed');
      await l('#quick').fill('电源输入保护与滤波。'.repeat(66));
      await l('#quick').press('Enter');await sleep(350);
      const note='#library article[data-record]';
      await l(note).focus();await page.keyboard.press('Space');await sleep(410);
      assert.ok(await is('#peek.locked'));
      const canClose=await page.evaluate(()=>{
        const panel=document.querySelector('#peekMain');
        panel.scrollTop=panel.scrollHeight;
        const close=panel.querySelector('[data-peek=close]').getBoundingClientRect();
        return panel.scrollTop>0&&document.elementFromPoint(close.x+9,close.y+10)?.closest('[data-peek=close]')!=null;
      });
      assert.ok(canClose);
      await click(command('close'));
      await park();
      await click('.review-buttons [data-act=reset]');
      await click('#sheet [data-act=reset-yes]');await sleep(360);
      await open(tile(1),'board');
      await click(command('pin'));
      const handle=await at('.peek-head');
      await drag(handle,{x:handle.x-54,y:handle.y+42});
      const marked=await rect('#peek');
      await l('#quick').fill('DEMO_ONLY_UNEXPORTED_DRAFT_37');
      await click('#annotate');await sleep(160);
      await drag({x:marked.x+48,y:marked.y+95},{x:marked.x+194,y:marked.y+173});
      await l('.fr-dialog textarea').fill('原型测试 · 图片再大一点');
      await l('.fr-dialog button[type=submit]').click();
      await l('#noteCount').waitFor();
      await click('#notes');await l('.fr-jump').waitFor();
      await click('.fr-jump');
      await l('#peek.locked').waitFor();await sleep(320);
      assert.deepEqual(marked,await rect('#peek'));
      assert.equal(await lastKind(),'board');
      console.log('Long text, reset, pin location and annotation restore passed');
      await click('#notes');
      await l('.fr-jump').waitFor();
      const [download]=await Promise.all([page.waitForEvent('download'),l('.fr-html').click()]);
      const raw=await require('node:fs/promises').readFile(await download.path(),'utf8');
      assert.ok(raw.includes('原型测试 · 图片再大一点'));
      assert.equal(raw.includes('DEMO_ONLY_UNEXPORTED_DRAFT_37'),false);
      // Use an HTML copy of just this generated download, with an independent
      // file URL and profile storage. No desktop or system clipboard involved.
      const dir=await require('node:fs/promises').mkdtemp(path.join(require('node:os').tmpdir(),'shanji-peek-'));
      const copy=path.join(dir,'feedback.html');
      await download.saveAs(copy);
      try {
        await page.goto(pathToFileURL(copy).href); await l('.fr-jump').waitFor();
        await click('.fr-jump');await l('#peek.locked').waitFor();await sleep(350);
        assert.equal(await lastKind(),'board');
        assert.deepEqual(marked,await rect('#peek'));
      } finally {
        await page.goto('about:blank');
        await require('node:fs/promises').unlink(copy);
        await require('node:fs/promises').rmdir(dir);
      }
      console.log('Annotated HTML restored the pinned preview without including a private draft');
    }
    await restart();
    // Part 3. Preserve a draft during interruption and resize.
    {
      await go('folder');
      await open(tile(1),'board');
      await move(await at(tile(1),.65,.80),7);await sleep(225);
      const tracking=await rect('#peekMain');
      await click(command('pin'));await sleep(240);
      const hold=await rect('#peekMain');
      assert.ok(Math.abs(hold.x-tracking.x)<1 && Math.abs(hold.y-tracking.y)<1);
      const handleBar=await at('.window-bar',.34,.45);
      await drag(handleBar,{x:handleBar.x+65,y:handleBar.y+46});
      const afterMove=await rect('#peekMain');
      assert.deepEqual(afterMove,hold);
      const resize=await at('.size-grip',.5,.5);
      const startWidth=(await rect('#manager')).width;
      await drag(resize,{x:resize.x-72,y:resize.y-25});
      assert.ok((await rect('#manager')).width<startWidth-66);
      assert.deepEqual(hold,await rect('#peekMain'));
      const previewBar=await at('.peek-head',.43,.6);
      await drag(previewBar,{x:previewBar.x-69,y:previewBar.y+36});
      for(const [width,height] of [[1152,720],[768,600],[390,844],[1440,900]]){
        await page.setViewportSize({width,height});await sleep(190);
        assert.ok(await is('#peek.locked'),'Dropped a pinned preview after viewport resize');
        const layer=await rect('#peek'),stage=await rect('#stage');
        assert.ok(layer.x>=0 && layer.y>=0 && layer.x+layer.width<=width+1 &&
          layer.y+layer.height<=stage.height+1,'Pinned preview outside the viewport');
      }
      await click(command('close'));
      await l('#peek').waitFor({state:'hidden'});
      // A closing sheet must not discard the next dwell timer.
      await open(tile(3),'diagram');
      await move({x:70,y:50});
      await l('#peek.exiting').waitFor({state:'attached'});
      await open(tile(4),'file');
      await park();assert.equal(await is('#peek'),false);
      await go('shot');
      await l('#capturePick input').fill('宏达商物');
      await l('#capturePick input').evaluate(e=>e.setSelectionRange(1,3));
      await click('#play');await l('#demoPointer').waitFor();
      await sleep(320);await click('#stopPlay');
      assert.equal(await l('#capturePick input').inputValue(),'宏达商物');
      assert.ok(await is('.pick-results.fuzzy'));
      await l('#capturePick input').press('Tab');await l('#capturePick input').press('Enter');
      await l('#toast').waitFor();
      assert.match(await l('#toast').innerText(),/商务/);
      console.log('Independent move and resize, pin stability, exit interruption and resumed import passed');
    }
    // Part 4. Verify every video frame at each virtual desktop size.

    await page.goto('about:blank');await page.goto(html+'#film');
    await page.waitForFunction(()=>!!window.__motionFilm);
    await page.evaluate(()=>document.fonts.ready.then(()=>true));
    for (const [width,height] of [[1440,900],[1280,720],[1152,720],[1024,768],[820,670],[768,600],[720,622],[390,844],[360,720]]){
      await page.setViewportSize({width,height});await sleep(160);
      const results=await page.evaluate(()=>{
        const film=window.__motionFilm;
        let last=null,delta=0,at=0,clipped=0,outside=0,hit=0,minLine=0;
        const box=s=>document.querySelector(s).getBoundingClientRect();
        for(let frame=0;frame<Math.round(film.duration*.03);frame++){
          const t=frame*1000/30;film.seek(t);
          const p=box('#demoPointer'),stage=box('#stage'),list=box('#library');
          const dist=last?Math.hypot(p.x-last.x,p.y-last.y):0;
          if (dist>delta){delta=dist;at=t}
          if (p.x<0||p.x>stage.width||p.y<0||p.y>stage.height)outside++;
          if ((t>920&&t<4100||t>4760&&t<6410||t>12600&&t<15170)&& (p.y+3<list.top||p.y+3>list.bottom))hit++;
          if(t>1860&&t<4030||t>5260&&t<11790||t>13200&&t<15100||t>16610&&t<18500){
            const q=box('#peekMain'),b=box('#peekActions');
            if([q,b].some(v=>v.left<-.1||v.right>stage.width+.1||v.top<-.1||v.bottom>stage.height+.1))clipped++;
          }
          const bar=box('#playLine i');
          if(bar.right+.1<minLine)throw new Error('Playback bar moved backwards');
          minLine=bar.right;last=p;
        }
        return {delta:Math.round(delta),at:Math.round(at),clipped,outside,hit}
      });
      console.log('Film',width,height,JSON.stringify(results));
      assert.equal(results.outside,0);
      assert.equal(results.clipped,0);
      assert.equal(results.hit,0);
      assert.ok(results.delta<65,'Cursor jump');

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
main().catch(err=>{console.error(err);process.exitCode=1});
