'use strict';
const folders=['#4085ec','#1aae93','#a081e5','#e6a145','#e07185','#6783b7'];

// Fifty selectable destinations, including the customers themselves.
const base = [
 ['宏达科技','智能控制器',18,0],['青禾电器','智能照明',7,1],['恒大电子','门锁主板',26,2],
 ['北辰科技','电源模块',32,3],['云帆制造','蓝牙音箱',23,4],['新锐电子','温控面板',12,5],
 ['宏达科技','门禁'],['宏达科技','商务'],['恒大电子','商务'],
 ['宏达科技','蓝牙音箱',19],['宏达科技','智能门锁',21],['恒大电子','车载充电器',42],
 ['北辰科技','传感器模组'],['科源电气','开关电源'],['青禾电器','新风面板'],
 ['云帆制造','桌面风扇'],['佳联技术','数据采集卡'],['星河科技','智能水杯'],
 ['星河科技','无线充电座'],['海辰电子','门禁电源'],['天泽科技','温湿度计'],
 ['新锐电子','风扇主板'],['天泽科技','远程控制器'],['北辰科技','智能控制器'],
 ['新锐电子','电源适配器'],['朗科智能','家用加湿器'],['佳联技术','测试工装'],
 ['天泽科技','暖风机'],['恒大电子','微型风扇'],['云帆制造','电池管理系统'],
 ['海辰电子','通信模块'],['科源电气','变频驱动板'],['朗科智能','蓝牙耳机'],
 ['青禾电器','控制器二期'],['北辰科技','采购'],['青禾电器','商务'],
 ['云帆制造','结构设计'],['恒大电子','门禁']
];
function makeProjects(){
  const {project}=ProjectSearch;
  const fixed=new Set(base.map(row=>row[2]).filter(Boolean));
  let next=1;
  const code=()=>{while(fixed.has(next))next++;return next++;};
  const customers=new Map();
  const projects=base.map(([client,name,num,color],id)=>{
    if(!customers.has(client)){
      const pos=customers.size;
      customers.set(client,project(base.length+pos,null,client,code(),color??pos%folders.length));
    }
    const parent=customers.get(client);
    return project(id,parent,name,num||code(),parent.color);
  });
  projects.push(...customers.values());
  return projects;
}

const variants={
  A:{name:'就地浮窗',label:'选一句，随手收下',tip:'小窗靠近原话，适合单条消息。'},
  B:{name:'快捷搜索',label:'手留在键盘上',tip:'固定位置搜分类，可用 Alt + 数字直达。'},
  C:{name:'侧边暂存',label:'多条一起整理',tip:'把同一客户的消息、邮件和文件放进一批。'}
};
const sceneNames={chat:'微信',mail:'邮件',files:'文件',doc:'文档'};
const samples=[
  ['chat','林工','宏达科技','09:42','电源从24V改成12V，请按新方案重新报价。','chat',0],
  ['chat','林工','宏达科技','09:44','把修改后的原理图也一起发给我。','chat',0],
  ['chat','王经理','青禾电器','09:46','照明样板亮度再调高一点，周五前寄样。','chat',1],
  ['chat','周工','恒大电子','09:51','门锁主板尺寸不变，接口往左移 2 mm。','chat',2],
  ['mail','电源变更确认','宏达科技','10:06','请以新确认的 12V 方案为准，下周二评审。','mail',0],
  ['mail','样板寄送安排','青禾电器','10:11','照明样板需要两套，附上测试报告。','mail',1],
  ['mail','门禁交期确认','恒大电子','10:13','请在周五前确认门禁主板的首批交期。','mail',2],
  ['files','原理图 · 286 KB','宏达科技','10:18','12V 电源原理图.pdf','doc',0],
  ['files','商务 · 128 KB','宏达科技','10:24','报价单.xlsx','sheet',0],
  ['files','商务 · 124 KB','恒大电子','10:30','报价单.xlsx','sheet',2],
  ['files','样机截图 · 264 KB','青禾电器','10:32','灯具实测.png','picture',1],
  ['doc','智能照明设计方案','青禾电器','','','doc',1]
].map(([scene,title,client,time,text,icon,color],id)=>Object.freeze({id,scene,title,client,time,text,icon,color}));
const draftText='本次室内照明方案采用可调光驱动器。首轮样机已完成光学测试，接下来需要核对亮度和色温。\n\n样板确认后，安排第二轮测试。';
const fixtures=['','宏达','宏达商','宏达商务','宏达商物','宏达法务','hd','hdsw','018','商务','商物','门禁','hd kz','宏达门禁'];
