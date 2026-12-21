// Page-local input recognizer. The host passes event timestamps and resets on blur.
globalThis.SJPress = (() => {
  'use strict';
  const modifiers = {Alt:'altKey', Control:'ctrlKey', Shift:'shiftKey', Meta:'metaKey'};

  function create({key='Alt', mode='double', gap=360, hold=520}={}) {
    if (!/^(?:Alt|Control|Shift|F(?:[1-9]|1\d|2[0-4]))$/.test(key) ||
        !['double','hold'].includes(mode) ||
        ![gap,hold].every(ms => Number.isFinite(ms) && ms > 0)) {
      throw new RangeError('Invalid collection shortcut');
    }
    const maxTap = Math.min(300, gap);
    const heldKeys = new Set();
    let press = null, first = null, lastTime = -Infinity;

    function cancel() {
      press = first = null;
      return false;
    }
    function reset() {
      heldKeys.clear();
      lastTime = -Infinity;
      cancel();
    }
    function tick(now) {
      if (!Number.isFinite(now) || now < lastTime) {
        reset();
        return false;
      }
      lastTime = now;
      if (first && now-first.at > gap) first = null;
      return true;
    }
    function identity(e) {
      if (e.code && e.code !== 'Unidentified') return e.code;
      return String(e.key).toLowerCase() + ':' + (e.location || 0);
    }
    function pure(e) {
      return e.key === key && !e.isComposing && e.keyCode !== 229 &&
        !e.getModifierState?.('AltGraph') &&
        !Object.keys(modifiers).some(name => name !== key && e[modifiers[name]]);
    }
    function down(e, now) {
      if (!tick(now)) return false;
      const id = identity(e);
      const alreadyHeld = heldKeys.has(id);
      heldKeys.add(id);
      if (!pure(e) || heldKeys.size !== 1) return cancel();
      if (alreadyHeld || e.repeat) {
        if (!alreadyHeld) cancel();
        return false;
      }
      // A different side starts a new pair. Measure the gap from release to press.
      press = {id, at:now, second:first?.id === id};
      first = null;
      return false;
    }
    function up(e, now) {
      if (!tick(now)) return false;
      const id = identity(e);
      heldKeys.delete(id);
      if (!pure(e) || press?.id !== id || heldKeys.size || e.repeat) return cancel();
      const {at,second} = press;
      press = null;
      if (mode === 'hold') return now-at >= hold;
      if (now-at > maxTap) return false;
      if (second) return true;
      first = {id, at:now};
      return false;
    }
    function pointer(button, now) {
      if (!tick(now)) return false;
      // Consume on any button, including a non-target. The host filters the target.
      const eligible = !!press;
      cancel();
      return eligible;
    }
    function state(now=lastTime) {
      tick(now);
      return {held:!!press, waiting:!!first};
    }
    return {down,up,pointer,reset,state};
  }
  return {create};
})();
