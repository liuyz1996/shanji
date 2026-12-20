"""Offline visual checks using synthetic content and an isolated Qt profile only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import tempfile
from time import monotonic

from render import QApplication, HERE, QTest, Stage

# Include both sides of the CSS layout breakpoints.
VIEWPORTS = (
    (320,568),(360,740),(390,844),(414,896),(600,750),(705,780),(706,750),
    (768,1024),(820,780),(821,768),(960,620),(990,660),(991,768),(1024,768),
    (1189,790),(1190,740),(1191,720),(1280,720),(1366,768),(1440,900),(1920,1080),
)
JS = """
const lookup = s=>document.querySelector(s);
const list = s=>Array.from(document.querySelectorAll(s));
const tap = s=>{
  const target=lookup(s);
  if(!target)throw Error('Missing '+s);
  if(target.disabled)throw Error('Disabled '+s);
  target.click();
};
const box = n=>n.getBoundingClientRect();
const visible = n=>!!n && n.getClientRects().length>0;
const fresh = (id,value)=>{
  const el=$(id);
  el.value=value;
  el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}));
};
const problems=[];
const requireThat=(ok,message)=>{ if(!ok)problems.push(message); };
const inside=(child,container,pad=2)=>{
  const a=box(child),b=box(container);
  return a.left>=b.left-pad && a.top>=b.top-pad && a.right<=b.right+pad && a.bottom<=b.bottom+pad;
};
const avoidOverflow=(el,name)=>{
  if(el.clientWidth && el.scrollWidth>el.clientWidth+2)
    problems.push(name+' x '+el.scrollWidth+' / '+el.clientWidth);
};
const specimenOK=(n,scene)=>{
  const key = n.closest('.tile')?.dataset.theme || 'selected';
  const m = n.querySelector('.mock');
  requireThat(visible(m) && m.classList.contains(scene),key+' wrong scene');
  if(!visible(m))return;
  requireThat(inside(m,n),key+' outside of background');
  avoidOverflow(m,key+' frame');
  if(m.scrollHeight>m.clientHeight+2)problems.push(key+' frame over height');
  for (const x of m.querySelectorAll('.pop,.command,.composer,.itemText,.itemText strong,.answer,.excerpt,.sheetHead,.task,.logbox,.event,.pref,.typebox,.alertbar')){
    avoidOverflow(x,key+' '+x.className);
    if(!inside(x,m))problems.push(key+' escaped: '+x.className);
  }
  requireThat(m.querySelectorAll('svg').length>0,key+' no vector art');
  for (const svg of m.querySelectorAll('svg')){
    if(!svg.childElementCount || box(svg).width<=0 ||
       !Number.isFinite(parseFloat(getComputedStyle(svg).strokeWidth)))problems.push(key+' missing icon');
  }
};
const pageOK=()=>{
  avoidOverflow(document.documentElement,'viewport');
  for (const el of list('main .page:not([hidden]) button,nav button')) {
    if(visible(el)&&!el.closest('.sample') && box(el).width<16)problems.push('small button '+el.textContent.slice(0,15));
  }
};
const boardOK=()=>{
  pageOK();
  const blocks=list('#wall .sample');
  requireThat(blocks.length===(state.two?2:6),'wrong number of themes');
  for (const item of blocks)specimenOK(item,state.scene);
  const sizes=blocks.map(n=>box(n.firstElementChild).width);
  requireThat(Math.max(...sizes)-Math.min(...sizes)<2,'unequal preview widths');
  if(state.flat){
    requireThat(blocks.every(n=>n.firstElementChild.classList.contains('plain')),'material not disabled');
    requireThat(blocks.every(n=>getComputedStyle(n.firstElementChild).boxShadow==='none'),'visible shadow');
  }
};
const fullOK=()=>{
  pageOK();
  requireThat(list('#fullGallery .fullSize').length===3,'missing full-height view');
  for (const surface of list('#fullGallery .fullSize')){
    const quick=surface.classList.contains('quick');
    const size=[surface.offsetWidth,surface.offsetHeight];
    requireThat(size.join('/')===(quick?'372/436':'356/572'),'full dimensions '+size.join('x'));
    requireThat(inside(surface,surface.parentElement),'cropped full-size sample');
    const group=surface.querySelector('.tallList');
    if(group)requireThat(group.scrollHeight<=group.clientHeight+1,'clipped group');
    for (const n of surface.querySelectorAll('.itemText strong,.command,.folderRow,.excerpt,.appbar,.keyrail,.sections span,.pop,.alphaPercent')){
      avoidOverflow(n,'full '+n.className);
      requireThat(inside(n,surface),'outside '+n.className);
    }
  }
};
const dialogOK=()=>{
  const dialog=$('zoom');
  requireThat(dialog.open,'editor did not open');
  avoidOverflow(dialog,'editor');
  requireThat(box(dialog).left>=0 && box(dialog).right<=innerWidth+1,'editor outside viewport');
  requireThat(visible(lookup('#zoom [data-dismiss]')),'no close');
  specimenOK($('bigSample'),state.zoomScene);
  for(const n of list('#zoom .control,#zoom .colorField,#zoom .switcher,#zoom .viewerControls')){
    avoidOverflow(n,'settings '+n.className);
  }
};
"""


class Review:
    def __init__(self, path, directory, strict=True):
        self.stage=Stage(path,1280,800,offscreen=True)
        self.folder=directory
        self.count=Counter()
        self.errors=[]
        self.strict=strict
        self.source=path.name

    def js(self, src):
        return self.stage.js(JS+src)

    def check(self, name, src, label=""):
        errors=self.js(src+";return problems;")
        self.count[name]+=1
        if not errors:
            return
        failure={"test":name,"label":label,"errors":errors[:10]}
        self.errors.append(failure)
        if len(self.errors)<=6:
            print("FAIL",json.dumps(failure,ensure_ascii=False),flush=True)
        if self.strict:
            raise AssertionError(failure)

    def settle(self):
        self.js("""window.__painted=false;
          requestAnimationFrame(()=>requestAnimationFrame(()=>{window.__painted=true}));""")
        until=monotonic()+10
        while monotonic()<until:
            if self.js("return window.__painted"):
                return
            QTest.qWait(18)
        raise RuntimeError("Rendering did not settle")

    def change(self, source):
        self.js(source)
        self.settle()

    def basic(self):
        self.check("source", """
          boardOK();
          requireThat(THEMES.length===6 && SCENES.length===8 && TOKENS.length===16,'missing design specs');
          requireThat(REFERENCES.length===6 && SKETCHES.length===5,'missing reference material');
          requireThat(document.fonts.check('14px Shanji') && Array.from(document.fonts).some(f=>f.status==='loaded'),'font');
          requireThat(list('[id]').length===new Set(list('[id]').map(n=>n.id)).size,'duplicate id');
          requireThat(document.querySelectorAll('input[type=file]').length===0,'unexpected upload field');
          requireThat(performance.getEntriesByType('resource').every(r=>!/^https?:/.test(r.name)),'remote resource');
        """)
        for i in range(6):
            self.check("contrast", """
              const theme=THEMES[%d];
              requireThat(TOKENS.every(([name])=>/^#[a-f0-9]{6}$/i.test(theme[name])),'invalid value');
              const samples=levels(theme).full;
              requireThat(samples.every(([name,value])=>Number.isFinite(value) && value>=4.5),JSON.stringify(samples.filter(c=>c[1]<4.5)));
              requireThat(ratio('#000000','#ffffff')===21 && ratio(theme.base,theme.base)===1,'reference contrast');
            """%i,str(i))
        self.check('button names', """
          for (const n of list('button')) {
            if(visible(n))requireThat(!!(n.getAttribute('aria-label') || n.textContent.trim()),'missing button name');
          }
        """)
        self.change("tap('#pair'); fresh('leftVersion',3);fresh('rightVersion',3)")
        self.check("pair", "boardOK();requireThat(state.left!==state.right,'same options');")
        original=self.js("return [state.left,state.right]")
        self.change("tap('#swap')")
        self.check("swap", "requireThat([state.right,state.left].toString()==="+json.dumps(original)+".toString(),'positions');")
        self.change("tap('#pair');tap('[data-scene=quick]');tap('#wall .tile')")
        self.check("open", "dialogOK();requireThat(state.zoom===0 && state.zoomScene==='quick','wrong selection');")
        self.change("tap('#prev');tap('#next');fresh('zoomScene','remove');tap('[data-tone=extra]')")
        self.check("state colors", """
          dialogOK();requireThat(state.zoom===0 && state.zoomScene==='remove','wrong inspector state');
          requireThat($('swatches').children.length===8,'state color count');
          fresh('hex-risk','aa2366');
          requireThat(editedTheme().risk==='#AA2366' && getComputedStyle(lookup('#bigSample .danger')).color==='rgb(170, 35, 102)','risk color not updated');
          fresh('hex-risk','no');
          requireThat(editedTheme().risk==='#AA2366','bad input accepted');
          $('hex-risk').dispatchEvent(new Event('blur'));
          requireThat($('hex-risk').value==='#AA2366','bad input not restored');
        """)
        self.check("type and contrast controls", """
          tap('[data-tone=basic]');
          fresh('color-accent','#012345');
          fresh('control-line',2.15);
          fresh('control-weight',510);
          fresh('control-size',16);
          fresh('control-alpha',30);
          fresh('control-blur',19);
          fresh('control-radius',8);
          fresh('control-shadow',25);
          const style=getComputedStyle(lookup('#bigSample .mock'));
          requireThat(style.borderRadius==='8px' && style.fontSize==='16px' && style.fontWeight==='510','type or radius');
          requireThat(style.getPropertyValue('--accent').trim()==='#012345','color');
          requireThat(style.getPropertyValue('--line').trim()==='2.15','line');
          requireThat(style.getPropertyValue('--blur').trim()==='19px','blur');
          requireThat(style.getPropertyValue('--shadow').trim()==='25','shadow');
          requireThat($('legibility').classList.contains('caution'),'insufficient contrast not signaled');
          requireThat(!isEdited(1),'leaked into next theme');
          tap('#resetOne');
          requireThat(!isEdited(0) && !$('legibility').classList.contains('caution'),'reset');
        """)
        self.change("fresh('hex-ink','#123456');tap('#zoom [data-dismiss]')")
        self.check("return after edit", """
          requireThat(!$('zoom').open && isEdited(0),'edit not remembered');
          requireThat(!!lookup('#wall .tileName small'),'edited status absent');
          tap('#resetBoard');
          requireThat(palettes.every((_,i)=>!isEdited(i)),'reset all');
        """)
        self.change("tap('[data-page=guide]');fresh('guideVersion',2)")
        self.check("guide", """
          pageOK();requireThat($('guideColors').children.length===TOKENS.length,'missing swatches');
          requireThat($('stateTable').children.length>=8,'visual checklist');
          requireThat($('guideType').textContent.includes('14 px'),'sizes');
          requireThat($('guideColors').textContent.includes(THEMES[2].accent),'wrong theme');
        """)
        self.change("tap('[data-page=sources]')")
        self.check("sources", """
          pageOK();
          const refs=list('#referenceGrid a');
          requireThat(refs.length===12 && refs.every(a=>a.href.startsWith('https://') && a.rel.includes('noreferrer')),'source links');
        """)
        self.change("tap('[data-page=concepts]')")
        for i in range(5):
            self.change(f"$('sketchBar').children[{i}].click()")
            end=monotonic()+6
            while not self.js("return $('conceptImage').complete") and monotonic()<end:
                QTest.qWait(25)
            self.check("concept images","""
              const img=$('conceptImage');
              requireThat(img.complete && img.naturalWidth>1000 && img.naturalHeight>500,'missing image');
              tap('#showImage');
              requireThat($('lightbox').open && $('fullImage').src===img.src,'different asset');
              tap('#lightbox [data-dismiss]');
            """,str(i))
        self.change("tap('[data-page=board]');tap('[data-scene=home]')")

    def tune_limits(self):
        """Check the real CSS minimums and maximums on a neutral document canvas."""
        self.js("""
          const holder=document.createElement('div');
          holder.id='specimen-check';
          holder.style.cssText='width:400px;height:365px;position:fixed;top:0;right:105vw;pointer-events:none';
          document.body.append(holder);
        """)
        for i in range(6):
            for font_size in range(13,17):
                for scene in ('home','quick','menu','remove','undo','todo','prefs','logs'):
                    label=f"{i}/{font_size}/{scene}"
                    self.check("type sizes","""
                      const holder=$('specimen-check'),t=THEMES[%d];
                      const item={...t,size:%d,weight:550,line:2.25,alpha:20,blur:32,radius:26};
                      const specimenNode=specimen(item,'%s');
                      holder.replaceChildren(specimenNode);
                      specimenOK(holder,'%s');
                      const actual=getComputedStyle(specimenNode);
                      requireThat(actual.fontSize===item.size+'px'&&actual.fontWeight==='550','font bounds');
                      requireThat(parseFloat(getComputedStyle(specimenNode.querySelector('svg')).strokeWidth)===2.25,'icon weight');
                      requireThat(actual.borderRadius==='26px','radius');
                      for(const n of specimenNode.querySelectorAll('.itemText strong,.excerpt b,.answer div,.command span,.sections span,.task span,.alphaPercent,.event span')){
                        avoidOverflow(n,n.tagName);
                        const css=getComputedStyle(n);
                        const line=parseFloat(css.lineHeight);
                        if(Number.isFinite(line) && !n.closest('.sections') && !n.classList.contains('alphaPercent'))
                          requireThat(n.clientHeight<line*1.8,'unexpected wrap '+n.textContent);
                      }
                    """%(i,font_size,scene,scene),label)
        self.js("$('specimen-check').remove()")
        self.change("tap('[data-page=full]')")
        for i in range(6):
            for mode in ('menu','remove','undo'):
                self.change(f"tap('[data-theme-index=\"{i}\"]');fresh('overlay','{mode}')")
                self.check("full size panels","fullOK();",f"{i} {mode}")
            self.change(f"palettes[{i}].size=16;palettes[{i}].weight=550;drawFull()")
            self.check("full size large text","fullOK();",str(i))
            self.js(f"palettes[{i}]={{...THEMES[{i}]}}")
        self.change("tap('[data-page=board]')")
        for i in range(6):
            self.change(f"tap('#wall .tile:nth-child({i+1})')")
            for key,expected in (('alpha',20),('alpha',100),('blur',0),('blur',32),
                                 ('line',1.25),('line',2.25),('radius',6),('radius',26),
                                 ('weight',400),('weight',550),('size',13),('size',16),
                                 ('shadow',0),('shadow',32)):
                self.check("range bound","""
                  const key='%s',expected=%s;
                  fresh('control-'+key,expected);
                  requireThat(editedTheme()[key]===expected,'value not applied');
                  requireThat(parseFloat(getComputedStyle(lookup('#bigSample .mock')).getPropertyValue('--'+key))===expected,'sample not updated');
                  if(key==='alpha'&&expected===20)requireThat($('legibility').classList.contains('caution'),'alpha not flagged');
                  dialogOK();
                """%(key,expected),f"{i} {key}={expected}")
            self.change("tap('#resetOne');tap('#zoom [data-dismiss]')")
        for i in range(4):
            self.change(f"tap('#desktops button:nth-child({i+1})')")
            self.check("background on all themes","""
              requireThat(list('#wall .sample').every(n=>n.dataset.wall===state.backdrop),'background mismatch');
              requireThat(list('#desktops button[aria-pressed=true]').length===1,'selection count');
              boardOK();
            """,str(i))
        self.change("tap('#desktops button:first-child')")

    def export_sample(self):
        result=[]
        def on_request(request):
            request.setDownloadDirectory(str(self.folder))
            request.setDownloadFileName("preview-theme.json")
            result.append(request)
            request.accept()

        self.stage.page.profile().downloadRequested.connect(on_request)
        self.change("tap('#wall .tile');fresh('hex-accent','#234567');fresh('control-radius',20);tap('#export')")
        deadline=monotonic()+8
        while monotonic()<deadline and (not result or not result[0].isFinished()):
            QTest.qWait(35)
        self.stage.page.profile().downloadRequested.disconnect(on_request)
        target=self.folder/"preview-theme.json"
        if not result or not target.is_file():
            raise RuntimeError("Local theme export missing")
        obj=json.loads(target.read_text(encoding="utf-8"))
        if (obj.get("colors",{}).get("accent")!="#234567" or len(obj["colors"])!=16 or
                obj.get("appearance",{}).get("radius")!=20 or obj.get("styleId")!="A"):
            raise ValueError("Unexpected exported theme values")
        self.count["offline theme file"]+=1
        self.change("tap('#resetOne');tap('#zoom [data-dismiss]')")

    def widths(self,widths,matrix=False):
        for width,height in widths:
            self.stage.ready(width,height)
            QTest.qWait(55)
            label=f"{width}x{height}"
            self.check("layout", "boardOK();",label)
            if matrix:
                for kind in ("home","quick","menu","remove","undo","todo","prefs","logs"):
                    self.change(f"tap('[data-scene={kind}]')")
                    self.check("specimen layout","boardOK();",label+" "+kind)
            self.change("tap('#flat');tap('#pair')")
            self.check("flat pair", "boardOK();",label)
            self.change("tap('#pair');tap('#flat');tap('[data-scene=home]');tap('#wall .tile')")
            self.check("dialog", "dialogOK();",label)
            self.change("tap('#zoom [data-dismiss]');tap('[data-page=full]')")
            self.check("full window geometry","fullOK();",label)
            self.change("tap('[data-page=guide]')")
            self.check("type page", "pageOK();",label)
            self.change("tap('[data-page=sources]')")
            self.check("reference page","pageOK();",label)
            self.change("tap('[data-page=concepts]')")
            self.check("image page","pageOK();",label)
            self.change("tap('[data-page=board]')")
            print("layout",label,"total",sum(self.count.values()),"failed",len(self.errors),flush=True)

    def end(self, output):
        results={"source":self.source,"deviceScale":self.stage.js("return devicePixelRatio"),
                 "checks":dict(self.count),"total":sum(self.count.values()),"failures":self.errors}
        if output:
            output.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
        print("Device scale",results["deviceScale"],"checks",results["total"],"failures",len(self.errors),flush=True)
        return not self.errors


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page",nargs="?",type=Path,default=HERE/"index.html")
    parser.add_argument("--matrix", action="store_true")
    parser.add_argument("--keep-going",action="store_true")
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="Shanji-Visual-Checks-") as tmp:
        os.environ.update(LOCALAPPDATA=tmp,APPDATA=tmp)
        app=QApplication([])
        runner=Review(args.page,Path(tmp),not args.keep_going)
        try:
            runner.basic()
            runner.export_sample()
            if args.matrix:
                runner.tune_limits()
            runner.widths(VIEWPORTS if args.matrix else (VIEWPORTS[0],VIEWPORTS[7],VIEWPORTS[-3]),args.matrix)
            if not runner.end(args.report):
                raise SystemExit(1)
        finally:
            runner.stage.close()
            app.processEvents()


if __name__=="__main__":
    main()
