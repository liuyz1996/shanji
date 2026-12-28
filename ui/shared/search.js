/* Offline desktop search, derived from the frozen quick-capture matcher. Inputs always remain editable.
 * A category owns its parent, so a suggestion never changes the destination by itself. */
globalThis.ProjectSearch = (() => {
  'use strict';
  const clean = text => text.normalize('NFKC').toLowerCase().trim().replace(/\s+/g, ' ');
  const compact = text => clean(text).replace(/[\s·/\\_›>\-]/g, '');
  const han = c => /\p{Script=Han}/u.test(c);
  const suffix = /(科技|电子|电器|制造|光电|电气|技术|实业|智能|照明)$/;
  const pyOptions = {type:'array', toneType:'none', v:true};
  function units(value, start=0) {
    const chars = Array.from(value);
    const sounds = pinyinPro.pinyin(value, pyOptions);
    return chars.map((c,i) => {
      const ch = compact(c);
      const py = han(c) ? (sounds[i] || ch) : ch;
      return {ch, py, pos:start+i, han:han(c)};
    }).filter(u => u.ch);
  }

  function project(id, parent, name, number, color) {
    const prefix = parent ? parent.label + ' / ' : '';
    const label = prefix + name;
    const p = {id, parent, name, label, number:String(number).padStart(3,'0'),
               chars:Array.from(label), color};
    p.path = [...(parent?.path || []), p];
    const long = units(name, Array.from(prefix).length);
    const short = parent ? name : name.replace(suffix, '');
    p.own = [long];
    if (short !== name && compact(short).length >= 2) p.own.push(long.slice(0, units(short).length));
    // Each alias keeps the original positions for marking the full path in the UI.
    p.routes = (parent?.routes || [[]]).flatMap(route => p.own.map(level => [...route, level]));
    return p;
  }

  // This is a suggestion tier, never an exact rewrite of the entered name.
  function nearSyllables(py) {
    const set = new Set();
    for (const [a,b] of [['zh','z'],['ch','c'],['sh','s'],['l','n']]) {
      if (py.startsWith(a)) set.add(b + py.slice(a.length));
      else if (py.startsWith(b)) set.add(a + py.slice(b.length));
    }
    for (const variant of [py,...set]) {
      if (/[aei]ng$/.test(variant)) set.add(variant.slice(0,-1));
      else if (/[aei]n$/.test(variant)) set.add(variant+'g');
    }
    return set;
  }

  // Consume each Han character as a character, a full syllable, or its initial.
  // A partly typed final syllable also matches, e.g. "宏达sha".
  function run(line, from, word, fuzzy) {
    const seen = new Map();
    function next(i, at) {
      if (at === word.length) return {end:i, cost:0};
      if (i === line.length) return null;
      const slot = i * (word.length+1) + at;
      if (seen.has(slot)) return seen.get(slot);
      const unit = line[i], key = word[at];
      let best = null;
      function offer(count, cost) {
        const tail = next(i+1, at+count);
        if (tail && (!best || tail.cost+cost < best.cost))
          best = {end:tail.end, cost:tail.cost+cost};
      }
      if (unit.ch === key.ch) offer(1,0);
      else if (unit.han && key.han && fuzzy) {
        if (unit.py === key.py) offer(1,40);
        else if (nearSyllables(unit.py).has(key.py)) offer(1,55);
      } else if (unit.han && !key.han) {
        const rest = word.slice(at).map(k=>k.ch).join('');
        const py = unit.py;
        if (rest.startsWith(py)) offer(py.length,1);
        if (rest.length>1 && py.startsWith(rest)) offer(rest.length,3);
        if (key.ch === py[0]) offer(1,2);
        if (fuzzy) for (const alt of nearSyllables(py)) {
          if (rest.startsWith(alt)) offer(alt.length,50);
        }
      }
      seen.set(slot,best);
      return best;
    }
    return next(from,0);
  }

  function oneEdit(a,b) {
    if (Math.abs(a.length-b.length)>1 || a===b) return false;
    if (a.length>b.length) return oneEdit(b,a);
    let k=0;
    while (k<a.length && a[k]===b[k]) k++;
    if (a.length!==b.length) return a.slice(k)===b.slice(k+1);
    return a.slice(k+1)===b.slice(k+1) ||
      (a[k]===b[k+1] && a[k+1]===b[k] && a.slice(k+2)===b.slice(k+2));
  }

  function routeVariants(levels) {
    const leaf = levels.at(-1);
    const variants = [{line:levels.flat(),suffix:leaf.length,skip:0}];
    if (levels.length === 1) return variants;
    // Prefix followed by an interior word of the product name.
    const stem = levels.slice(0,-1).flat();
    for (let i=1; i<leaf.length; i++) {
      variants.push({line:stem.concat(leaf.slice(i)),suffix:leaf.length-i,skip:10});
    }
    // "宏达合同" also finds "宏达 / 商务 / 合同" below direct matches.
    for (let i=1; i<levels.length-1; i++) {
      variants.push({line:levels.slice(0,i).flat().concat(leaf),suffix:leaf.length,skip:16});
    }
    return variants;
  }

  function crossesAlias(ctx, from, leafStart, skip) {
    if (!ctx.initials) return false;
    if (from>0 && from+1===leafStart) return true;
    const {own} = ctx.root;
    return !skip && !ctx.depth && own.length>1 && ctx.firstLength===own[0].length &&
      from===own[1].length-1;
  }

  function scoreVariant(ctx, variant, best) {
    const {line,suffix,skip} = variant;
    const leafStart = line.length - suffix;
    for (let from=0; from<(skip ? leafStart : line.length); from++) {
      if (crossesAlias(ctx,from,leafStart,skip)) continue;
      const found=run(line,from,ctx.word,ctx.fuzzy);
      if (!found || (skip && found.end<=leafStart)) continue;
      const complete = !skip && found.end===line.length && (from===0 || from===leafStart);
      const score = (complete?130:65) + (from===0?6:0) - skip - found.cost;
      if (!best || score>best.score) best = {
        score, exact:complete && found.cost===0, code:false,
        hits:line.slice(from,found.end).map(u=>u.pos)
      };
    }
    return best;
  }

  function repair(levels, literal, word) {
    // Repair one missing, substituted or transposed letter, never a new short term.
    const roman = /^[a-z]{5,}$/.test(literal);
    if (!roman && !(levels.at(-1).length>=3 && word.length>=3 && word.every(t=>t.han))) return null;
    for (const line of [levels.flat(),levels.at(-1)]) {
      const key = line.map(t=>roman?t.py:t.ch).join('');
      if (oneEdit(literal,key)) return {score:36,hits:line.map(t=>t.pos),code:false,exact:false};
    }
    return null;
  }

  function matchPart(p, word, depth, fuzzy) {
    const literal = word.map(t=>t.ch).join('');
    if (/^\d+$/.test(literal) && p.number.includes(literal))
      return {score:p.number===literal?200:35, code:true, exact:p.number===literal, hits:[]};
    const initials = word.length===2 && word.every(u=>!u.han);
    let best = null;
    for (const route of p.routes) {
      const levels = route.slice(depth);
      const ctx = {word,depth,fuzzy,initials,root:p.path[0],firstLength:levels[0].length};
      for (const variant of routeVariants(levels)) {
        best = scoreVariant(ctx,variant,best);
      }
      if (fuzzy && !best) best = repair(levels,literal,word);
    }
    return best;
  }

  // Prefixes are based on literal names or their explicit short forms, never guesses.
  function prefixOf(name, p) {
    for (const form of p.own) {
      const prefix=form.map(u=>u.ch).join('');
      let typed='', end=0;
      for (const c of name) {
        end+=c.length;
        typed+=compact(c);
        if (typed.length>=prefix.length) break;
      }
      if (typed===prefix) {
        const tail=name.slice(end);
        return {p,tail,rest:tail.replace(/^[\s/\\›>·_-]+/,'').trim(),length:prefix.length};
      }
    }
    return null;
  }

  function planCreation(raw, projects, scope) {
    const value=raw.trim();
    if (!compact(value)) return null;
    // Only a literal, unambiguous prefix can put a new category under an existing one.
    // "hd" alone must not decide which of two customers receives a new child.
    let parent=scope, name=value;
    while (name) {
      const candidates=[];
      for (const p of projects) {
        if (p.parent!==parent) continue;
        const hit=prefixOf(name,p);
        if (!hit) continue;
        if (!compact(hit.rest)) return null;
        // A leaf such as “商务” is not automatically a parent for “商务部”.
        if (p.parent && !projects.some(node=>node.parent===p) && !/^[\s/\\›>]/.test(hit.tail)) continue;
        candidates.push(hit);
      }
      candidates.sort((a,b)=>b.length-a.length);
      if (!candidates.length || candidates[0].length===candidates[1]?.length) break;
      parent=candidates[0].p;
      name=candidates[0].rest;
    }
    return {name,parent,label:parent?parent.label+' / '+name:name};
  }

  function search(projects, raw, scope, preferred) {
    if (scope) {
      const roots=projects.filter(p=>!p.parent).map(p=>prefixOf(raw,p))
        .filter(Boolean).sort((a,b)=>b.length-a.length);
      const first=roots[0];
      if (first && first.p!==scope.path[0]) {
        return {matches:[],draft:null,conflict:first.p};
      }
      // A pasted full path inside a locked search must not duplicate its prefix.
      if (first) raw=first.rest;
      else if (/[a-z]/i.test(raw)) {
        // A pasted romanized path can name an already locked customer too.
        const whole=search(projects,raw,null,preferred);
        const prefixed=whole.matches.filter(m=>m.hits.has(0) && m.hits.has(1) && m.p.parent);
        const inside=prefixed.filter(m=>m.p.path.includes(scope));
        if (inside.length) {
          // A spelling suggestion must leave the exact input available for Enter.
          const draft=whole.fuzzy ? planCreation(raw,projects,scope) : null;
          return {...whole,matches:inside,draft};
        }
        if (prefixed.length && prefixed.every(m=>m.p.path[0]!==scope.path[0]))
          return {matches:[],draft:null,conflict:prefixed[0].p.path[0]};
      }
      for (const level of scope.path.slice(1)) {
        const repeated=prefixOf(raw,level);
        if (repeated)raw=repeated.rest;
      }
      if (!raw) return {matches:[{p:scope,hits:new Set(),exact:true}],draft:null};
    }
    const parts = clean(raw).split(' ').map(s=>units(s)).filter(a=>a.length);
    const depth=scope?.path.length || 0;
    const pool = projects.filter(p=>!scope || (p!==scope && p.path[depth-1]===scope));
    const priority = id => preferred.includes(id)?preferred.indexOf(id):1000;
    const rank = fuzzy => {
      const found=[];
      for (const p of pool) {
        const matches = parts.map(word=>matchPart(p,word,depth,fuzzy));
        if (matches.some(m=>!m)) continue;
        found.push({p, hits:new Set(matches.flatMap(m=>m.hits)), code:matches.some(m=>m.code),
                    score:matches.reduce((s,m)=>s+m.score,0), exact:matches.length===1 && matches[0].exact});
      }
      return found.sort((a,b)=>b.score-a.score || a.p.path.length-b.p.path.length ||
        priority(a.p.id)-priority(b.p.id) || a.p.id-b.p.id);
    };
    let matches=parts.length ? rank(false) : [];
    let fuzzy=false;
    if (!matches.length && parts.reduce((n,s)=>n+s.length,0)>1) {
      matches=rank(true);
      fuzzy=!!matches.length;
    }
    const draft=matches.some(m=>m.exact) ? null : planCreation(raw,projects,scope);
    return {matches,draft,fuzzy};
  }

  return {project, search, compact};
})();
