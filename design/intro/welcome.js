// SPDX-License-Identifier: MIT
// All lengths are in points on a 1440 x 900 stage, relative to the middle C of the picture.
const layers={}, duration=4.6;
function plate(name,w,h,density,paint) {
  const c=layers[name]=document.createElement('canvas');c.width=w*density;c.height=h*density;
  const p=c.getContext('2d');p.scale(density,density);p.translate(w/2,h/2);paint(p);
}
function ember(p,r,colors) {
  const g=p.createRadialGradient(0,0,0,0,0,r);
  for(const [at,c] of colors)g.addColorStop(at,c);
  p.fillStyle=g;p.fillRect(-r,-r,2*r,2*r);
}
async function prepare(){
  await Promise.all(['Display','Plex'].map(f=>document.fonts.load('80px '+f)));
  plate('heat',480,480,1,p=>ember(p,240,[[0,'#ff4335'],[.13,'#ff1720cf'],[.32,'#fc00235a'],[.65,'#ba00131a'],[1,'#91001100']]));
  plate('note',160,160,2,p=>{
    p.rotate(-.47);p.scale(1,.715);
    const g=p.createRadialGradient(-9,-15,2,0,0,52);
    g.addColorStop(0,'#ff9c75');g.addColorStop(.38,'#ff523b');g.addColorStop(.9,'#f21935');g.addColorStop(1,'#ff8270');
    p.shadowColor='#ff1629';p.shadowBlur=19;p.fillStyle=g;p.beginPath();p.arc(0,0,52,0,7);p.fill();
  });
  plate('string',2016,90,1,p=>{
    const g=p.createLinearGradient(-1008,0,1008,0);
    for(const [a,c] of [[0,'#dc1f3a00'],[.16,'#f02339'],[.48,'#ff7363'],[.84,'#f02339'],[1,'#dc1f3a00']])g.addColorStop(a,c);
    p.fillStyle=g;
    for(const [h,a] of [[74,.016],[44,.025],[22,.035],[10,.095],[4,.18],[2,1]]) {p.globalAlpha=a;p.fillRect(-1008,-h/2,2016,h)}
  });
  // The vibrating edge of the staff. A fixed set of overtones, no noise source or clock.
  for(const side of [-1,1]) plate(side<0?'bass':'treble',800,520,1.5,p=>{
    p.scale(side,1);p.translate(-400,0);
    const g=p.createLinearGradient(0,0,800,0);
    for(const [a,c] of [[0,'#e91b3000'],[.21,'#fc2d3c65'],[.47,'#ff4841'],[1,'#d70b24']])g.addColorStop(a,c);
    p.strokeStyle=g;
    for(let i=-2;i<=2;i++)for(let j=-26;j<=26;j++){
      const v=i+side*.28,phase=side*1.9+i*.7+j*.08;
      p.beginPath();p.moveTo(0,v*18);
      p.bezierCurveTo(260,v*28+j*1.2,420,v*81+32*Math.sin(phase)+j*1.76,810,v*56+j*2);
      p.globalAlpha=j===0?.95:.14*Math.exp(-Math.abs(j)/11);p.lineWidth=j===0?1.6:.85;p.stroke();
    }
  });
  plate('word',790,180,2,p=>{
    p.font='167px Display';p.letterSpacing='1px';
    const x=-p.measureText('BLOODSCORE').width/2;
    p.fillStyle='#f2f2f2';p.fillText('BLOOD',x,61);
    p.fillStyle='#dc1f3a';p.shadowColor='#ff00274a';p.shadowBlur=44;p.fillText('SCORE',x+p.measureText('BLOOD').width,61);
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
  const result=[];
  function at(name,x,y,w,h,alpha){if(alpha>0&&w>0&&h>0)result.push([name,x,y,w,h,clamp(alpha)])}
  const strike=out(.24,.94), swell=sweep(1.53,2.12), open=out(1.99,3.76);
  const red=strike-.44*sweep(.53,1.56)+.44*swell;
  at('heat',0,0,750*red+940*open,650*red+440*open,red*(1-.89*sweep(2,3.52)));
  for(let i=-2;i<=2;i++){
    const a=.78+(i+2)*.082;
    at('string',-1730*(1-out(a,a+1.22)),i*(83+30*open),2016,90,sweep(a,a+.52)*(1-sweep(1.98,2.62)));
  }
  for(const s of [-1,1])at(s<0?'bass':'treble',s*(250+530*open),-38*open,800,520,sweep(1.91,2.48)*(1-.29*open));
  const d=(88+72*red+48*swell)*out(.18,.78)*(1+2.9*open);
  at('note',0,-52*(1-out(.17,1.07)),d,d,sweep(.11,.48)*(1-sweep(1.98,2.35)));
  const title=out(2.13,3.81),line=out(2.81,4.46),arrow=out(3.28,duration);
  at('word',0,-51*title,790*(.8+.2*title),180*(.8+.2*title),sweep(2.16,2.95));
  at('line',0,79-20*line,500,60,sweep(2.81,3.81));
  at('go',0,178-24*arrow,120*arrow,120*arrow,sweep(3.28,4.07));
  return result;
}
