'use strict';
const assert = require('node:assert/strict');
require('./press.js');
const {create} = globalThis.SJPress;
const left = {key:'Alt', code:'AltLeft', location:1};
const right = {key:'Alt', code:'AltRight', location:2};
let passed = 0;
function check(label, test) {
  test();
  passed++;
  console.log('OK', label);
}
function tap(p, start, duration=65, event=left) {
  assert.equal(p.down(event,start),false);
  return p.up(event,start+duration);
}
check('one tap stays silent and expires', () => {
  const p = create();
  assert.deepEqual(p.state(),{held:false,waiting:false});
  assert.equal(tap(p,0),false);
  assert.deepEqual(p.state(425),{held:false,waiting:true});
  assert.equal(p.state(426).waiting,false);
});
check('double tap fires exactly on second release, triple starts another pair', () => {
  const p = create();
  assert.equal(tap(p,0),false);
  assert.equal(p.down(left,150),false);
  assert.deepEqual(p.state(),{held:true,waiting:false});
  assert.equal(p.up(left,215),true);
  assert.equal(tap(p,275),false);
  assert.equal(tap(p,415),true);
});
check('tap length and inter-tap boundaries', () => {
  for (const a of [20,300,301]) for (const gap of [20,360,361]) for (const b of [50,300,301]) {
    const p=create();
    assert.equal(tap(p,0,a),false);
    assert.equal(tap(p,a+gap,b),a<=300 && gap<=360 && b<=300);
  }
});
check('slow second tap may begin a fresh pair', () => {
  const p=create();
  assert.equal(tap(p,0),false);
  assert.equal(tap(p,500),false);
  assert.equal(tap(p,660),true);
});
check('hold uses release threshold, ignores auto-repeat', () => {
  for (const ms of [70,519,520,1000]) {
    const p=create({mode:'hold'});
    assert.equal(p.down(left,0),false);
    assert.equal(p.down({...left,repeat:true},ms-10),false);
    assert.equal(p.up(left,ms),ms>=520);
    assert.equal(p.up(left,ms+1),false);
    assert.equal(p.state().waiting,false);
  }
});
check('overlapping modifiers and mixed sides never form a pair', () => {
  const p=create();
  assert.equal(tap(p,0),false);
  assert.equal(tap(p,90,55,right),false);
  assert.equal(tap(p,160,50,right),true);
  p.down(left,300);
  p.down(right,315);
  assert.equal(p.pointer(2,325),false);
  assert.equal(p.up(right,340),false);
  assert.equal(p.up(left,360),false);
  assert.equal(p.state().waiting,false);
});
check('ignore composing keys, AltGraph, extra modifiers and invalid releases', () => {
  for (const flag of [{isComposing:true},{keyCode:229},{key:'AltGraph'},
    {getModifierState:k=>k==='AltGraph'}, {shiftKey:true},{ctrlKey:true},{metaKey:true}]) {
    const p=create();
    tap(p,0);
    assert.equal(tap(p,120,60,{...left,...flag}),false);
    p.down(left,250);
    assert.equal(p.up({...left,...flag},290),false);
    assert.equal(p.state().waiting,false);
  }
});
check('copy, paste, app switch, unrelated shortcuts cancel the whole press', () => {
  for (const key of ['Alt','Control','Shift','F8']) for (const other of ['c','v','Tab','Escape']) {
    const p=create({key});
    tap(p,0,50,{key});
    p.down({key},100);
    p.down({key:other},110);
    assert.equal(p.up({key:other},135),false);
    assert.equal(p.pointer(2,140),false);
    assert.equal(p.up({key},150),false);
    assert.equal(tap(p,180,60,{key}),false);
    assert.equal(tap(p,270,45,{key}),true);
  }
});
check('another key held before the shortcut blocks it until released', () => {
  const p=create({mode:'hold'});
  p.down({key:'a',code:'KeyA'},1);
  p.down(left,20);
  assert.equal(p.pointer(0,700),false);
  p.up({key:'a',code:'KeyA'},710);
  assert.equal(p.up(left,720),false);
  assert.equal(tap(p,800,550),true);
});
check('a pointer press consumes even a fully qualified hold exactly once', () => {
  for (const mode of ['hold','double']) for(const button of [0,1,2,3,4]){
    const p=create({mode});
    tap(p,0);
    p.down(left,120);
    const t = mode==='hold' ? 710 : 155;
    assert.equal(p.pointer(button,t),true);
    assert.equal(p.state().held,false);
    assert.equal(p.pointer(button,t+1),false);
    p.down({...left,repeat:true},t+2);
    assert.equal(p.up(left,t+50),false);
    assert.equal(tap(p,t+70),false);
  }
});
check('mouse between taps cancels pending pair', () => {
  const p=create();
  tap(p,0);
  assert.equal(p.pointer(2,80),false);
  assert.equal(tap(p,120),false);
});
check('reset on blur clears pending taps, held keys and orphan repeats', () => {
  const p=create();
  tap(p,0);
  p.reset();
  assert.equal(tap(p,100),false);
  p.down(left,200);
  p.reset();
  assert.equal(p.up(left,270),false);
  p.down({...left,repeat:true},280);
  assert.equal(p.pointer(0,290),false);
  assert.equal(p.up(left,300),false);
  assert.equal(tap(p,350),false);
});
check('custom thresholds and shortcut keys', () => {
  for (const key of ['Control','Shift','F2','F8','F12','F24']) {
    const p=create({key,gap:110});
    assert.equal(tap(p,0,100,{key}),false);
    assert.equal(tap(p,210,110,{key}),true);
    assert.equal(tap(create({key,mode:'hold',hold:720}),0,720,{key}),true);
  }
});
check('invalid timestamps or configuration cannot commit', () => {
  for(const args of [{key:'Space'},{mode:'single'},{hold:0},{gap:Infinity}]){
    assert.throws(()=>create(args),RangeError);
  }
  const p=create();
  p.down(left,80);
  assert.equal(p.up(left,40),false);
  assert.equal(p.down(left,NaN),false);
  assert.equal(p.pointer(2,200),false);
});
console.log(passed,'press checks passed');
