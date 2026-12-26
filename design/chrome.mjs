// SPDX-License-Identifier: MIT
// An isolated renderer. No existing browser profile, extensions or network resources.
import {spawn} from 'node:child_process';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {once} from 'node:events';
import {pathToFileURL} from 'node:url';

export async function render(html,run,proof,{requireGesture=false}={}){
  const dir=await mkdtemp(join(tmpdir(),'bloodscore-'));
  const proc=spawn(process.env.CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',[
    '--headless','--disable-background-networking','--no-first-run','--disable-extensions','--disable-gpu',
    ...(proof?['--hide-scrollbars','--num-raster-threads=1']:[]),
    '--font-render-hinting=none','--disable-lcd-text','--force-color-profile=srgb','--allow-file-access-from-files',
    '--autoplay-policy='+(requireGesture?'document-user-activation-required':'no-user-gesture-required'),'--remote-debugging-port=0','--user-data-dir='+dir,'about:blank'
  ]);
  let socket;
  const exit=once(proc,'exit');
  try {
    const port=await new Promise((resolve,reject)=>{
      proc.stderr.on('data',buf=>{const m=String(buf).match(/DevTools listening on ws:\/\/127.0.0.1:(\d+)/);if(m)resolve(m[1])});
      exit.then(()=>reject(Error('Chrome exited')),reject);
    });
    const tabs=await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    socket=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);
    await once(socket,'open');
    let id=0,loaded;
    const requests=new Map();
    socket.onmessage=({data})=>{
      const msg=JSON.parse(data);
      if(msg.method==='Page.loadEventFired')loaded?.();
      if(msg.id){requests.get(msg.id)(msg);requests.delete(msg.id)}
    };
    async function send(method,params={}){
      const {error,result}=await new Promise(ok=>{ requests.set(++id,ok);socket.send(JSON.stringify({id,method,params})) });
      if(error)throw Error(error.message);return result;
    }
    await send('Page.enable');
    // Set the proof size before navigation. Resizing after load can leave a
    // scrollbar gutter or tiles at the previous scale in the first capture.
    await send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false,...proof});
    const ready=new Promise(ok=>loaded=ok);
    const page=html instanceof URL ? html : pathToFileURL(html);
    if(page.protocol!=='file:' && !(page.protocol==='http:' && page.hostname==='127.0.0.1'))throw Error('Local previews only');
    await send('Page.navigate',{url:page.href});await ready;
    await run(async expression=>{
      const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
      if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);
      return r.result.value;
    },send);
  } finally {
    socket?.close();proc.kill();await exit;await rm(dir,{recursive:true,force:true,maxRetries:4});
  }
}
export const png=uri=>Buffer.from(uri.split(',')[1],'base64');
