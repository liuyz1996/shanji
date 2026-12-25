// Only local fixtures in the disposable profile created by check_browser.
const assert=require('node:assert/strict');
const run=require('./check_browser.cjs');

async function exercise({page,l,is,click,sleep,esc,restart,snap}){
  const source=key=>'.source-row[data-source="'+key+'"]';
  const multi=async(...keys)=>{
    await click('#multi');
    for(const key of keys)await click(source(key));
  };
  const chosen=()=>page.locator('.source-row.chosen-source').evaluateAll(nodes=>nodes.map(n=>n.dataset.source).sort());
  const quick='#scenes [data-act=manager-quick]';
  const query=l('#capturePick input');
  const save=async(name,press='Enter')=>{
    await query.fill(name);await query.press(press);
    await l('#drop').waitFor({state:'hidden'});
    await sleep(100);
  };
  const toast=()=>l('#toast').innerText();
  const count=()=>l('#remaining').innerText();
  const undo=async()=>{await click('#toast [data-act=undo]');await sleep(150)};
  const alt=async key=>{
    await page.keyboard.down('Alt');
    try{await click(source(key)+' .src-heading','right')}finally{await page.keyboard.up('Alt')}
    await query.waitFor();
  };

  // Bottom entry and selection footer must collect exactly the same set.
  await multi('mail','pdf');
  assert.match(await l(quick).innerText(),/2/);
  await click(quick);await query.waitFor();
  assert.match(await l('.batch-toggle').innerText(),/2 条.*2 家客户/);
  await click('.batch-toggle');await l('.bundle-review').waitFor();
  const selection=await l('.bundle-review').innerText();
  assert.match(selection,/青禾电器/);assert.match(selection,/宏达科技/);
  assert.match(selection,/12V 电源原理图/);assert.match(selection,/样板寄送/);
  assert.doesNotMatch(selection,/重新报价/);
  await snap('batch-review');
  await query.fill('青禾照明');
  await click('.batch-only[aria-label*="青禾"]');
  assert.equal(await query.inputValue(),'青禾照明');
  await query.press('Enter');await sleep(150);
  assert.match(await toast(),/青禾.*资料/);
  assert.deepEqual(await chosen(),['pdf']);assert.equal(await count(),'11');
  await click('#takeMany');await save('宏达商务');
  assert.deepEqual(await chosen(),[]);assert.equal(await count(),'10');
  console.log('Quick launch, mixed clients, separate collection and preserved choices passed');

  await restart();await multi('mail','pdf');
  await alt('message');await esc();
  assert.equal(await count(),'12');
  assert.deepEqual(await chosen(),['mail','pdf']);
  await alt('message');await save('宏达门禁');
  assert.deepEqual(await chosen(),['mail','pdf']);
  await alt('mail');await save('青禾照明');
  assert.deepEqual(await chosen(),['pdf']);
  assert.equal(await count(),'10');
  console.log('Cancelled and confirmed Alt+right click preserve unsubmitted selections');

  await restart();await multi('mail','pdf');
  await click('#takeMany');await click('.batch-toggle');
  await click('.batch-omit[aria-label*="原理图"]');await esc();
  assert.deepEqual(await chosen(),['mail','pdf']);
  await click(quick);await query.waitFor();
  assert.equal(await query.inputValue(),'');
  await click('.batch-toggle');await l('.bundle-review').waitFor();
  assert.equal(await page.locator('.batch-item').count(),2);
  await click('[data-purpose=todo]');
  assert.ok(await is('[data-purpose=todo][aria-pressed=true]'));
  assert.equal(await count(),'12');
  await click('#capturePick .pick-row[data-id="6"] .pick-name');
  await l('#drop').waitFor({state:'hidden'});
  assert.match(await toast(),/门禁.*2 条待办/);
  await click('#toast [data-act=reroute]');await click('.batch-toggle');
  assert.equal(await is('.batch-omit'),false);
  await save('恒大商务');assert.match(await toast(),/恒大.*2 条待办/);
  await undo();assert.match(await toast(),/门禁/);
  await undo();assert.equal(await count(),'12');
  console.log('Cancelled review, cross-customer quick capture, correction and undo passed');

  await restart();
  const records=()=>page.locator('#library [data-record]').count();
  const before=await records();
  await click(source('message')+' .take-source');await save('宏达门禁');
  for(const part of [' .src-heading',' .take-source']){
    await click(source('message')+part);await l('#sheet').waitFor();
    assert.equal(await is('#drop'),false);
    await esc();await sleep(170);
  }
  assert.equal(await records(),before+1);
  await click(source('message')+' .retake-source');await save('宏达门禁');
  assert.match(await toast(),/未重复收取/);assert.equal(await records(),before+1);
  await multi('message','pdf');await click(quick);await save('宏达门禁');
  assert.equal(await records(),before+2);
  assert.match(await toast(),/跳过重复 1 条/);assert.deepEqual(await chosen(),['message']);
  await undo();assert.equal(await records(),before+1);
  await click('#multi');await click(source('message')+' .retake-source');
  await save('宏达门禁','Control+Enter');
  assert.match(await toast(),/已收为待办/);
  await click('#toast [data-act=reroute]');await click('[data-purpose=data]');
  await query.fill('宏达门禁');await query.press('Enter');
  assert.ok(await is('#drop'));assert.match(await toast(),/已有相同/);await esc();
  await click(source('message')+' .retake-source');await save('青禾照明');
  assert.match(await toast(),/青禾.*资料/);
  console.log('View by default, deliberate repeat, deduplication and alternate routes passed');

  await restart();await click('#scenes [data-act=manager-mini]');await sleep(290);
  for(let pass=0;pass<2;pass++){
    const draft=l('#draft');await draft.fill('请核对导线的线径。');
    await draft.evaluate(n=>n.setSelectionRange(0,6));
    await page.keyboard.down('Alt');
    try{await click('#draft','right')}finally{await page.keyboard.up('Alt')}
    await query.waitFor();await save('宏达门禁');
    assert.match(await toast(),pass===0?/已收为资料/:/未重复收取/);
  }
  console.log('Repeated selected document text at one destination is recognized.');
}
run(exercise).catch(error=>{console.error(error);process.exitCode=1});
