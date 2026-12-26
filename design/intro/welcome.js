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
    p.drawImage(lockup,-380,-58,760,116);
  });
  plate('line',500,60,2,p=>{
    p.font='23px Plex';p.textAlign='center';p.fillStyle='#f2eaea';p.fillText('music, without the wait.',0,7);
  });
  plate('go',120,120,2,p=>{
    p.fillStyle='#da1935';
    p.beginPath();p.arc(0,0,29,0,7);p.fill();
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
  const line=out(3.18,4.39),arrow=out(3.6,duration);
  if(t>=2.5)at('word',0,-51,790,180,1);
  at('line',0,79-20*line,500,60,sweep(3.18,3.98));
  at('go',0,178-24*arrow,120*arrow,120*arrow,sweep(3.6,4.25));
  return result;
}
