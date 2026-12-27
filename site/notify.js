// SPDX-License-Identifier: MIT
// Leave the native disclosure, checkbox choices and POST alone without JS.
(()=>{
  const panel=document.querySelector('#notify'),form=panel.querySelector('form');
  const close=panel.querySelector('.close-form');
  const email=form.elements.email,choices=[...form.querySelectorAll('[name=platform]')];
  const submit=form.querySelector('[type=submit]'),status=form.querySelector('[role=status]');
  const challenge=document.querySelector('#verification');
  let opener,loading,checking,busy=false;
  function report(message){
    status.textContent=message;
    // On short screens the submit button can be the last visible row.
    // Never pull someone back to a form they left while a request ran.
    const rect=panel.getBoundingClientRect();
    if(panel.open && rect.top<innerHeight && rect.bottom>0 &&
       (panel.contains(document.activeElement) || document.activeElement===document.body)){
      status.scrollIntoView({block:'nearest',behavior:'instant'});
    }
  }
  function loadCheck(){
    if(window.turnstile)return window.turnstile;
    return loading??=new Promise((resolve,reject)=>{
      const script=document.createElement('script');
      const timeout=setTimeout(fail,12000);
      function fail(){clearTimeout(timeout);script.remove();reject()}
      script.src='https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
      script.onload=()=>{clearTimeout(timeout);if(window.turnstile)resolve(window.turnstile);else fail()};
      script.onerror=fail;
      document.head.append(script);
    }).finally(()=>{loading=null});
  }
  // Both the token and the reply belong to the submitted fields. Never
  // show a previous confirmation while someone types a new address.
  function clearAttempt(){
    if(busy)return;
    status.textContent='';
    if(status.nextElementSibling)form.append(status);
    if(!checking)return;
    const {timer,widget}=checking;checking=null;
    clearTimeout(timer);submit.disabled=false;
    if(widget!==undefined)window.turnstile.remove(widget);
  }
  form.oninput=clearAttempt;
  async function verify(body){
    submit.disabled=true;report('Checking…');
    const attempt=checking={timer:setTimeout(fail,120000)};
    function fail(){
      if(checking!==attempt)return;
      clearAttempt();report('Security check unavailable. Try again or use the email link under Privacy.');
    }
    try{
      const api=await loadCheck();
      if(checking!==attempt)return;
      attempt.widget=api.render(challenge,{
        sitekey:form.dataset.sitekey,action:'notify',theme:'dark',appearance:'interaction-only',
        size:challenge.clientWidth<300?'compact':'flexible',retry:'never','response-field':false,
        'before-interactive-callback':()=>requestAnimationFrame(()=>{
          if(checking===attempt)report('Complete the security check above.');
        }),
        'error-callback':fail,'timeout-callback':fail,'expired-callback':fail,
        callback:token=>{
          if(checking!==attempt)return;
          if(!token)return fail();
          clearAttempt();body.set('cf-turnstile-response',token);send(body);
        }
      });
    }catch{fail()}
  }
  function open(button){
    opener=button;clearAttempt();
    if(!busy && button)for(const c of choices)c.checked=c.value===button.dataset.platform;
    panel.open=true;
    for(const b of options)b.setAttribute('aria-expanded','true');
    // Frame the choices first. Let Safari bring the field above the keyboard
    // as it opens, even if the whole form fitted before the tap.
    if(panel.offsetHeight>innerHeight)email.scrollIntoView({block:'center',behavior:'instant'});
    else panel.scrollIntoView({block:'nearest',behavior:'instant'});
    email.focus();
  }
  function dismiss(){
    clearAttempt();panel.open=false;
    for(const b of options)b.setAttribute('aria-expanded','false');
    const button=opener && !opener.disabled?opener:options.find(b=>!b.disabled);
    button.focus();
    button.closest('.platforms').scrollIntoView({block:'nearest',behavior:'instant'});
  }
  // A blocked script leaves real links to the email instructions. Upgrade
  // each stamp to a native disclosure button only when the form is ready.
  const options=[...document.querySelectorAll('[data-platform]')].map(link=>{
    const focused=document.activeElement===link,button=document.createElement('button');
    button.type='button';button.dataset.platform=link.dataset.platform;
    button.title=link.title;button.setAttribute('aria-label',link.title);
    button.setAttribute('aria-controls',panel.id);button.setAttribute('aria-expanded','false');
    button.onclick=()=>open(button);
    button.append(link.firstElementChild);link.replaceWith(button);
    if(focused)button.focus({preventScroll:true});
    return button;
  });
  panel.querySelector('summary').hidden=true;
  close.hidden=false;close.onclick=dismiss;
  panel.onkeydown=event=>{if(event.key==='Escape')dismiss()};
  if(location.hash==='#notify')open();
  form.onsubmit=event=>{
    event.preventDefault();if(busy || checking)return;
    if(!choices.some(c=>c.checked)){
      // Keep the warning beside the field we focus, not below the keyboard.
      const fieldset=form.querySelector('fieldset');
      fieldset.after(status);
      fieldset.scrollIntoView({block:'nearest',behavior:'instant'});
      choices[0].focus();report('Choose Linux, Windows or both.');return;
    }
    if(location.protocol==='file:'){
      report('Preview only. Your address was not sent.');return;
    }
    const body=new URLSearchParams(new FormData(form));
    if(location.hostname==='bloodscore.org')verify(body);else send(body);
  };
  function sending(active){
    busy=submit.disabled=email.readOnly=active;
    for(const c of choices)c.disabled=active;
    // Closing doesn't cancel a POST. Only a submitted platform can reopen
    // its status, or a Linux reply could look like a Windows confirmation.
    for(const b of options)b.disabled=active && !choices.some(c=>c.checked && c.value===b.dataset.platform);
  }
  async function send(body){
    sending(true);
    report('Sending…');
    try{
      const response=await fetch(form.action,{method:'POST',headers:{Accept:'application/json'},body,signal:AbortSignal.timeout(12000)});
      const {message}=await response.json();
      if(!message)throw Error('No confirmation');
      report(message);
      if(response.ok)form.reset();
    }catch{
      report('We couldn’t confirm your signup. Check your connection and try again.');
    }finally{
      sending(false);
    }
  }
})();
