// Compare serialized rows, including in-place edits. Array blocks start at
// the oldest end so a new import does not renumber every prior block.
window.sjSnapshots = function (width, threshold) {
  const eligible = (cards,events) => width>0 && cards.length+events.length>=threshold;
  function encode(value,clean) {
    const text=JSON.stringify(value);
    if (!clean || !text.includes('img":')) return text;
    return JSON.stringify(value,(key,entry)=>key==='img' ? undefined : entry);
  }
  function blocks(rows,clean) {
    const result=[];
    for (let end=rows.length;end>0;end-=width) {
      result.push(encode(rows.slice(Math.max(0,end-width),end),clean));
    }
    return result;
  }
  function capture(header,cards,events,initial=false) {
    if (!eligible(cards,events)) {
      return encode({...header,items:cards,history:events},true);
    }
    return {
      header:encode(header,true),
      items:blocks(cards,!initial),
      history:blocks(events,!initial)
    };
  }
  function sameBlocks(rows,baseline) {
    return rows.length===baseline.length && rows.every((value,i)=>value===baseline[i]);
  }
  function equal(now,previous) {
    if (now===previous) return true;
    if (!previous || typeof now==='string' || typeof previous==='string') return false;
    return now.header===previous.header && sameBlocks(now.items,previous.items) &&
      sameBlocks(now.history,previous.history);
  }
  function send(store,ticket,now,previous,generation) {
    const base=typeof previous==='object' ? previous : null;
    const delta=(rows,old=[])=>rows.map((s,i)=>s===old[i] ? null : s);
    const raw=JSON.stringify({
      header:JSON.parse(now.header),
      items:delta(now.items,base?.items),
      history:delta(now.history,base?.history)
    });
    store.saveSegments(ticket,generation,raw);
  }
  return {capture,equal,send,eligible};
};
