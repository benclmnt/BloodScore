// SPDX-License-Identifier: MIT
// The app and browser proof share the same poses and transparency plates.
const layers={}, duration=4.6;
function plate(name,w,h,density,paint) {
  const c=layers[name]=document.createElement('canvas');c.width=w*density;c.height=h*density;
  const p=c.getContext('2d');p.scale(density,density);p.translate(w/2,h/2);paint(p);
}
async function prepare(){
  const lockup=new Image();lockup.src='../logo/downbeat/lockup.svg';
  await Promise.all([lockup.decode(),document.fonts.load('23px Plex')]);
  DownbeatPool.paint(plate);
  plate('word',790,180,2,p=>{
    p.shadowColor='#ff002737';p.shadowBlur=44;
    p.drawImage(lockup,-380,-58,760,116);
  });
  // Stretch a red reflection of the actual lettering out of the last crest.
  plate('reflection',800,160,1.5,p=>{
    p.filter='blur(8px)';p.drawImage(lockup,-380,-58,760,116);
    p.filter='none';p.globalCompositeOperation='source-in';
    p.fillStyle='#ff1b39';p.fillRect(-400,-80,800,160);
  });
  plate('line',500,60,2,p=>{
    p.font='23px Plex';p.textAlign='center';p.fillStyle='#f2eaea';p.fillText('music, without the wait.',0,7);
  });
  plate('go',120,120,2,p=>{
    p.fillStyle='#da1935';p.shadowColor='#f114334a';p.shadowBlur=34;
    p.beginPath();p.arc(0,0,29,0,7);p.fill();p.shadowBlur=0;
    p.strokeStyle='#ff7686';p.lineWidth=1;p.stroke();
    p.beginPath();p.moveTo(-11,0);p.lineTo(10,0);p.moveTo(2,-8);p.lineTo(10,0);p.lineTo(2,8);
    p.strokeStyle='#fff6f6';p.lineWidth=2.2;p.lineCap='round';p.stroke();
  });
}
function pose(t){
  const clamp=x=>Math.max(0,Math.min(1,x));
  const sweep=(a,b)=>{const x=clamp((t-a)/(b-a));return x*x*(3-2*x)};
  const out=(a,b)=>1-(1-clamp((t-a)/(b-a)))**4;
  const result=DownbeatPool.pose(t);
  function at(name,x,y,w,h,alpha){if(alpha>0&&w>0&&h>0)result.push([name,x,y,w,h,clamp(alpha)])}
  const rise=out(2.34,3.71),line=out(3.18,4.39),arrow=out(3.6,duration);
  at('reflection',0,78-129*rise,560+240*rise,12+171*rise,sweep(2.12,2.57)*(1-sweep(2.58,3.37)));
  at('word',0,78-129*rise,790*(.93+.07*rise),180*rise,sweep(2.4,3.02));
  at('line',0,79-20*line,500,60,sweep(3.18,3.98));
  at('go',0,178-24*arrow,120*arrow,120*arrow,sweep(3.6,4.25));
  return result;
}
