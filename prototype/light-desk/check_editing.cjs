// Exercise the local HTML in the existing temporary, offline Edge profile.
const assert=require('node:assert/strict');
const run=require('./check_browser.cjs');

async function checkEditing({page,l,is,esc,sleep,tile,open,park,restart}){
  const press=async s=>{await l(s).click();await sleep(90)};
  const section=id=>press('.category [data-id="'+id+'"]');
  const action=name=>press('#sheet [data-act="'+name+'"]');
  const title=()=>l('#edit-title').inputValue();
  const save=()=>press('#editor .blue-btn');
  const toast=()=>l('#toast').innerText();
  const taskCount=async()=>Number(await l('.category [data-id=todo] small').innerText());
  const purpose=async how=>{await action('purpose');await action('as-'+how)};
  const note='电源已改为 5V，待确认 <新报价>。';

  await press('.source-row[data-source=message] .take-source');
  await l('#capturePick input').fill('宏达门禁');
  await page.keyboard.press('Enter');
  await press(tile(30));assert.match(await title(),/12V/);
  await l('#edit-title').fill(note);
  await action('purpose');await esc();
  assert.equal(await title(),note);
  assert.equal(await is('.edit-purpose'),false);
  await purpose('todo');
  assert.equal(await title(),note);assert.equal(await is('#timing'),true);
  await l('#timing').selectOption('1');
  await l('#due').fill('周五');
  await purpose('data');await purpose('todo');
  assert.equal(await l('#timing').inputValue(),'1');
  assert.equal(await l('#due').inputValue(),'周五');
  await action('edit-project');await esc();await sleep(100);
  assert.equal(await title(),note);
  await esc();await l('#draftGuard').waitFor();await esc();
  assert.equal(await title(),note);
  await save();await section('todo');
  assert.ok(await is('.task-group[data-g="1"] '+tile(30).replace('#library ','')));
  await l(tile(30)).scrollIntoViewIfNeeded();
  await park();await open(tile(30),'text');
  const preview=await l('#peekMain').innerText();
  assert.ok(preview.includes(note)&&!preview.includes('12V'),preview);
  await press('#peekMain .edit-origin summary');
  assert.match(await l('#peekMain .edit-origin').innerText(),/12V/);
  await esc();await press(tile(30));
  assert.equal(await title(),note);
  await press('#editor .edit-origin summary');
  assert.match(await l('#editor .edit-origin').innerText(),/12V/);
  await purpose('todo');await save();
  assert.ok(await is('.task-group[data-g="1"] [data-record="30"]'));
  await press(tile(30));await l('#edit-title').fill('改为 9V');await save();
  await press('#toast [data-act=undo]');await press(tile(30));assert.equal(await title(),note);await esc();
  console.log('Current text, original, route, undo and task fields stay distinct.');

  await restart();await section('todo');const n=await taskCount();
  await press(tile(10));await purpose('todo');await save();
  assert.ok(await is('[data-record="10"].finished'));assert.equal(await taskCount(),n);
  await press(tile(7));await purpose('star');assert.match(await toast(),/已取消收藏/);
  assert.equal(await taskCount(),n);await esc();
  await l(tile(7)).hover();await press(tile(7)+' [data-act=item-menu]');await action('purpose');await action('as-star');
  assert.match(await toast(),/已加入收藏/);assert.equal(await taskCount(),n);
  await l(tile(10)).hover();await press(tile(10)+' [data-act=item-menu]');await action('purpose');await action('as-todo');
  assert.equal(await taskCount(),n);assert.ok(await is('[data-record="10"].finished'));
  await press(tile(8));await l('#memo').fill('调整样机接口');
  await action('remove');await action('draft-continue');assert.equal(await l('#memo').inputValue(),'调整样机接口');
  await action('close-sheet');await action('draft-save');
  await press(tile(8));assert.equal(await l('#memo').inputValue(),'调整样机接口');await esc();
  await press('.task-group [data-act=new-task]');await l('#taskTitle').fill('尚未保存的待办');
  await page.mouse.click(20,20);await l('#draftGuard').waitFor();
  await action('draft-continue');assert.equal(await l('#taskTitle').inputValue(),'尚未保存的待办');
  await esc();await action('draft-discard');assert.equal(await taskCount(),n);
  console.log('Existing completed tasks, independent favorites and dirty form safeguards passed.');

  await restart();await press(tile(1));await action('purpose');await action('as-todo');
  await l('#edit-title').fill('核对安装尺寸');await save();await section('todo');
  await press(tile(1));assert.equal(await title(),'核对安装尺寸');
  await purpose('data');await save();await section('data');
  assert.match(await l(tile(1)).innerText(),/控制板样机\.png/);
  await press(tile(1));await purpose('todo');assert.equal(await title(),'核对安装尺寸');
  await esc();await action('draft-discard');
  console.log('Linked image name and follow-up title round-trip independently.');

  await restart();await section('history');
  for(const text of ['手动记录 <甲>','手动记录 乙']){
    await l('#quick').fill(text);await l('#quick').press('Enter');await sleep(100);
  }
  await page.locator('.timeline button').nth(1).click();
  assert.match(await l('.history-note').innerText(),/手动记录 <甲>/);await esc();
  await section('data');await press(tile(2));const before=await title();await action('remove');
  await section('history');await press('.timeline button');
  assert.ok((await l('.history-note').innerText()).includes(before));
  assert.match(await l('.history-note').innerText(),/已移除/);
  console.log('Manual history and removed records open their own snapshots.');
}

run(checkEditing).catch(error=>{console.error(error);process.exitCode=1});
