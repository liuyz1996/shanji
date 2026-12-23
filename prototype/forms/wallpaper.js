// Static, seeded scenery. The illustration is generated once, not a desktop capture.
function paintBackdrop(){
  const cv=$('#wall'), c=cv.getContext('2d',{alpha:false});
  const W=cv.width=2400,H=cv.height=1460;
  let n=20261021;
  const rand=()=>((n=(1664525*n+1013904223)>>>0)/4294967296);
  function gradient(y0,y1,colors){
    const g=c.createLinearGradient(0,y0,0,y1);
    colors.forEach(([stop,color])=>g.addColorStop(stop,color));
    return g;
  }
  c.fillStyle=gradient(0,H,[[0,'#a1c1e4'],[.30,'#cbdef1'],[.48,'#f4eae0'],[.63,'#cbdeec'],[1,'#9fb7d8']]);
  c.fillRect(0,0,W,H);
  const haze=c.createRadialGradient(1808,576,55,1808,576,940);
  haze.addColorStop(0,'#fff2dc');haze.addColorStop(.46,'#fae2d388');haze.addColorStop(1,'#fdd0cc00');
  c.fillStyle=haze;c.fillRect(0,0,W,H);
  const noise=Array.from({length:4096},()=>rand()-.5);
  function h(t){
    const i=Math.floor(t),u=t-i;
    return noise[i%4096]+(noise[(i+1)%4096]-noise[i%4096])*u*u*(3-2*u);
  }
  function clouds(){
    c.save();
    c.filter='blur(28px)';
    for(let i=0;i<60;i++){
      c.beginPath();c.ellipse(rand()*W,90+rand()*660,40+rand()*500,7+rand()*41,-.03,0,Math.PI*2);
      c.fillStyle='rgba(255,255,255,'+(.025+rand()*.14)+')';c.fill();
    }
    c.restore();
  }
  clouds();
  function pine(x,y,z){
    c.beginPath(); c.moveTo(x,y-z);
    for(const side of [1,-1]){
      const points=[];
      for(let i=1;i<=11;i++){
        const ry=y-z+i*z*.088;
        const rx=z*side*(.15+.09*rand())*i/11;
        points.push([x+rx,ry],[x+rx*.26,ry-z*.044]);
      }
      (side===1?points:points.reverse()).forEach(p=>c.lineTo(...p));
    }
    c.closePath(); c.fill();
  }
  function ridge(index,points,top,bottom,rough,trees){
    const arr=[];
    for(let x=0;x<=W;x++){
      const t=x/W*(points.length-1),i=Math.min(Math.floor(t),points.length-2),k=t-i;
      const base=points[i]+(points[i+1]-points[i])*(.18*k+.82*k*k*(3-2*k));
      const f=x+index*301;
      const y=base+rough*(h(f/172)+.58*h(f/72)+.24*h(f/27)+.08*h(f/10)+.052*h(f/3));
      arr.push(y);
    }
    c.fillStyle=gradient(Math.min(...points)-35,Math.max(...points)+185,[[0,top],[1,bottom]]);
    c.beginPath();c.moveTo(0,H);for(let i=0;i<=W;i++)c.lineTo(i,arr[i]);
    c.lineTo(W,H);c.closePath();c.fill();
    if(trees) for(let x=0;x<W;x+=2+rand()*6){
      const height=trees*(.12+rand()**2*1.06)*(.85+.45*h(x/80));
      pine(x,arr[x|0]+height*.09,height);
    }
  }
  ridge(0,[686,595,702,630,726,680,738,604,542,626,565,675,646],'#cfd9e5','#e3e3eb',83,0);
  ridge(1,[644,725,720,840,774,766,723,782,716,667,695,573,640],'#adbed5','#dee1ed',54,0);
  ridge(2,[663,743,787,815,850,878,813,857,840,805,729,762,677],'#92adcb','#d6e0ec',45,0);
  ridge(3,[757,826,920,937,979,922,951,947,900,859,787],'#7396b9','#c2d6e7',40,10);
  ridge(4,[795,887,988,1040,1027,1048,1021,1028,1001,1076,1075],'#698cad','#a5bed7',38,14);
  ridge(5,[1160,1115,1114,1135,1140,1080,1041,987,943,888,846],'#6383a5','#b3c9e0',34,30);
  ridge(6,[920,1006,1124,1155,1174,1216,1173,1189,1242,1218,1150],'#466c90','#86a5c3',38,46);
  ridge(7,[1184,1241,1310,1330,1341,1300,1287,1234,1182,1120,996],'#3d5c80','#7393b1',35,69);
  ridge(8,[1109,1250,1324,1402,1481,1571,1508,1425,1370,1340,1284],'#294c6c','#547a9b',32,85);
  c.fillStyle=gradient(0,H,[[0,'#f1f8ff28'],[.6,'#e9f2fc1f'],[1,'#194c8422']]);c.fillRect(0,0,W,H);
}
