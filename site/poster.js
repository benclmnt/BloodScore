// SPDX-License-Identifier: MIT
// The preview carries the film's two excerpts in the same MP4 as the Studio
// frames. One media clock, including on pause, a slow connection and repeat.
(()=>{
  // Follow the real fragment on open, including deep links and the platform
  // stamps left behind if notify.js is blocked. Only Privacy toggles it shut.
  const note=document.querySelector('#privacy');
  const anchors=[...document.querySelectorAll('a[href="#privacy"]')];
  const links=anchors.filter(a=>!a.hasAttribute('data-platform'));
  let opener;
  function privacy(open){
    // replaceState can leave :target matching until the next navigation.
    note.classList.toggle('closed',!open && note.matches(':target'));
    for(const link of links)link.setAttribute('aria-expanded',open);
  }
  function closePrivacy(){
    privacy(false);
    if(location.hash==='#privacy')history.replaceState(history.state,'',location.href.split('#')[0]);
  }
  for(const link of links)link.setAttribute('aria-controls',note.id);
  for(const link of anchors)link.addEventListener('click',event=>{
    if(event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)return;
    if(links.includes(link) && note.offsetHeight){
      event.preventDefault();closePrivacy();
    }else{
      opener=link;privacy(true);
    }
  });
  window.addEventListener('keydown',event=>{
    if(event.key!=='Escape' || !note.offsetHeight)return;
    event.stopPropagation();closePrivacy();
    (opener?.offsetHeight?opener:links.at(-1)).focus();
  },true);
  const followHash=()=>privacy(location.hash==='#privacy');
  window.addEventListener('hashchange',followHash);
  followHash();

  const still=matchMedia('(prefers-reduced-motion: reduce)');
  const video=document.querySelector('.stage video'),button=document.querySelector('.motion');
  // Safari probes MP4s with Range: bytes=0-1. Static hosts including local
  // Cloudflare Assets can return 200 instead of 206 and Safari won't play.
  // Give each short clip one seekable copy. file: already supports seeking.
  async function clip(media,path,signal){
    if(location.protocol==='file:'){media.src=path;return}
    const response=await fetch(path,{signal});
    if(!response.ok)throw Error(response.statusText);
    const data=await response.blob();
    if(signal?.aborted)return;
    const url=URL.createObjectURL(data);
    signal?.addEventListener('abort',()=>URL.revokeObjectURL(url),{once:true});
    media.src=url;
  }
  let onstage=false,paused=false,loading,level=video.volume || 1;
  const switches=document.querySelectorAll('[data-preview]');
  function audible(){return !video.muted && video.volume>0}
  function showVolume(){
    const enabled=audible();
    if(video.volume>0)level=video.volume;
    for(const b of switches){
      b.setAttribute('aria-pressed',enabled);
      b.querySelector('span').textContent=enabled?'Sound on':'Sound off';
    }
  }
  function volume(enabled){
    // A browser can turn the level all the way down without setting mute.
    // Restore the listener's last level only on an explicit Sound request.
    if(enabled && video.volume===0){
      try{video.volume=level}catch{ /* Device controls the level. */ }
    }
    if(video.muted===enabled)video.muted=!enabled;
    showVolume();
  }
  function setPaused(value){
    paused=value;button.textContent=paused?'Play preview':'Pause preview';
  }
  function updateMotion(){
    // A sound-only listen keeps running across a preference change. Calling
    // play() again won't fire playing to bring back the picture and controls.
    if(still.matches || (!video.paused && video.readyState>=2))video.hidden=button.hidden=still.matches;
  }
  function preview(){
    updateMotion();
    if(!onstage || document.hidden || (still.matches && (paused || !audible()))){
      video.pause();volume(false);return;
    }
    if(paused){button.hidden=false;video.hidden=video.readyState<2;return video.pause()}
    if(!video.src){
      // Recheck visibility and motion preference when the bytes arrive.
      loading??=clip(video,'orchestra.mp4').then(preview,video.onerror);
      return;
    }
    video.play().catch(e=>{
      if(e.name==='NotAllowedError'){
        volume(false);setPaused(true);button.hidden=still.matches;
      }
    });
  }
  // Media keys and browser controls bypass our button. Remember their pause
  // too, but not a suspension we requested on scroll or in a hidden tab.
  video.onpause=()=>{
    if(!video.paused || video.error || !onstage || document.hidden)return;
    if(still.matches){volume(false);return}
    setPaused(true);button.hidden=false;
  };
  video.onplaying=()=>{
    if(video.paused)return;
    setPaused(false);
    updateMotion();
  };
  video.onerror=()=>{
    video.hidden=button.hidden=true;volume(false);
    for(const b of switches)b.hidden=true;
  };
  button.onclick=()=>{setPaused(!paused);preview()};
  for(const b of switches){
    b.hidden=false;
    b.onclick=()=>{
      const enable=!audible();
      if(enable){
        if(!onstage)video.parentElement.scrollIntoView({block:'center',behavior:'instant'});
        setPaused(false);onstage=true;
      }
      volume(enable);preview();
    };
  }
  video.addEventListener('volumechange',()=>{
    showVolume();
    if(!audible() && still.matches)video.pause();
  });
  document.addEventListener('visibilitychange',preview);
  still.addEventListener('change',preview);
  if('IntersectionObserver' in window)new IntersectionObserver(([entry])=>{
    onstage=entry.isIntersecting;preview();
  }).observe(video.parentElement);

  // One attempt, even if it misses its entrance. Never cover a deep link,
  // a restored scroll position or a page someone has started using.
  try{
    const key='bloodscore-intro';
    if(localStorage.getItem(key))return;
    localStorage.setItem(key,'1');
  }catch{return}
  if(still.matches || navigator.connection?.saveData || document.hidden || location.hash || scrollY || navigator.userActivation?.hasBeenActive)return;
  const layer=document.createElement('div'),drop=document.createElement('video');
  layer.className='intro';layer.setAttribute('aria-hidden','true');
  drop.muted=drop.playsInline=true;drop.disablePictureInPicture=true;
  layer.append(drop);document.body.append(layer);
  const events=new AbortController(),opts={capture:true,passive:true,signal:events.signal};
  function skip(){
    if(events.signal.aborted)return;
    events.abort();clearTimeout(timer);layer.remove();drop.pause();drop.removeAttribute('src');drop.load();
  }
  for(const name of ['pointerdown','touchstart','click','keydown','wheel','scroll','pagehide','visibilitychange'])window.addEventListener(name,skip,opts);
  still.addEventListener('change',skip,opts);
  drop.addEventListener('error',skip,opts);
  const deadline=performance.now()+300;
  let timer=setTimeout(skip,300);
  drop.addEventListener('playing',()=>{
    if(performance.now()>deadline)return skip();
    clearTimeout(timer);timer=setTimeout(skip,1500);
    layer.classList.add('playing');
  },{once:true,signal:events.signal});
  // Give the actual page its first paint before asking for a second decoder.
  // That frame counts against the deadline too.
  requestAnimationFrame(()=>setTimeout(()=>{
    if(events.signal.aborted || performance.now()>deadline)return skip();
    clip(drop,'first-beat.mp4',events.signal).then(()=>{
      if(!events.signal.aborted && performance.now()<=deadline)return drop.play();
      skip();
    }).catch(skip);
  },0));
})();
