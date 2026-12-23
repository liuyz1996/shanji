// Translucent tide, drawn once in the local canvas. No external image requests.
function paintBackdrop(){
  const cv=$('#wall');document.body.prepend(cv);
  const w=cv.width=2160,h=cv.height=1440;
  const c=cv.getContext('2d',{alpha:false});
  const linear=(x,y,a,b,colors)=>{
    const g=c.createLinearGradient(x,y,a,b);
    for(const [p,v] of colors)g.addColorStop(p,v);
    return g;
  };
  const halo=(x,y,r,col)=>{
    const g=c.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,col);g.addColorStop(1,col.slice(0,7)+'00');c.fillStyle=g;c.fillRect(0,0,w,h);
  };
  c.fillStyle=linear(0,0,1840,h,[[0,'#e5f5f8'],[.33,'#e9f4f0'],[.64,'#b3dbdc'],[1,'#267f93']]);
  c.fillRect(0,0,w,h);
  halo(1140,75,915,'#ffe7c0e3');halo(1600,260,850,'#f7beaa7d');halo(60,255,920,'#cee9f9d9');
  function curve(d,fill,highlight){
    const p=new Path2D(d);c.fillStyle=fill;c.fill(p);
    if(highlight){c.strokeStyle=highlight;c.lineWidth=1.5;c.stroke(p)}
  }
  curve('M-40 1190C386 915 896 1150 1380 532 S2050 90 2280 -30L2280 1550H-40Z',
      linear(450,1220,1930,-120,[[0,'#b5e3db9c'],[.52,'#54b8bf90'],[1,'#d9f6f0']]),'#fffcfa77');
  curve('M-20 1270C627 980 822 1231 1420 560 S2380 54 2480 30V1540H-20Z',
      linear(1300,1240,1820,13,[[0,'#4487a5'],[.52,'#1b969b'],[.81,'#66c0bc'],[1,'#b5ece8']]),'#f5ffff70');
  halo(2200,200,690,'#0076848f');
  curve('M-80 1005C590 846 1110 1415 1610 756 S2180 232 2390 350V1480H-80Z',
      linear(650,930,1674,1450,[[0,'#daf4eacc'],[.31,'#86d2cd'],[.67,'#1a8d98'],[1,'#115573']]),'#ffffff88');
  curve('M-20 1110C642 832 1110 1495 1742 782C1983 510 2200 447 2310 431L2280 1550H-20Z',
      linear(515,980,1140,1500,[[0,'#e8f7ed'],[.27,'#82d9d1'],[.68,'#299fa4'],[1,'#1b6889']]),'#efffffbb');
  curve('M-120 1270C602 810 1370 1694 1850 883C2110 483 2240 526 2360 501L2320 1590H-120Z',
      linear(650,1450,2010,780,[[0,'#358db7'],[.41,'#0d557b'],[.78,'#104260'],[1,'#147684']]),'#aceaea80');
  curve('M-100 1080C407 1301 1219 1010 1506 1620H-80Z',
      linear(130,1060,210,1540,[[0,'#deffff6e'],[.3,'#6bc6d7'],[1,'#245b96']]),'#f0ffff75');
  halo(200,800,760,'#f3faf5aa');halo(876,1532,583,'#83cbce45');
  const frame=c.getImageData(0,0,w,h),bytes=frame.data;
  let seed=581;
  for(let i=0;i<bytes.length;i+=4){
    seed=(Math.imul(seed,1664525)+1013904223)>>>0;
    const n=(seed/4294967296-.5)*5;
    bytes[i]+=n;bytes[i+1]+=n;bytes[i+2]+=n;
  }
  c.putImageData(frame,0,0);
}
