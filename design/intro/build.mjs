// SPDX-License-Identifier: MIT
// Bake the same transparent plates and easing as the HTML proof. No player, fonts or movie in the native window.
import {render,png} from '../chrome.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
const dir='app/studio/assets/intro';
await render('design/intro/prototype.html',async ev=>{
  const {names,frames}=await ev(`prepared.then(()=>{
    cancelAnimationFrame(frame);return {names:Object.keys(layers),frames:Array.from({length:1+Math.round(duration*60)},(_,i)=>pose(i/60))}
  })`);
  const native=readFileSync('app/studio/intro.blood','utf8');
  if(!native.includes(`PLATES: u64 = ${names.length}\n`) || !native.includes(`STRIKE_FRAME: u64 = ${await ev('DownbeatPool.impact*60')}\n`))throw Error('Synchronise the native plate count and strike with the animation');
  const poses=Buffer.alloc(frames.length*12*10);
  for(const [i,name] of names.entries()){
    // Studio composites in linear light, canvas in encoded sRGB. Compensate the translucent falloff.
    const data=await ev(`(()=>{const c=layers.${name},p=c.getContext('2d'),f=p.getImageData(0,0,c.width,c.height);
      for(let i=3;i<f.data.length;i+=4)f.data[i]=255*(f.data[i]/255)**1.9;
      p.putImageData(f,0,0);return c.toDataURL()})()`);
    writeFileSync(`${dir}/${i}.png`,png(data));
  }
  for(const [i,frame] of frames.entries()){
    if(frame.length>12)throw Error('more than 12 layers');
    for(const [j,[id,x,y,w,h,a]] of frame.entries()){
      const off=(12*i+j)*10;
      poses[off]=names.indexOf(id);poses[off+1]=Math.round(a*255);
      for(const [k,n] of [4096+x,4096+y,w,h].entries())poses.writeUInt16LE(Math.round(8*n),off+2+k*2);
    }
  }
  writeFileSync(`${dir}/welcome.poses`,poses);
});
