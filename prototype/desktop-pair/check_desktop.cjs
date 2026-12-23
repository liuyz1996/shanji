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
  page.setDefaultTimeout(9000);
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
  async function click(s){const p=await at(s);await page.mouse.click(p.x,p.y)}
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
      await page.goto(html);
      await page.waitForFunction(()=>document.querySelector('.is-board img')?.naturalWidth>10);
      await page.evaluate(()=>document.fonts.ready.then(()=>true));await sleep(420);
    }
    await restart();
    console.log('Browser',browser.version(),await page.title());
    // Source-to-folder drag paths. The source rows and targets are the real page elements.
    {
      const row=k=>'.source-row[data-source="'+k+'"]';
      const handle=k=>row(k)+' .src-grip';
      const zone=(id,how)=>'.dest-zone[data-destination="'+id+'"][data-use="'+how+'"]';
      const count=()=>l('#remaining').innerText();
      const ctrl=async(s,k)=>l(s).press(k);
      async function grab(k){
        await move(await at(handle(k)));
        await page.mouse.down();const p=await at(handle(k));
        await move({x:p.x+64,y:p.y-3},6);
        await l('#transferTargets').waitFor();
        await sleep(90);
      }
      async function sendTo(sel){
        await move(await at(sel),10);await sleep(100);await page.mouse.up();await sleep(295);
      }
      assert.equal(await count(),'12');
      await l('#quick').fill('正在编辑宏达门禁');
      await l('#quick').evaluate(e=>e.setSelectionRange(2,4));
      await grab('message');
      await move(await at(zone(6,'data')),10);
      await sleep(250);await snap('movementR');
      await page.mouse.up();await sleep(330);
      assert.equal(await count(),'11');
      assert.equal(await is('#drop'),false);
      assert.match(await l('#toast').innerText(),/门禁.*资料/);
      assert.ok(await is(tile(30)));
      assert.equal(await is(row('message')+'.was-saved'),true);
      await snap('collectedR');
      assert.deepEqual(await l('#quick').evaluate(n=>[n.value,n.selectionStart,n.selectionEnd,document.activeElement===n]),['正在编辑宏达门禁',2,4,true]);
      await click('#toast [data-act=undo]');await sleep(210);
      assert.equal(await count(),'12');assert.equal(await is(tile(30)),false);
      await grab('mail');await sendTo(zone(1,'todo'));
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
      await grab('lock');await sendTo('.dest-search');
      await l('#capturePick input').waitFor();
      const y0=(await rect('#capturePick input')).y;
      await l('#capturePick input').fill('宏达商物');await sleep(200);
      const y1=(await rect('#capturePick input')).y;assert.ok(Math.abs(y1-y0)<1,'Moving query field');
      await ctrl('#capturePick input','Tab');await ctrl('#capturePick input','Enter');await sleep(140);
      assert.match(await l('#toast').innerText(),/宏达.*商务/);
      await grab('bom');await sendTo('#sourceFoot');
      assert.equal(await is('#drop'),false);assert.equal(await count(),'9');
      console.log('Drag, transfer, route, todo, PDF, cancel, undo and text selection passed.');
    }
    await restart();
    // Shared data, hotkey gestures, selected text, docking and batch undo.
    {
      const modename=n=>'#scenes [data-act="manager-'+n+'"]';
      const mode=async(n)=>{await click(modename(n));await sleep(290)};
      const source=key=>'.source-row[data-source="'+key+'"]';
      const summary=()=>l('#previewPane').innerText();
      const field='#capturePick input';
      const prompt=()=>l(field).waitFor();
      const keyPick=async(s)=>{
        await page.keyboard.down('Alt');
        try{await click(s)}finally{await page.keyboard.up('Alt')}
        await prompt();await sleep(200);
      };
      const mini=()=>is('#manager .mini-rows');
      const heading=()=>l('.project-name b').innerText();
      const count=()=>l('#remaining').innerText();
      const near=async(s,r)=>{const b=await rect(s);assert.ok(b&&Math.abs(b.x-r.x)<1&&Math.abs(b.y-r.y)<1,'Drift '+s+' '+JSON.stringify(b)+' vs '+JSON.stringify(r))};
      const manager=await rect('#manager');
      const feed=await rect('#sourceApp');
      assert.ok(manager.x>feed.x+feed.width);
      await l('#quick').fill('原来的图纸草稿');
      await click('.tools [data-act=min]');await sleep(320);
      assert.ok(await mini());assert.ok(await is('#draftPage'));
      assert.ok((await rect('#manager')).width<manager.width*.6);
      assert.equal(await l('#quick').inputValue(),'原来的图纸草稿');
      const start=await at('.window-bar',.365,.38);const first=await rect('#manager');
      await drag(start,{x:start.x-81,y:start.y-37});
      const placed=await rect('#manager');
      assert.ok(Math.abs(first.x-placed.x-81)<1);
      await mode('big');await near('#manager',manager);
      await mode('mini');await near('#manager',placed);
      await l('#draft').fill('青禾照明方案仍在编辑');
      await l('#draft').evaluate(n=>n.setSelectionRange(2,6));
      const getText=()=>l('#draft').evaluate(n=>[document.activeElement===n,n.selectionStart,n.selectionEnd,n.value]);
      await keyPick(source('message')+' .sample-text');
      assert.match(await summary(),/12V/);
      assert.ok(await mini());
      await l(field).fill('宏达商物');await page.keyboard.press('Tab');await page.keyboard.press('Enter');
      assert.match(await l('#toast').innerText(),/商务/);
      assert.deepEqual(await getText(),[true,2,6,'青禾照明方案仍在编辑']);
      assert.equal(await heading(),'门禁');await near('#manager',placed);
      await click('#toast [data-act=undo]');await sleep(150);assert.equal(await count(),'12');
      await l('#draft').focus();await l('#draft').evaluate(n=>n.setSelectionRange(2,6));
      await keyPick('#draft');assert.match(await summary(),/照明方案/);
      await esc();assert.deepEqual(await getText(),[true,2,6,'青禾照明方案仍在编辑']);
      await l(source('message')+' .sample-text').evaluate(n=>{
        const node=n.firstChild;const s=node.textContent.indexOf('12V');
        window.getSelection().setBaseAndExtent(node,s,node,s+3);
      });
      await keyPick(source('message')+' .sample-text');
      assert.equal(await l('.incoming-summary p').innerText(),'12V');
      await click('.window-bar');await sleep(200);assert.equal(await is('#drop'),false);await near('#manager',placed);
      await page.evaluate(()=>getSelection().removeAllRanges());
      console.log('Full, mini, independent placement, Alt+left-click, exact selection, focus, outside click and undo passed.');
      await click('#multi');await sleep(85);await click(source('mail'));await click(source('pdf'));
      await click('#takeMany');await prompt();assert.match(await summary(),/一起收取 2/);
      await l(field).fill('宏达门禁');await page.keyboard.press('Enter');await sleep(160);
      assert.equal(await count(),'10');
      assert.match(await l('#toast').innerText(),/2 条/);
      assert.equal(await page.locator('.mini-rows .mini-item').count(),9);
      await click('#toast [data-act=undo]');await sleep(170);
      assert.equal(await count(),'12');
      await keyPick(source('shot')+' .src-heading');
      assert.ok(await is('.polaroid img'));await click('.polaroid');await l('#loupe img').waitFor();
      await esc();await sleep(175);await esc();
      await click('.tools [data-act=min]');await sleep(200);assert.ok(await is('#edge'));
      assert.equal(await l('#edge').getAttribute('data-side'),'right');
      await keyPick(source('mail')+' .sample-text');await esc();assert.ok(await is('#edge'));
      await click('.etag[data-id="6"]');await sleep(290);assert.ok(await mini());await near('#manager',placed);
      const dragStart=await at(source('mail')+' .src-grip');await move(dragStart);await page.mouse.down();
      await move({x:dragStart.x+72,y:dragStart.y},6);
      await l('.dest-zone[data-destination="6"]').first().waitFor();
      await move(await at('.dest-zone[data-destination="6"][data-use="star"]'),12);
      await snap('miniDrag');await page.mouse.up();await sleep(230);
      assert.match(await l('#toast').innerText(),/收藏/);
      await click('.category [data-id=star]');await sleep(170);
      assert.match(await l('#library').innerText(),/周五前寄出/);
      await click('.tools [data-act=manager-big]');await sleep(300);
      assert.match(await l('#library').innerText(),/周五前寄出/);
      console.log('Batch + undo, screenshot zoom, docked hotkey, mini drop to favorite, shared large view passed.');
    }
    await restart();
    // Unsubmitted edits, placement and annotation restore across modes.
    {
      const mode=async(m)=>{await click('#scenes [data-act=manager-'+m+']');await sleep(310)};
      const act=async(m)=>{await click('.window-bar [data-act='+m+']');await sleep(300)};
      const same=async(a)=>{const b=await rect('#manager');assert.ok(Math.abs(b.x-a.x)<1&&Math.abs(b.y-a.y)<1,JSON.stringify([a,b]))};
      await click(tile(2));await l('#edit-title').fill('编辑中的内容，请保留');
      await mode('mini');
      assert.equal(await l('#edit-title').inputValue(),'编辑中的内容，请保留');
      await mode('big');assert.equal(await l('#edit-title').inputValue(),'编辑中的内容，请保留');
      await esc();await sleep(300);
      await act('min');
      const h=await at('.window-bar',.39,.46);await drag(h,{x:h.x-110,y:h.y+28});
      const moved=await rect('#manager');await act('min');
      await click('.etag[data-id="6"]');await sleep(230);await same(moved);
      const handle=await at('.window-bar',.4,.55);
      await drag(handle,{x:handle.x+210,y:handle.y});
      assert.ok(await is('#edge'));
      await click('.etag[data-id="6"]');await sleep(205);
      assert.ok((await rect('#manager')).x>992);
      console.log('Unsubmitted edit, edge and window positions passed.');
      await page.keyboard.down('Alt');
      await click('.source-row[data-source=message] .src-grip');
      await page.keyboard.up('Alt');
      const f='#capturePick input';
      await l(f).fill('宏达商物');await sleep(210);
      const area=await rect('.pick-results');
      await click('#annotate');await sleep(150);
      await drag({x:area.x+24,y:area.y+25},{x:area.x+170,y:area.y+78});
      await l('.fr-dialog textarea').fill('确认悬浮状态下输入内容');
      await l('.fr-dialog button[type=submit]').click();
      await sleep(160);await esc();await sleep(260);
      if(await is('#drop'))await esc();
      await mode('big');await click(project(1));await sleep(185);
      assert.equal(await l('.project-name b').innerText(),'智能照明');
      await click('#notes');await l('.fr-jump').waitFor();
      await click('.fr-jump');await sleep(500);
      assert.equal(await l('.project-name b').innerText(),'门禁');
      assert.ok(await is('.mini-item'));
      assert.ok(await is('#drop'));
      assert.equal(await l(f).inputValue(),'宏达商物');
      console.log('Compact annotation restored correct project and picker after switching to another project.');
      await page.goto('about:blank');await page.goto(html);await sleep(490);
      await mode('mini');
      await click('.source-row[data-source=message] .take-source');await l(f).fill('宏达商务');
      await l(f).press('Enter');await click('#toast [data-act=view-saved]');await sleep(200);
      for(const w of [1440,1280,1024,768,390]){
        await page.setViewportSize({width:w,height:800});await sleep(200);
        const marks=await page.evaluate(()=>Array.from(document.querySelectorAll('.file-tab b')).map(n=>[n.textContent,n.scrollWidth,n.clientWidth]));
        console.log(w,JSON.stringify(marks));
        assert.ok(marks.every(a=>a[1]<=a[2]+1));
        assert.ok(marks.some(a=>a[0].includes('门禁'))&&marks.some(a=>a[0].includes('商务')));
      }
    }
    await restart();
    // Large, compact and quick on a desktop or a narrow screen.
    {
      for(const [w,h] of [[1920,1080],[1600,1000],[1440,900],[1366,768],[1280,720],[1152,720],[1024,700],[900,700],[768,600],[680,620],[390,844],[360,720],[320,680]]){
        await page.setViewportSize({width:w,height:h});await sleep(140);
        const res=await page.evaluate(()=>{
          const el=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
          const box=n=>n.getBoundingClientRect();
          const visible=n=>n.getClientRects().length && getComputedStyle(n).visibility!=='hidden';
          const c=s=>el(s).click(),out=[];
          const test=(label)=>{
            for(const n of all('#manager,#sourceApp,#manager .category,#drop,#capturePick .pick-foot,#capturePick .pick-results,#manager .project-tabs,#manager .tools,#manager .window-bar,.taskbar button,#takeMany,#multi,#previewPane,#manager #quick')){
              if(!visible(n))continue;
              const r=box(n),where=n.id||n.className||n.dataset?.act,limit=box(el('#stage')).bottom;
              if(r.left< -1||r.right>innerWidth+1||r.top< -1||r.bottom>(n.closest('footer.taskbar')?innerHeight:limit)+1)out.push([label,where,Math.round(r.x),Math.round(r.y),Math.round(r.right),Math.round(r.bottom)]);
            }
          };
          for(const mode of ['big','mini']){
            c('#scenes [data-act=manager-'+mode+']');
            for(const a of document.getAnimations())a.finish();
            test(mode);
            for(const key of ['message','shot','bom']){
              c('.source-row[data-source='+key+'] .take-source');test(mode+'-'+key);document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));
            }
          }
          return out;
        });
        assert.deepEqual(res,[],'Overflow under '+w+' px');console.log('Layout',w,h,'passed');
        if(w===768||w===390){await sleep(260);await snap('clip'+w)}
      }
    }
    // All 588 frames of the built-in tour at five viewport sizes.
    {
     await page.goto('about:blank');await page.goto(html+'#film');await page.waitForFunction(()=>!!window.__motionFilm);
     await page.evaluate(()=>document.fonts.ready.then(()=>true));await sleep(240);
     for(const [width,height] of [[1440,900],[1200,720],[1024,768],[768,600],[390,844]]){
       await page.setViewportSize({width,height});await sleep(155);
       const traces=await page.evaluate(()=>{
         let maxStep=0,out=0,at=0,last=null,unseen=0,saveText,first,second,late;
         const $=s=>document.querySelector(s),box=s=>$(s).getBoundingClientRect();
         for(let i=0;i<588;i++){
           const t=i/30*1000;window.__motionFilm.seek(t);
           const p=box('#demoPointer'),rect=box('#stage');
           if(p.y+3<0||p.y+3>rect.height||p.x+4<0||p.x+4>rect.width)out++;
           if(last){const step=Math.hypot(p.x-last.x,p.y-last.y);if(step>maxStep){maxStep=step;at=Math.round(t)}}
           if(!$('#manager')?.offsetWidth||!$('#sourceApp')?.offsetWidth)unseen++;
           if(i===144)first=$('#library [data-record="30"]')?.innerText?.slice(-25);
           if(i===355)saveText=$('#capturePick .demo-choice')?.innerText;
           if(i===386)second=$('#toast')?.innerText?.slice(0,28);
           if(i===465)late=$('#peekMain')?.innerText?.includes('照明样板需要两套');
           last=p;
         }
         return [Math.round(maxStep),at,out,unseen,saveText,first,second,late];
       });
       console.log(width,JSON.stringify(traces));
       assert.ok(traces[0]<75 && traces[2]===0 && traces[3]===0,'Illustrated pointer or workspace bounds');
       assert.equal(traces[4],'待办');assert.match(traces[5],/12V/);
       assert.match(traces[6],/青禾.*待办/);assert.ok(traces[7]);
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
main().catch(err=>{console.error(err);process.exitCode=1});
