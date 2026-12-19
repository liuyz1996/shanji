"""Synthetic input shared by interactive Qt checks and the prototype comparison."""

import json
from shanji.desktop.collection_bridge import offers_for

DESKTOP_SAMPLE = """
  shelf.style.setProperty('--panel-w','356px');shelf.style.setProperty('--panel-h','572px');
  projects=['产品研发','客户交付','短视频运营','官网重构','品牌设计','活动执行','会议筹备',
    '渠道合作','用户调研','财务报销',...Array.from({length:40},(_,i)=>'协作项目 '+(i+11))];
  usedIds=[3,4,5];pinnedIds=[0,1,2];project=1;origin='';syncKeys();
  items=[
    {t:'上一版封面.pdf',k:'file',p:1,captureNote:'请保留上一版的蓝底。',sub:'本地文件 · 128 KB',src:'文件'},
    {t:'会场平面图.pdf',k:'file',p:-2,sub:'本地文件 · 86 KB',src:'文件'},
    {t:'确认供应商到场时间',k:'text',p:-2,src:'微信',todo:true,priority:'重要'},
    {t:'确认样稿的色值和字体',k:'text',p:1,src:'邮件',todo:true},
    {t:'封面校样.png',k:'file',p:0,sub:'本地文件 · 620 KB',src:'文件',captureNote:'新版发布页保留蓝底。'},
    {t:'确认短片的字幕和配乐',k:'text',p:2,src:'微信',star:true}
  ].map((v,i)=>({...v,id:i+1,time:'09:30'}));
  serial=7;go(0);el('#toast').hidden=true;
"""


def prepared_draft(store):
    paths = []
    for i, (name, fill, size) in enumerate([
            ("报价单.pdf", b"A", 248), ("报价单.pdf", b"B", 176), ("封面校样.png", b"X", 620)]):
        path = store.folder / "sources" / str(i) / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(fill * (size * 1024))
        paths.append(path)
    return """
      sjDesktop.importText('外发前先换成蓝底再给客户确认。');
      const center=el('#drop .lead').getBoundingClientRect();
      sjDesktop.importFiles({...%s,x:center.x+5,y:center.y+5});
    """ % json.dumps(offers_for(store.references, paths))
