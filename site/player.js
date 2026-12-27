// SPDX-License-Identifier: MIT
// The film's mix is the clock. Only Play fetches the moving pictures.
const box=document.querySelector('.cinema'),canvas=box.querySelector('canvas'),poster=box.querySelector('img');
const range=box.querySelector('input'),play=box.querySelector('.play'),caption=box.querySelector('.caption');
const speakers=document.querySelectorAll('[data-sound]'),cut=Number(document.body.dataset.cut);
const square=matchMedia(box.querySelector('source').media);
const alternatives=document.querySelector('.film-links');
const audio=new Audio();audio.muted=true;audio.preload='none';
const voices=document.querySelector('.voices'),sample=voices && new Audio();
let loaded,showing=false,visible=false,request=0,broken=false;
// A plain static server may ignore Range. Such a stream plays but silently seeks to
// zero. Give both transports one seekable copy, on demand. file: is already seekable.
const guide=document.body.classList.contains('poster');
const unmute=box.querySelector('.unmute');
// Poster starts on a deliberate Play, at about −16 LUFS. Keep a listener's
// explicit mute across a pause, a retry and a replay, not a browser refusal.
let wantsSound=guide;
// A hardware volume control may ignore or reject a script's level change.
function filmLevel(){try{audio.volume=.8}catch{ /* Keep the device level. */ }}
if(guide)filmLevel();
const source=guide?'video/assets/guide.m4a':'video/assets/score.m4a';
let fetching,pending=false,listening=false,trackFailed=false;
function attach(url){
  audio.src=url;
  if(sample){sample.preload='none';sample.src=url}
  if(+range.value)audio.currentTime=+range.value;
}
// A server can return an error page with status 200. Forget the bad copy
// on a decoder error too, or every subsequent Play reuses the same bytes.
function trackError(){
  if(trackFailed)return;
  fetching=null;trackFailed=true;
  pause();stopSolo();sound(false);
  if(audio.src.startsWith('blob:'))URL.revokeObjectURL(audio.src);
  for(const player of [audio,sample])if(player?.src){player.removeAttribute('src');player.load()}
}
audio.onerror=trackError;
if(sample)sample.onerror=trackError;
// The orchestral mix is revised independently of the site. Both transports
// must use the digest from the *same* cue sheet, including a first listen
// before Play loads the picture. Archive mixes keep their printed digest.
let sheet;
function mixSheet(){
  return sheet??=load('assets/guide').then(()=>{
    if(!window.mixIntegrity || !window.grid || !window.levels)throw Error('Missing guide');
    return window.mixIntegrity;
  }).catch(error=>{sheet=null;throw error});
}
async function fetchTrack(retry){
  const integrity=guide?await mixSheet():document.body.dataset.mixIntegrity;
  const response=await fetch(source,{cache:retry?'reload':'default',integrity});
  if(!response.ok)throw Error(response.statusText);
  attach(URL.createObjectURL(await response.blob()));
}
function withTrack(fn){
  const retry=trackFailed;
  if(retry){trackFailed=false;showSound();label()}
  if(!audio.src && location.protocol==='file:')attach(source);
  if(audio.src){fn();return}
  // Check even a first solo against the mix fingerprint from the cue sheet.
  // A partial download can report full duration and silently skip a voice.
  fetching??=fetchTrack(retry);
  fetching.then(fn,trackError);
}
function load(path){return new Promise((ok,fail)=>{
  const script=document.createElement('script');script.src='video/'+path+'.js';script.onload=ok;script.onerror=fail;document.head.append(script);
})}
// Count the pictures the film actually decodes. Keep the poster in place until
// the last one is ready, even if the user changes the sound or cancels Play.
let pictures=0,decoded=0;
const failed=new Set();
function trackAsset(promise,url){
  pictures++;
  return promise.then(value=>{
    decoded++;
    if(!broken)caption.textContent=`Loading film · ${Math.floor(99*decoded/pictures)}%`;
    return value;
  },error=>{failed.add(url);throw error});
}
async function reloadFilm(){
  play.disabled=true;play.textContent='Reloading…';
  if(location.protocol!=='file:'){
    // A normal reload can reuse a bad 200. Refresh only failed decodes or,
    // if the scripts never reached the decoder, the film scripts themselves.
    const root=new URL('video/',location.href).href;
    if(!failed.size)for(const {src} of document.scripts)if(src.startsWith(root))failed.add(src);
    await Promise.allSettled([...failed].map(async url=>{
      const response=await fetch(url,{cache:'reload',signal:AbortSignal.timeout(5000)});
      await response.arrayBuffer();
    }));
  }
  location.reload();
}
// Without a picture, both switches control the soundtrack directly.
function controlsTrack(button){return broken || !button.closest('.cinema')}
function silent(media=audio){return media.muted || media.volume===0}
function sound(enabled){
  audio.muted=!enabled;
  showSound();
}
function showSound(){
  const enabled=!silent();
  if(showing)caption.hidden=enabled || !poster.hidden;
  for(const b of speakers){
    b.setAttribute('aria-pressed',enabled);
    b.querySelector('span').textContent=trackFailed && controlsTrack(b)?'Retry sound':enabled?'Sound on':'Sound off';
    b.setAttribute('aria-label',b.textContent.trim());
  }
}
function timecode(t){return `${Math.floor(t/60)}:${String(Math.floor(t%60)).padStart(2,'0')}`}
const clock=box.querySelector('.clock');
function updateClock(t){clock.textContent=`${timecode(t)} / ${timecode(+range.max)}`}
updateClock(0);
// Use the film's square composition on phones, not a centre crop. Reframe
// the held picture on rotation without seeking or starting a paused film.
let position=-1,frame=0,watching=false,lastShot;
function draw(){
  const width=square.matches?1080:1920;
  if(canvas.width!==width)canvas.width=width;
  try{film.draw(canvas,cut,frame)}catch(error){
    // A browser can decode the plates but refuse the output canvas.
    console.error(error);filmUnavailable();
  }
}
// WebKit can switch compositions one layout before svh catches up. If
// the picture and controls couldn't fit, remember where we put them.
let oversizedAt;
function revealFilm(){
  const top=box.getBoundingClientRect().top,bottom=play.closest('.controls').getBoundingClientRect().bottom;
  if(top<0 || bottom>innerHeight)scrollBy({top:(top+bottom-innerHeight)/2,behavior:'instant'});
  oversizedAt=bottom-top>innerHeight?scrollY:undefined;
}
// A shorter window can hide the controls without resizing the page or
// the picture. Follow a screening in view, never someone who left it.
let inFrame=false,viewWidth=innerWidth,viewHeight=innerHeight;
function fitWindow(){
  if(viewWidth===innerWidth && viewHeight===innerHeight)return false;
  viewWidth=innerWidth;viewHeight=innerHeight;
  const screening=!canvas.hidden || (pending && !listening);
  if(!inFrame || !screening)return false;
  const before=scrollY;
  revealFilm();
  return before!==scrollY;
}
window.addEventListener('resize',fitWindow);
if('ResizeObserver' in window)new ResizeObserver(()=>{
  if(oversizedAt===undefined)return;
  if(scrollY===oversizedAt)revealFilm();else oversizedAt=undefined;
}).observe(box);
square.onchange=()=>{if(!canvas.hidden)draw()};
function describe(t){
  range.value=t;
  const shot=cuts[cut].shots.findLast(([start])=>start<=t);
  // The range alone would announce a percentage. Name what’s on the screen
  // when a listener scrubs, using the same cues as the screening room.
  // The blade and the first pizzicato can share one displayed second.
  if(lastShot!==shot || Math.floor(position)!==Math.floor(t)){
    lastShot=shot;
    updateClock(t);
    range.setAttribute('aria-valuetext',`${timecode(t)} of ${timecode(total)} · ${cueFor(shot).picture}`);
  }
  position=t;
  return shot;
}
function paint(){
  cancelAnimationFrame(request);
  if(!showing || listening)return;
  watching=!audio.paused;
  const t=audio.ended?total:audio.src?audio.currentTime:+range.value;
  const shot=describe(t);
  // Both ends fade to black. Keep the poster until playback actually
  // starts, and put it back after the last frame or a cancelled load.
  if(audio.paused && (t===0 || audio.ended)){
    poster.hidden=false;canvas.hidden=caption.hidden=true;
    return;
  }
  const text=guide?cueFor(shot).picture:shot[1]==='solo'?shot[2]:t<grid.join?'Verdi · Dies irae · Piano':'Piano returns';
  if(caption.textContent!==text)caption.textContent=text;
  caption.hidden=!silent();
  frame=Math.min(Math.floor(t*60),total*60-1);
  draw();
  if(!showing)return;
  if(!poster.hidden){canvas.hidden=false;poster.hidden=true}
  if(watching && visible)request=requestAnimationFrame(paint);
}
function label(){
  if(alternatives)alternatives.hidden=!broken && !trackFailed;
  if(unmute){
    // Two labels share one spot. Keep a keyboard user there when a browser
    // mutes or restores sound, as well as when they press Tap for sound.
    const focused=document.activeElement;
    unmute.hidden=broken || !wantsSound || !silent() || (audio.paused && !(trackFailed && audio.src));
    if(focused===unmute && unmute.hidden)speakers[0].focus({preventScroll:true});
    if(focused===speakers[0] && !unmute.hidden)unmute.focus({preventScroll:true});
  }
  // A cancelled load may still be decoding plates for a later Play.
  if(loaded && !showing && !broken)caption.hidden=listening || (!pending && audio.paused);
  play.setAttribute('aria-busy',pending && !listening);
  if(broken)play.textContent='Reload film';
  else if(trackFailed)play.textContent='Retry film';
  else if(listening)play.textContent='Play film';
  else if(pending)play.textContent='Cancel';
  else if(!audio.paused)play.textContent='Pause';
  else if(position>=+range.max)play.textContent='Replay';
  else play.textContent=poster.hidden?'Play':'Play film';
}
// The mix can cross a cut between repaints, including offscreen. Hold the
// audible frame once, whether Pause came from the site or a media key.
function hold(){
  if(audio.paused && watching)paint();
  label();
}
function pause(){
  audio.pause();pending=listening=false;
  hold();
}
function start(soundOnly=false){
  if(!audio.paused || pending)return;
  listening=soundOnly;pending=true;label();
  withTrack(playWhenReady);
}
// Either the mix or the pictures can finish first. Only a deliberate
// soundtrack-only start from the header can run without the pictures.
function playWhenReady(){
  if(!pending || !audio.src || (!listening && !showing))return;
  pending=false;
  // A header listen can run ahead of a held frame, even to the end.
  // Join it live in screen(), but after Stop resume the exact film time
  // (the slider rounds to tenths and the soundtrack has its own position).
  if(!listening){
    const resume=position>=total?0:position;
    if(audio.currentTime!==resume)audio.currentTime=resume;
  }
  playTrack();
}
function playTrack(){
  audio.play().catch(e=>{
    if(e.name==='AbortError')return;
    // A long first download can outlive the browser's user activation.
    // Try muted once, then let either button play the already decoded mix
    // synchronously. Never silently change the user's chosen volume.
    if(e.name!=='NotAllowedError')return trackError();
    if(guide && !audio.muted && !listening){sound(false);return playTrack()}
    trackFailed=true;listening=false;sound(false);label();
  });
  label();
}
function screen(){
  if(listening){listening=false;paint();label()}
  if(loaded)return;
  // cuts.js validates the edits against the beat grid supplied by levels.js.
  const music=guide?mixSheet().then(()=>load('scaffold')):load('assets/levels');
  loaded=music.then(()=>load('cuts')).then(()=>load('film')).then(()=>film.ready);
  caption.textContent='Loading film…';caption.hidden=false;
  loaded.then(()=>{
    showing=true;range.disabled=false;caption.hidden=true;
    if(audio.paused || listening)describe(0);else paint();
    playWhenReady();label();
  }).catch(filmUnavailable);
}
function filmUnavailable(){
  // Stop a failed screening. A separate listen or solo that started
  // before the first picture, however, still owns its Stop switch.
  broken=true;
  if(showing){
    showing=watching=false;range.disabled=canvas.hidden=true;poster.hidden=false;
    if(!listening)audio.pause();
  }
  if(!audio.paused)listening=true;
  if(!listening && !voice){pending=false;sound(false)}
  caption.textContent='Film unavailable';caption.hidden=false;label();
}
play.onclick=()=>{
  if(broken)return reloadFilm();
  stopSolo();
  const join=listening;
  // Play can be the only thing still on screen. Frame the picture and
  // controls together on a start, never on Pause, Cancel or a late decode.
  if(join || (audio.paused && !pending)){
    if(guide){
      if(preview)preview.muted=true;
      sound(wantsSound);
    }
    revealFilm();
  }
  screen();
  if(audio.paused && !pending)start();else if(!join)pause();
};
if(unmute)unmute.onclick=()=>{
  if(audio.volume===0)filmLevel();
  if(audio.paused)play.click();else{sound(true);label()}
};
canvas.onclick=poster.onclick=()=>play.click();
range.oninput=()=>{
  stopSolo();if(listening)pause();
  // The pictures can be ready before the mix. Show the cue now; attach()
  // picks up the latest slider value. A seek is not a request to retry audio.
  if(audio.src)audio.currentTime=Number(range.value);
  paint();label();
};
// The preview and the full film have separate clocks. Let a listener
// switch between them without ever hearing both performances together.
const preview=document.querySelector('.stage video');
// Play already muted the preview synchronously. If the preview has sound
// again when the queued play event arrives, the listener switched back.
if(preview){
  function yieldToPreview(){if(!silent(preview))pause()}
  preview.addEventListener('volumechange',yieldToPreview);
  audio.onplay=yieldToPreview;
}
if(guide)audio.onvolumechange=()=>{
  if(silent()===(speakers[0].getAttribute('aria-pressed')==='false'))return;
  showSound();
  if(silent() && !visible && !audio.paused)pause();else label();
};
audio.onplaying=()=>{if(!audio.paused){label();paint()}};
audio.onpause=hold;
audio.onended=()=>{if(audio.ended){sound(wantsSound);paint();listening=false;label()}};
for(const b of speakers){
  b.hidden=false;
  b.onclick=()=>{
    if(stopSolo())return;
    const enable=silent();
    if(guide){
      wantsSound=enable;
      if(enable && audio.volume===0)filmLevel();
    }
    sound(enable);label();
    // The header is for listening. The film switch sets volume, not Play.
    if(!silent() && controlsTrack(b))start(true);
    else if(silent() && (listening || !visible))pause();
  };
}
// Scrolling never starts a film, even with a soundtrack playing in the header.
if('IntersectionObserver' in window){
  const framed=.9;
  new IntersectionObserver(entries=>{
    // Firefox can report a new intersection before window.resize. If we
    // moved the film back into view, this entry is already out of date.
    if(fitWindow())return;
    const entry=entries.at(-1);
    inFrame=entry.intersectionRatio>=framed;
    visible=entry.isIntersecting;
    if(!visible){
      cancelAnimationFrame(request);
      if(silent())pause();
      return;
    }
    if(showing && !audio.paused)paint();
  },{threshold:[0,framed]}).observe(box);
}else visible=true;

// Choir: audition one part without moving the film's playhead, even between two rapid taps.
let voice,timer;
function stopSolo(){
  if(!voice)return false;
  clearTimeout(timer);sample.pause();voice.setAttribute('aria-pressed',false);voice=null;sound(false);
  return true;
}
if(voices){
  voices.hidden=false;
  sample.onplaying=sample.ontimeupdate=()=>{
    clearTimeout(timer);
    if(!voice || sample.paused || sample.seeking)return;
    const left=Number(voice.dataset.end)-sample.currentTime;
    if(left<=0)stopSolo();else timer=setTimeout(sample.ontimeupdate,left*1000);
  };
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stopSolo()});
  for(const b of voices.querySelectorAll('button'))b.onclick=()=>{
    pause();
    const same=voice===b;stopSolo();if(same)return;
    voice=b;voice.setAttribute('aria-pressed',true);sound(true);
    withTrack(()=>{
      if(voice!==b)return;
      sample.currentTime=Number(b.dataset.voice);
      sample.play().catch(e=>{if(e.name!=='AbortError' && voice===b)stopSolo()});
    });
  };
}
// Keep the static links until the player has actually installed its controls.
if(guide)sound(wantsSound);
box.querySelector('.controls').hidden=false;
label();
