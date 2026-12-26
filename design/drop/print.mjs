// SPDX-License-Identifier: MIT
// One ink, three densities on near-black stock. Transfer the red separation
// with soft shoulders to keep moving edges antialiased, never add a glow.
import {render,png} from '../chrome.mjs';
import {execFileSync} from 'node:child_process';
import {hash} from 'node:crypto';
import {readFileSync,writeFileSync,mkdirSync,rmSync} from 'node:fs';
import assert from 'node:assert/strict';
const out='out/drop';
const json=path=>JSON.parse(readFileSync(`${out}/${path}.json`));
assert(json('lint').clean && json('proof').passed && json('proof').picture.frames===150);
assert(Math.abs(json('fall').center[0]-240)<2);
const run=(command,...args)=>execFileSync(command,args,{encoding:'utf8'});
const ff=(...args)=>run('ffmpeg','-v','error','-nostdin','-y',...args);
const ramp=(a,b)=>`clip((val-${a})/${b-a},0,1)`;
const density=`(.23*${ramp(50,85)}+.25*${ramp(85,133)}+.52*${ramp(135,215)})`;
const ink=`format=rgb24,colorchannelmixer=gr=1:gg=0:br=1:bb=0,lutrgb=r='10+210*${density}':g='10+21*${density}':b='10+48*${density}'`;
const cuts=[['wide',1920],['square',1080]];
await render('design/logo/downbeat/lockup.svg',async ev=>{
  for(const [name,width] of cuts){
    const data=await ev(`(async()=>{
      const logo=new Image();logo.src=location.href;await logo.decode();
      const c=document.createElementNS('http://www.w3.org/1999/xhtml','canvas');
      c.width=${width};c.height=1080;
      const p=c.getContext('2d');p.fillStyle='#0a0a0a';p.fillRect(0,0,c.width,c.height);
      const w=${width===1920?1190:886},h=w*762/5021;
      p.drawImage(logo,(c.width-w)/2,(1080-h)/2,w,h);return c.toDataURL();
    })()`);
    writeFileSync(`${out}/${name}.png`,png(data));
  }
});
process.chdir(out);
for(const [name,w] of cuts){
  const dest=`downbeat-${name}.mp4`,scan=`qa-${name}`;
  // Centre extraction before the lettering. The last 105 frames are a
  // separate plate, never underlaid with liquid. W7 takes [0,150).
  ff('-framerate','60','-i','full/%03d.png','-loop','1','-framerate','60','-i',name+'.png',
    '-filter_complex',`[0:v]trim=end_frame=150,crop=${w}:1080,${ink},setsar=1[a];[1:v]trim=end_frame=105,format=rgb24,setsar=1[b];[a][b]concat=n=2:v=1:a=0,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p`,
    '-an','-r','60','-c:v','libx264','-threads','2','-preset','medium','-crf','15','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',dest);
  const {streams,format}=JSON.parse(run('ffprobe','-v','error','-of','json','-show_streams','-show_format',dest));
  const [s]=streams;
  assert(streams.length===1 && s.codec_name==='h264' && s.width===w && s.height===1080 && s.nb_frames==='255' && s.avg_frame_rate==='60/1' && s.color_space==='bt709' && +format.duration===4.25);
  rmSync(scan,{recursive:true,force:true});mkdirSync(scan);
  ff('-xerror','-i',dest,'-fps_mode','passthrough','-start_number','0',scan+'/%03d.png');
  const result=run('bloodshot','qa','--frames',scan,'--fps','60','--flicker','--strict-small-patch','--json');
  const qa=JSON.parse(result);assert(qa.passed && qa.picture.frames===255);
  const poster=`downbeat-${name}.webp`;
  ff('-i',scan+'/064.png','-quality','93',poster);
  qa.sha256=Object.fromEntries([dest,poster].map(path=>[path,hash('sha256',readFileSync(path))]));
  writeFileSync(scan+'.json',JSON.stringify(qa)+'\n');
  console.log(`${dest}: ${format.size} bytes; QA ${qa.picture.frames} frames, ${qa.picture.flash_violations} violations.`);
}
