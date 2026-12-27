// SPDX-License-Identifier: MIT
// One deterministic frame function for the contact sheets, scrubbing and the film recorder.
const film=(()=>{
  const player=new URL(document.currentScript.src),src=new URL('.',player);
  const logo=new Image(), RED='#dc1f3a', PAPER='#f2f2f2', BLACK='#0a0a0a', WARM='#f3ecdc';
  const {sin,cos,PI,exp,pow,min,max,abs}=Math;
  const clip=x=>max(0,min(1,x)), smooth=x=>clip(x)**2*(3-2*clip(x)), ease=x=>1-(1-clip(x))**4;
  const trackAsset=window.trackAsset??(promise=>promise);
  const pictures=['piano','choir','ninth','peters'];
  // Load companion scripts on the renderer's edition. Individual Studio
  // plates are shared across cuts and checked against the list on decode.
  function script(path){return new Promise((ok,fail)=>{
    const node=document.createElement('script');node.src=new URL(path+'.js'+player.search,src);
    node.onload=ok;node.onerror=()=>fail(Error('Cannot load '+path));document.head.append(node);
  })}
  // document.fonts.load() succeeds even for a missing family. Keep the film's
  // type independent of the embedding site's styles, including its wordmark.
  const type={
    Display:'../font/BloodScoreDisplay.woff2',
    Mono:'../font/BloodScoreMono-Regular.woff2',
    Edwin:'../font/Edwin-Italic.otf',
    Leland:'../font/Leland.otf'
  };
  async function loadType([name,path]){
    const url=new URL(path,src),face=new FontFace('Film'+name,`url("${url}")`);
    document.fonts.add(await trackAsset(face.load(),url.href));
  }
  async function loadTake([label,take]){
    const {start,frames,height,bytes}=take;
    const index=sequence.shots.findIndex(([at,kind,title])=>kind==='live'&&title===label&&Math.round(at*60)===start);
    if(index<0||Math.round(sequence.shots[index+1][0]*60)!==start+frames.length)throw Error('Mismatched footage: '+label);
    const image=new Image(),retake=take.mix||take.bands;
    image.src=new URL(`assets/live/${start}.png${retake?player.search:''}`,src);
    await trackAsset(image.decode().then(()=>{
      if(image.naturalWidth!==2880||image.naturalHeight!==height||!completePlate(image,bytes))throw Error('Incomplete take: '+label);
      take.image=image;
    }),image.src);
  }
  const launchShots={heartbeat:opening,live,suspension:scaffold,blade:scaffold,pizz:scaffold,fall:scaffold};
  const drop=new Image();
  const ready=Promise.all(window.sequence?[script('assets/live/index')]:[script('assets/plates'),script('optics')]).then(async()=>{
    // Even an empty 200 response fires onload. A null camera is valid for a
    // flat preview, but a missing binding would stop playback at the first plate.
    if(typeof levels==='undefined')throw Error('Incomplete film scripts');
    checkCuts(launchShots);
    if(window.sequence){
      if(sequence.shots.some(([,kind,label])=>kind==='live'&&!window.liveTakes?.[label]))throw Error('Incomplete Studio playback');
      drop.src=new URL('assets/drop.webp',src);
      await trackAsset(drop.decode().then(()=>{
        if(drop.naturalWidth!==5120||drop.naturalHeight!==4320||!completePlate(drop))throw Error('Incomplete drop');
      }),drop.src);
    }else{
      if(typeof optics==='undefined'||typeof plates==='undefined'||typeof plateBytes==='undefined')throw Error('Incomplete camera scripts');
      await script('twin');
    }
    logo.src=new URL('../logo/downbeat/mark.svg',src);
    await Promise.all([
      ...(window.sequence?Object.entries(liveTakes).map(loadTake):[twin.ready,...pictures.map(n=>twin.load(n))]),
      trackAsset(logo.decode(),logo.src),...Object.entries(type).map(loadType)
    ]);
  });
  // Outline of a Leland note from bscore's SVG export, recentered at its bounding box.
  const engraved=[-53.78,13.73,-53.78,27.97,-43.52,43.85,-16.71,43.85,17.71,43.85,53.79,15.72,53.79,-13.41,53.79,-32.94,37.24,-43.86,16.72,-43.86,-15.39,-43.86,-53.78,-16.72,-53.78,13.73];
  function outline(points){
    const path=new Path2D();path.moveTo(points[0],points[1]);
    for(let i=2;i<points.length;i+=6)path.bezierCurveTo(...points.slice(i,i+6));
    path.closePath();return path;
  }
  const glyph=outline(engraved);
  const rnd=x=>{const n=sin(x*56.23+1.243)*17382.327;return n-Math.floor(n)};
  // A loop of tiny exposure variations breaks up the broad glows without a random render seed.
  const grain=document.createElement('canvas');grain.width=grain.height=256;
  const g=grain.getContext('2d'),d=g.createImageData(256,256);
  for(let i=0;i<65536;i++){const v=rnd(i)*255;d.data.set([v,v,v,13],4*i)}g.putImageData(d,0,0);
  let c,w,half,scale,time,age,p,dur,dir,amp,beat,shot;
  function layer(fn){c.save();fn();c.restore()}
  function fill(col,x=-half,y=-540,width=w,height=1080){c.fillStyle=col;c.fillRect(x,y,width,height)}
  function light(x,y,r,col){const f=c.createRadialGradient(x,y,0,x,y,r);f.addColorStop(0,col);f.addColorStop(1,'rgba(110,0,12,0)');fill(f)}
  function text(str,y,size,col,font='Display',width=w*.9,x=0,align='center',outline=''){
    c.font=`${size}px Film${font}`;c.textAlign=align;c.textBaseline='alphabetic';c.fillStyle=col;
    const box=c.measureText(str);const h=box.actualBoundingBoxAscent-box.actualBoundingBoxDescent;
    if(outline){c.strokeStyle=outline;c.lineWidth=28;c.strokeText(str,x,y+h/2,width)}
    c.fillText(str,x,y+h/2,width);
  }
  function line(x1,y1,x2,y2,a,col){c.strokeStyle=col;c.lineWidth=a;c.beginPath();c.moveTo(x1,y1);c.lineTo(x2,y2);c.stroke()}
  function head(x,y,r,color){layer(()=>{c.translate(x,y);c.scale(r,r);c.fillStyle=color;c.fill(glyph)})}
  function pulse(){return exp(-6*(beat%1))}
  function lens(){
    fill(BLACK);
    const pull=smooth((age-3.4)/2.6), ignition=ease(age/1.5), strike=exp(-4*max(0,age-2))*(age>=2);
    const zoom=(min(1,w/1500)*(9-2.6*ignition)+.24*amp)*(1-.87*pull);
    light(0,0,half*1.2,`rgba(160,1,20,${ignition*(.37+amp*.15)})`);
    layer(()=>{
      c.rotate(-.23+.21*pull+.06*p);c.translate(0,110*(1-pull));
      for(let i=-2;i<=2;i++){
        const y=i*zoom*84;const length=w*ease((age-1.53-i*.09)/.86);
        const grad=c.createLinearGradient(-half,0,half,0);grad.addColorStop(0,'#580e1800');grad.addColorStop(.5,'#ef594b');grad.addColorStop(1,'#580e1800');
        c.globalAlpha=.62;line(-length,y,length,y,zoom*2,grad);
      }
      c.globalAlpha=ignition;
      c.translate(-70*(1-pull),0);c.scale(zoom,zoom);
      // Engraved contour, polished rim and the brushed face of the metal type.
      c.shadowColor='#f71932';c.shadowBlur=55*scale;
      const a=c.createLinearGradient(-35,-46,14,56);
      for(const [k,col] of [[0,'#ffd3ba'],[.18,'#ff4c42'],[.42,RED],[.86,'#7e001a'],[1,'#ff6744']])a.addColorStop(k,col);
      c.fillStyle=a;c.fill(glyph);c.shadowBlur=0;
      c.lineWidth=.58;c.strokeStyle='#ffa897';c.stroke(glyph);
      layer(()=>{
        c.clip(glyph);c.rotate(-.44);
        for(let i=-145;i<145;i++){
          const y=i*.48;line(-75,y,75,y,.18,`rgba(255,203,143,${.05+.24*rnd(i+820)})`);
        }
        const x=-80+185*smooth(age/4.4);
        const f=c.createLinearGradient(x-22,0,x+22,0);f.addColorStop(0,'#fff0');f.addColorStop(.5,'#ffe9c930');f.addColorStop(1,'#fff0');fill(f,-90,-90,180,180);
      });
      c.globalAlpha=smooth((age-3.5)/1.2);fill(RED,46,-320*ease((age-3.5)/1.7),7,320*ease((age-3.5)/1.7)-12);
    });
    c.globalAlpha=1;
    for(let i=0;i<185;i++){
      const x=(rnd(i+16)-.5)*w+40*sin(i+age*.5),y=520-((rnd(i+374)*1080+age*23)%1080);
      fill(`rgba(255,141,111,${rnd(i+45)*ignition*.64})`,x,y,1+rnd(i)*2,1+rnd(i)*2);
    }
    if(strike)light(-95,0,930,`rgba(255,140,83,${strike*.5})`);
    // Match the luminous head to the top of the first right-hand chord at (526,350).
    if(age>4.15)layer(()=>{
      const drift=smooth((age-4.15)/1.85);
      c.globalAlpha=smooth((age-4.15)/.68);
      plate('piano',0,{cx:526+194*drift,cy:350+100*drift,zoom:mix(7.4,min(w/1590,1.04),drift**.45),yaw:.23*drift,roll:-.035*drift,exposure:.45+.55*drift});
    });
  }
  const mix=(a,b,u)=>a+(b-a)*u;
  function plate(name,key=0,overrides={}){
    const camera={cx:720,cy:450,x:0,y:0,roll:0,yaw:0,pitch:0,zoom:1,aperture:14,focus:1,shutter:0,exposure:1,...overrides};
    const image=name==='bach'?twin.scroll(key):twin.frame(name,key);
    const result=optics?.project(image,name+key,c.canvas.width,c.canvas.height,w,camera);
    if(result)c.drawImage(result,-half,-540,w,1080);
    else layer(()=>{
      c.translate(camera.x,camera.y);c.rotate(camera.roll);c.scale(camera.zoom,camera.zoom);
      c.translate(-camera.cx,-camera.cy);c.beginPath();c.roundRect(0,0,1440,900,14);c.clip();c.drawImage(image,0,0,1440,900);
    });
  }
  function pagePosition(seconds){return 8*smooth((seconds-.4)/2.55)}
  function editPosition(){return min(8,Math.floor(age*2)+1)}
  function windows(name,cam){
    const u=smooth(p),fit=min(1.04,w/1600);
    light(-half*.5,120,half,'#ad061e63');
    if(name==='input'){
      plate(name,editPosition(),{cx:588+180*u,cy:352+16*u,zoom:mix(3.2,2.35,u)*min(1,w/1450),yaw:-.34+.38*u,pitch:.12,roll:-.032+.06*u,aperture:32});
    }else if(name==='bach'){
      const pages=pagePosition(age);
      plate(name,pages,{cx:780+180*u,cy:446,zoom:mix(fit,1.43,u),yaw:.19-.36*u,roll:.06-.09*u,shutter:(pages-pagePosition(age-1/120))*530});
    }else if(name==='mix'){
      plate(name,0,{cx:mix(810,515,u),cy:mix(809,672,u),zoom:mix(3.65,1.54,u)*min(w/1480,1),yaw:.38-.31*u,roll:-.033,pitch:.12,aperture:32});
    }else if(name==='ninth'){
      plate(name,0,{cx:mix(567,752,u),cy:mix(230,454,u),zoom:mix(2.61,fit,u),yaw:-.36+.5*u,pitch:.18-.27*u,roll:.05-.07*u,aperture:25});
    }else{
      const v=cam==='out'?1-u:u;
      plate(name,0,{cx:mix(836,720,v),cy:mix(378,450,v),zoom:mix(1.78,fit,v),yaw:.21-.4*u,pitch:-.14+.18*v,roll:.028-.06*u});
    }
  }
  function title(words){
    const inT=ease((age+.075)/.62),outT=smooth((age-dur+.32)/.32);
    const rise=65*(1-inT)-outT*29;
    light(0,rise,half*.9,`rgba(160,0,20,${.19+amp*.18})`);
    c.globalAlpha=inT*(1-outT);c.shadowColor='#fc20377d';c.shadowBlur=scale*(15+30*amp);
    c.translate(0,rise);const z=.94+.10*smooth(p);c.scale(z,z);
    text(words,0,words==='BloodScore'?332:215,RED,'Display',w*.81);c.shadowBlur=0;
  }
  function stamp(words){
    const bright=words!=='p';fill(bright?RED:BLACK);
    const color=bright?BLACK:RED,q=ease(age/.65),hit=pulse();
    layer(()=>{
      c.rotate(window.sequence?-.1:-.12+.04*p);c.translate(-w*.045,18);
      const r=(window.sequence?1.035-.035*q:1.35-.35*q+.05*hit)*min(w/1600,1);
      c.scale(r,r);
      for(let i=-2;i<=2;i++)line(-1600,i*122,1600,i*122,5,color);
      const mark={p:'\ue520',ff:'\ue52f',fff:'\ue530'}[words];
      c.font='1000px FilmLeland';c.textAlign='center';c.textBaseline='alphabetic';
      const box=c.measureText(mark), y=(box.actualBoundingBoxAscent-box.actualBoundingBoxDescent)/2;
      const z=min(1350/box.width,810/(box.actualBoundingBoxAscent+box.actualBoundingBoxDescent));
      c.scale(z,z);c.strokeStyle=bright?RED:BLACK;c.lineWidth=28/z;c.strokeText(mark,0,y);
      c.fillStyle=color;c.fillText(mark,0,y);
      c.scale(1/z,1/z);
      for(const side of [-1,1]){
        const x=side*812;
        line(x,-40,x,40,3,color);line(x-40,0,x+40,0,3,color);
        c.beginPath();c.arc(x,0,23,0,2*PI);c.lineWidth=3;c.strokeStyle=color;c.stroke();
      }
      for(let i=0;i<630;i++)fill(bright?'#f58d7333':'#c61d3022',rnd(i)*2800-1400,rnd(i+140)*1500-750,4*rnd(i+230),1+6*rnd(i));
    });
  }
  function tear(y,step){
    layer(()=>{c.translate(0,y);c.rotate(-.025);c.beginPath();
      for(let k=0;k<=100;k++)c.lineTo(-w*.505+w*.0101*k,-step*.39-rnd(k)*18);
      for(let k=100;k>=0;k--)c.lineTo(-w*.505+w*.0101*k,step*.39+rnd(k+50)*17);
      c.fillStyle=RED;c.fill();});
  }
  function poster(words,formats){
    const dark=shot%2, paper=dark?BLACK:WARM, ink=dark?WARM:BLACK;
    fill(paper);
    const rows=words.split('|'), step=min(348,850/rows.length);
    const chosen=formats?min(rows.length-1,Math.floor(age)):rows.length-1;
    layer(()=>{c.rotate(.025-.055*p);
      for(let i=0;i<rows.length;i++){
        const y=(i-(rows.length-1)/2)*step;const reveal=ease((age-i*.075)/.42);
        if(i===chosen)tear(y,step);
        const x=(i%2?1:-1)*(1-reveal)*w;
        text(rows[i],y,step*.94,i===chosen?BLACK:ink,'Display',w*(.85+.045*p),x);
      }
    });
  }
  function rack(words,name){
    fill(RED);
    const arrival=ease(age/.59),u=smooth(p),size=min(1380,w*.85),y=255+610*(1-arrival);
    const key=name==='bach'?pagePosition(age):name==='input'?editPosition():0;
    const feature=name==='input'||name==='mix';
    if(feature){
      // Cut a moving detail out of the real window. Keep the title clear of the paper.
      layer(()=>{
        c.beginPath();c.rect(-half,-170,w,730);c.clip();c.translate(0,185);windows(name);
      });
    }else{
      for(let i=3;i>0;i--)layer(()=>{
        c.translate(0,y+81);c.rotate((i-1.45)*(.11+.035*(1-u)));
        c.drawImage(twin.frame(['','piano','choir','ninth'][i]),-size/2,-size*.3125,size,size*.625);
      });
      plate(name,key,{y,zoom:size/1440*(.94+.065*u),roll:-.078+.088*u,yaw:.14-.24*u,pitch:-.09,shutter:name==='bach'?(key-pagePosition(age-1/120))*450:0});
    }
    text(words,-359+25*(1-arrival),228,BLACK,'Display',w*.86);
  }
  function threads(words,part=-1){
    fill(WARM);
    const focus=part>=0, throb=.68+.32*amp;
    const y0=focus?-45:words?139:95;
    for(let v=3;v>=0;v--){
      const lit=focus?part===v:v===0;
      const col=lit?RED:focus?'#b9b2a3':v===1?'#2e2022':v===2?'#7e6863':'#ad9488';
      layer(()=>{
        c.translate(0,y0);c.rotate(-.092+.025*sin(time*.48));
        const off=(v-1.5)*(focus?94:76);
        const path=(u,i)=>{
          const carrier=sin(PI*(2.3*u-.25*time)+v*1.31);
          const bow=sin(PI*(3*u-.13*time)+v*.54+i*.052);
          return off+(focus?49:171)*carrier*throb+bow*(focus?7:41)+i*(3+2*cos(u*8+time));
        };
        for(let i=-8;i<=8;i++){
          c.beginPath();for(let k=0;k<=155;k++){const u=k/155;c.lineTo((u-.5)*w*1.2,path(u,i))}
          c.lineWidth=i===0?3.4:1.25;c.strokeStyle=col;c.stroke();
        }
        if(lit||!focus){
          const u=focus?.25+.52*smooth(p):.5+.29*sin(time*.4+v*.87);
          head((u-.5)*w*1.2,path(u,0),lit?1.19:.6,col);
        }
      });
    }
    if(words)text(words,-363,148,BLACK,'Edwin',w*.84);
  }
  function folio(words,name,cam){
    fill(WARM);const u=smooth(p),fit=min(.93,w/1510);
    const strip=cam==='keys';
    layer(()=>{
      c.beginPath();c.rect(-half,-276,w,816);c.clip();
      if(cam==='scan'){
        const scan=twin.frame('peters'),x=w*.47,span=x*2,sh=span*scan.height/scan.width;
        c.translate(0,100);c.rotate(-.035+.067*u);c.translate(0,-100);
        c.drawImage(scan,-x,-sh*(.51+.08*u),span,sh);
        const wipe=1.14*smooth((p-.31)/.47)-.07;
        const edge=w*(wipe-.5);
        line(edge,-500,edge,670,12,RED);c.beginPath();c.rect(-w,-600,w+edge-5,1400);c.clip();fill(WARM,-w,-600,w*2,1400);
      }
      if(strip){
        const solo=age>=3?1:0;
        plate('mix',solo,{cx:mix(590,228,u),cy:786,zoom:min(4.3,w/314),y:110,roll:.028-.06*u,yaw:.19-.4*u,aperture:19});
      }else if(cam==='in'){
        plate(name,0,{cx:mix(882,1075,u),cy:472,y:120,roll:-.02-.04*u,yaw:.13-.29*u,zoom:mix(1.52,2.05,u)});
        // Carry the thread across the two soprano lines as a graphic, outside the UI.
        const x=mix(-.31,.31,u)*w;
        line(x,-276,x,540,3,RED);head(x,-245,.42,RED);
      }else{
        const width=1440*fit,offset=name==='mix'?95:w<1400?118:180;
        layer(()=>{c.translate(0,offset);c.rotate(-.023+.051*u);fill(RED,-width/2+23,-width*.3125+23,width,width*.625)});
        plate(name,0,{y:offset,zoom:fit,roll:-.023+.051*u,yaw:.06-.13*u});
      }
    });
    text(words,-397,138,BLACK,'Edwin',w*.88);
  }
  function solo(words){
    const k=shot-cuts[dir].shots.findIndex(([,kind])=>kind==='solo');
    if(dir===2){
      threads('',k);
      text(words,-394,164,BLACK,'Edwin',w*.85);
      // The four saved mixer states are the same divisi as the four recorded stems.
      const x=[198,634,1070,1506][k],span=k===3?216:434,width=span*min(2.26,w*.78/434);
      layer(()=>{
        c.translate(0,370+22*(1-ease(age/.6)));c.rotate(-.022+.025*smooth(p));
        const h=width*137/span;
        fill(RED,-width/2+12,12-h/2,width,h);
        c.drawImage(twin.frame('mix',k+1),x,1597,span,137,-width/2,-h/2,width,h);
      });
      return;
    }
    if(dir===launchCut){
      fill(k%2?BLACK:RED);
      for(let j=-2;j<=2;j++){
        const offset=j*(1-.24*smooth(p))*350+140*(1-ease(age/.5));
        text(words,offset,370,j===0?WARM:k%2?RED:BLACK,'Display',w*(.91-.03*p));
      }
    } else {
      light(0,0,half,'#b20e2545');
      for(let j=0;j<4;j++){
        const y=(j-1.5)*163+121;
        for(let i=-2;i<=2;i++)line(-half,y+i*14,half,y+i*14,2,k===j?'#ce2438':'#473035');
        if(k===j){c.shadowBlur=48*scale;c.shadowColor=RED;head((smooth(p)-.5)*w*.74,y,1.55,RED);c.shadowBlur=0}
      }
      text(words,-344,216,PAPER,'Display',w*.84);
    }
  }
  // Reassemble the unscaled Studio window first so the camera can never
  // introduce filtering seams at the edges of the playhead or the clock.
  let native;
  function playback(label,frame){
    if(!native){
      const image=document.createElement('canvas');
      image.width=2880;image.height=1800;
      native=image.getContext('2d',{alpha:false});
    }
    const {image:atlas,start,patches,frames,bands,continuation}=liveTakes[label==='Clarinet'?'Full score':label];
    const i=frame-start,band=bands?.findLast(b=>b.first<=i);
    if(band)native.drawImage(atlas,0,band.v,2880,band.h,0,band.y,2880,band.h);
    else native.drawImage(atlas,0,0,2880,1800,0,0,2880,1800);
    for(const id of frames[i]??continuation[i-frames.length]){
      const [u,v,a,b,x,y]=patches[id];native.drawImage(atlas,u,v,a,b,x,y,a,b);
    }
    return band;
  }
  // Use programme time for the torn strip: the export card crosses a cut.
  const cards=[[0,3,'Wake the dead.'],[3,4.5,'Opens instantly.'],[9,12,'Hear any part.'],
    [12,15,'Reads your files.'],[15,18,'Exports to anything.'],[22.5,24.75,'Edit as it plays.']];
  // Eight beats with two neighbours above and below. Never wrap a name
  // back into view, even on the first and last exposures.
  const formats=['Band-in-a-Box','PowerTab','MuseScore','MusicXML','Guitar Pro','MIDI',
    'MEI','MNX','Capella','Overture','Bagpipe','TablEdit'];
  const outputs=['PDF','PNG','SVG','WAV','MIDI','MusicXML','MEI'];
  let reel;
  function exportReel(){
    // One turn of the reel. Lengthen the shutter as the reel accelerates
    // so the fast tail blurs instead of strobing backwards.
    const pitch=222;
    if(!reel){
      reel=document.createElement('canvas');reel.width=1120;reel.height=pitch*outputs.length;
      const ink=reel.getContext('2d');ink.font='214px FilmDisplay';ink.fillStyle=WARM;ink.textAlign='center';
      for(const [i,word] of outputs.entries()){
        const box=ink.measureText(word);
        ink.fillText(word,560,pitch*(i+.5)+(box.actualBoundingBoxAscent-box.actualBoundingBoxDescent)/2,1050);
      }
    }
    const tick=(time-15)/grid.regions[0].quarter,drive=max(0,tick-4);
    const pos=tick/2+.13*drive**4,shutter=min(900,14+drive**3*49);
    const samples=min(90,Math.ceil(shutter/6));
    c.beginPath();c.rect(-half,-202,w,712);c.clip();c.globalCompositeOperation='lighter';
    c.globalAlpha=(.78-.37*smooth(drive/1.6))/samples;
    for(let i=0;i<samples;i++){
      const y=154-pitch*(pos+.5)-shutter*((i+.5)/samples-.5);
      const first=y-reel.height*Math.ceil((y+202)/reel.height);
      c.drawImage(reel,-560,first);c.drawImage(reel,-560,first+reel.height);
    }
  }
  function typesheet(){
    supertitle();
    if(time>=15)return exportReel();
    const active=Math.floor(beat);
    c.rotate(.012-.024*p);
    layer(()=>{c.rotate(.025);tear(150,176)});
    for(let i=0;i<5;i++){
      const row=i-2;
      text(formats[active+i],150+row*135+Math.sign(row)*25,row?148:166,row?WARM:BLACK,'Display',w*.9);
    }
  }
  function supertitle(){
    for(const [start,end,words] of cards)if(time>=start&&time<end)layer(()=>{
      const pressure=1+.045*exp((start-time)*9)-.045*smooth((time-end+.12)/.12);
      c.translate(0,-375);c.rotate(-.028);c.scale(pressure,pressure);
      c.beginPath();
      for(let i=0;i<=100;i++)c.lineTo(w*(i/96-.52),-123-9*rnd(i));
      for(let i=100;i>=0;i--)c.lineTo(w*(i/96-.52),123+9*rnd(100+i));
      c.fillStyle=RED;c.fill();text(words,0,222,BLACK,'Display',w*.86);
    });
  }
  const baseline=82,headSize=2.25;
  const magnification=()=>min(1.3,w/1080);
  // Orthographic anterior view. Model in 500 units, +z towards the lens.
  // Rasterise the myocardium, great vessels and coronary tree into one
  // depth buffer. Lighting and both distance fields are baked just once.
  function sculpture(n){
    const plate=document.createElement('canvas');plate.width=plate.height=n;
    const ctx=plate.getContext('2d'),pixels=ctx.createImageData(n,n),data=pixels.data;
    const field=()=>new Float32Array(n*n),z=field().fill(-500),albedo=field(),s=n/500;
    function mass(x,y,d,a,b,r,light=1,blend=0){
      const l=Math.ceil((250+x-a)*s),right=(250+x+a)*s;
      for(let j=Math.ceil((250+y-b)*s);j<(250+y+b)*s;j++){
        const span=1-((j/s-250-y)/b)**2;
        for(let i=l;i<right;i++){
          const q=span-((i/s-250-x)/a)**2;if(q<=0)continue;
          const h=d+r*Math.sqrt(q),k=j*n+i;
          if(h>z[k])albedo[k]=light;
          const overlap=blend?max(0,1-abs(z[k]-h)/blend):0;
          z[k]=max(z[k],h)+blend*overlap**2/4;
        }
      }
    }
    // Tapered Catmull-Rom sweeps. Coronaries hug the finished surface
    // rather than crossing the grooves and casting detached shadows.
    function tube(points,light,skin){
      for(let i=1;i<points.length;i++){
        const b=points[i-1],a=points[i-2]||b,c=points[i],d=points[i+1]||c;
        const steps=Math.ceil(Math.hypot(c[0]-b[0],c[1]-b[1])*s);
        for(let j=0;j<steps;j++){
          const t=j/steps;
          const at=k=>b[k]+.5*t*(c[k]-a[k]+t*(2*a[k]-5*b[k]+4*c[k]-d[k]+t*(3*(b[k]-c[k])+d[k]-a[k])));
          const x=at(0),y=at(1),r=at(2);
          const depth=skin?skin[Math.round((y+250)*s)*n+Math.round((x+250)*s)]-.34*r:at(3);
          mass(x,y,depth,r,r,r,light);
        }
      }
    }
    // Superior vena cava, pulmonary veins, arch and its three branches.
    const vessel=points=>tube(points,.91);
    vessel([[-98,-34,32,-12],[-109,-119,23,-20],[-119,-176,24,-17]]);
    for(const y of [-66,-26])vessel([[75,y,25,-30],[154,y-12,16,-33],[195,y-33,15,-15]]);
    vessel([[-39,-31,45,16],[-39,-119,37,30],[-19,-164,35,18],[23,-174,35,-2],[77,-151,32,-26],[83,-58,35,-53]]);
    for(const [x,y,r] of [[-33,-224,17],[10,-235,13],[48,-218,12]]){
      vessel([[x+7,-153,r+8,8],[x+3,-194,r,0],[x,y,r,11]]);
      mass(x,y-4,22,r*.78,r*.46,3,.12);
    }
    mass(-119,-184,2,20,10,5,.16);
    // Ventricular walls taper down to the apex on the patient's left.
    // Run a sulcus down the septum before laying in the paired vessels.
    for(let j=0;j<n;j++){
      const y=j/s-250,t=(y+87)/311;if(t<=0||t>=1)continue;
      const width=335*Math.sqrt(t*(1-t))*(1.28-.65*t);
      for(let i=0;i<n;i++){
        const x=i/s-250,u=(x+22-138*t**1.85)/width;if(abs(u)>=1)continue;
        const groove=x-37-.0023*(y-30)**2+6*sin(y/19);
        const twist=.51*y+.19*x+.001*x*x+sin(.07*x)+.07*y*sin(x*.038);
        const fibre=.24*sin(twist)+.13*sin(1.7*y+.57*x+twist)+.09*sin(3*twist+.028*y);
        const depth=width*.82*Math.sqrt(1-u*u)-12*exp(-groove*groove/180)+fibre;
        const k=j*n+i;if(depth>z[k]){z[k]=depth;albedo[k]=.89+.044*sin(.17*y+.08*x+twist*.3)+.04*fibre}
      }
    }
    // Atria, wrinkled auricles and the pulmonary trunk crossing the aorta.
    mass(-105,-48,25,65,79,64,.84,14);mass(-135,-22,41,38,53,45,.92,12);
    mass(94,-55,12,63,59,58,.8,10);
    vessel([[-19,-28,47,61],[9,-78,39,71],[39,-123,33,49],[106,-140,28,12],[162,-149,25,22]]);
    mass(173,-154,41,12,20,5,.18);
    for(const [x,y,d,r] of [[-93,-81,60,39],[-71,-91,69,28],[-51,-87,80,20],[-62,-70,74,25],[-84,-66,76,28],
      [115,-65,53,41],[93,-84,64,30],[69,-85,77,24],[54,-66,83,22],[83,-61,70,28]])mass(x,y,d,r,r*.83,r,.95,10);
    const skin=z.slice(),branch=(points,value=.8)=>tube(points,value,skin);
    branch([[64,-67,7],[57,-42,8],[35,-12,6],[37,32,6],[43,68,5],[62,110,4],[72,156,3],[104,204,1]],1.21);
    branch([[51,-55,5],[36,-29,5],[25,-7,4],[28,36,4],[35,70,3],[55,112,2],[58,140,1]],.58);
    branch([[-47,-73,6],[-73,-55,6],[-104,-25,5],[-133,-6,4],[-152,29,2]],1.16);
    branch([[-93,-36,4],[-83,8,4],[-86,35,3],[-61,82,2],[-35,125,.6]]);
    branch([[54,-52,5],[84,-28,5],[126,-25,4],[151,-8,1]],1.14);
    for(let i=0;i<17;i++){
      const dir=i%2?1:-1,y=i*9-22,x=34+max(0,y-51)*.35;
      const dx=dir*(24+62*rnd(53+i)),dy=20+48*rnd(71+i);
      branch([[x,y,2.7],[x+dx*.32,y+dy*.19,2],[x+dx*.62,y+dy*.68,1.5],[x+dx,y+dy,.45]],i%3?1.08:.72);
      branch([[x+dx*.32,y+dy*.19,1.3],[x+dx*.42,y+dy*.6,.85],[x+dx*.53,y+dy,.35]]);
    }
    const tone=field(),tide=field();
    for(let k=n;k<z.length-n;k++)if(z[k]>-400){
      const x=k%n,y=Math.floor(k/n),grain=rnd(k)-.5;
      const dx=z[k-1]-z[k+1]+grain*.14,dy=z[k-n]-z[k+n]+grain*.22,d=2/s;
      const inv=1/Math.sqrt(dx*dx+dy*dy+d*d);
      const key=max(0,(d*.6-.5*dx-.62*dy)*inv),rim=max(0,(.93*dx-.38*dy-.12*d)*inv);
      const spec=max(0,(.904*d-.26*dx-.34*dy)*inv)**30;
      let shadow=0;
      for(const a of [4,10,21,38])if(y>=a)shadow=max(shadow,clip((z[k-a*n-Math.round(.7*a)]-z[k]-a*.66)/a));
      tone[k]=(.19+.74*key+.4*rim+grain*.08)*albedo[k]*(1-.52*shadow)+spec*.34;
      tide[k]=y/n+.024*sin(.043*x+.06*y)+.02*cos(x*.106)+.014*grain;
    }
    // Interpolate signed distances, not opacity: the branches retract into
    // the outline and the body keeps its mass right up to the last beat.
    function distance(mask){
      const a=field();
      for(let i=1;i<a.length;i++)a[i]=mask(i)===mask(i-1)?min(a[i-1]+1,i>=n&&mask(i)===mask(i-n)?a[i-n]+1:1):0;
      for(let i=a.length-2;i>=0;i--)a[i]=min(a[i],a[i+1]+1,i+n<a.length?a[i+n]+1:1);
      for(let i=0;i<a.length;i++)if(!mask(i))a[i]*=-1;
      return a;
    }
    ctx.translate(n/2,n/2);ctx.scale(n/108,n/108);ctx.fill(glyph);
    const ink=ctx.getImageData(0,0,n,n).data;
    const heart=distance(i=>z[i]>-400),note=distance(i=>ink[i*4+3]>127);
    return (m,flood)=>{
      for(let k=0;k<z.length;k++){
        const edge=mix(heart[k],note[k],m);data[4*k+3]=255*clip(edge+.5);if(edge<-.5)continue;
        const red=smooth((flood*1.2+tide[k]-1)/.2),l=tone[k],grey=l*166;
        const flat=max(smooth(m),smooth(m*4)*(1-clip(heart[k]/(1+m*35))));
        data[k*4]=mix(mix(grey,l*226,red),220,flat);
        data[k*4+1]=mix(mix(grey,l*l*39,red),31,flat);
        data[k*4+2]=mix(mix(grey,l*61,red),58,flat);
      }
      ctx.putImageData(pixels,0,0);return plate;
    };
  }
  let heart;
  function opening(){
    // Both contractions stay anchored right through the fourth release.
    const t=(beat%2)*grid.regions[0].quarter;
    const first=smooth(t/.025)*(1-smooth((t-.035)/.065));
    const echo=smooth((t-.095)/.04)*(1-smooth((t-.135)/.17));
    // A second expansion of the entire rim reads as a second red flash.
    // Let the echo lift the shoulders while the sides are still settling.
    const squeeze=1-smooth(t/.016),swell=.18*first+.17*smooth(t/.025)*(1-smooth((t-.135)/.17));
    layer(()=>{
      c.translate(0,baseline);c.rotate(-.05*first);
      c.scale(1+swell+.03*squeeze-.01*echo,1+swell-.08*squeeze+.019*echo);
      const morph=smooth((time-1.55)/1.07),blood=smooth(time/1.75);
      if(morph===1)head(0,0,headSize,RED);
      else{
        heart??=sculpture(640);
        const r=mix(215,54*headSize,morph);
        c.drawImage(heart(morph,blood),-r,-r,2*r,2*r);
      }
    });
    supertitle();
  }
  // Reframe on barlines only. Track the slower lines a few spaces across
  // the paper, never the sixteenths (a fast pan there flashes at 12 Hz).
  // Centre in 720 px proof coordinates, then scale each staff to 80 px
  // on the square print or 104 px at full width.
  function view(label){
    switch(label){
      case 'Overture':return [w>1080?311:195,284.5,3.4/magnification()];
      case 'Winds':return [328+16*smooth(p),155,12];
      case 'Midnight':return [w>1080?355:beat<6?326:413,96,6.35];
      case 'Violin':case 'Scordatura':
        if(beat<6)return [247,204,21];
        return [[294,423,556][Math.floor(beat/6)-1],210,5];
      case 'Full score':case 'Clarinet':
        if(beat<4&&w>1080)return [141,192,7.4];
        return [beat<4?100:189+16*smooth((beat-4)/8),192,9.6];
    }
  }
  function live(words,frame){
    if(time>=12&&time<18)return typesheet();
    const {image,mix:bank}=liveTakes[words],width=w*.94;
    if(bank){
      const [u,v,a,b]=bank,ride=grid.regions.find(r=>r.name==='brass').spot;
      const spot=clip(min(age,dur-age)/ride.ramp),level=4*spot;
      const span=min(width,a)*(.91+.09*sin(PI*p)),height=span*b/a,y=145-height/2;
      const state=i=>c.drawImage(image,u+i%2*a,v+Math.floor(i/2)*b,a,b,-span/2,y,span,height);
      state(Math.floor(level));
      if(level%1)layer(()=>{c.globalAlpha=level%1;state(Math.ceil(level))});
      layer(()=>{
        c.globalAlpha=.68*spot;
        for(const x of [-.5,.3])fill(BLACK,x*span,y,.2*span,height);
      });
    }else{
      const band=playback(words,frame),[center,y,unit]=view(words),z=unit*magnification();
      const spread=words==='Overture',edit=words==='Violin'&&beat<6;
      const height=spread?660:edit?644:(words==='Midnight'?298:400)*min(magnification(),1.21),a=width/z,b=height/z;
      const x=min(center,(words==='Midnight'?717:678)-a/2);
      const f=age*60,pop=spread?.92+.11*smooth(f/3)-.03*smooth((f-3)/5):1;
      const {cx,cy,z:d}=band??{cx:360,cy:245,z:4};
      // Punch in around the selected head, with the whole page on the
      // same plane. Even the peak stays below the 1575% Studio exposure.
      let left=1440+d*(x-cx-a/2),top=980+d*(y-cy-b/2),r=1;
      if(edit&&beat>=3){
        const [u,v,s,t]=liveTakes.Violin.edit;
        r+=.14*exp(-4*(beat-3));
        left+=(u+s/2-left)*(1-1/r);top+=(v+t/2-top)*(1-1/r);
      }
      c.drawImage(native.canvas,left,top,d*a/r,d*b/r,-width*pop/2,(spread||edit?145:baseline)-height*pop/2,width*pop,height*pop);
    }
    supertitle();
  }
  // Skip Bloodshot's airborne sphere. The note itself makes contact, at
  // the same centre as the first frame of liquid, then follow the jet.
  const contact=48,follow=164,drift=.18;
  function tracking(f,width){
    return [width*drift*(1-smooth((f-contact)/20)),follow*(1-smooth((f-contact)/36))];
  }
  function pool(f){
    const width=w*288/1080,[x,y]=tracking(f,w);
    c.drawImage(drop,f%10*512+(512-width)/2,Math.floor(f/10)*288,width,288,x-half,y-540,w,1080);
  }
  // G5, one half-space above the top line. Use the engraved head's own
  // height as one space and the standard three-and-a-half-space stem.
  const space=164,hang=-2.5*space,size=space/87.71,stem=-50*size;
  const cut=hang+116,tail=hang+3.5*space-cut;
  // The cut and the loose foot recoil towards one another. Constrain link
  // lengths and damp relative motion only. Cache 240 Hz for random seeks.
  function stringFall(){
    const count=32,length=tail/count,hz=240,frames=[];
    const chain=Array.from({length:count+1},(_,i)=>{
      const vx=1900*exp(-i/3)+360*cos(i*.42)-860*sin(i*.21);
      const vy=1260*exp(-i/7)-1370*exp((i-count)/6);
      return {x:0,y:i*length,px:-vx/hz,py:i*length-vy/hz};
    });
    function join(a,b,d,limit=false){
      const x=b.x-a.x,y=b.y-a.y,r=Math.hypot(x,y);
      if(limit&&r>d)return;
      const k=.5*(1-d/r);
      a.x+=k*x;a.y+=k*y;b.x-=k*x;b.y-=k*y;
    }
    for(let tick=0;tick<=hz;tick++){
      const cx=chain.reduce((a,b)=>a+b.x,0)/chain.length;
      const cy=chain.reduce((a,b)=>a+b.y,0)/chain.length;
      frames.push(chain.map(({x,y})=>[x-cx,y-cy]));
      for(const a of chain){
        const vx=(a.x-a.px)*.997,vy=(a.y-a.py)*.997;
        a.px=a.x;a.py=a.y;a.x+=vx;a.y+=vy;
      }
      for(let k=0;k<10;k++){
        for(let i=0;i<count-1;i++)join(chain[i],chain[i+2],length*1.67,true);
        for(let i=0;i<count;i++)join(chain[i],chain[i+1],length);
      }
    }
    return t=>frames[Math.round(t*hz)];
  }
  let string;
  function severed(t){
    string??=stringFall();
    layer(()=>{
      c.translate(stem-164*t,cut+tail/2+930*t*t+260*t);
      c.lineJoin='round';c.lineCap='round';c.lineWidth=19;c.strokeStyle='#554e4c';
      c.beginPath();for(const [x,y] of string(t))c.lineTo(x,y);c.stroke();
    });
  }
  // The lower edge crosses the stem on the chord. Ink leaves the cut
  // in long flecks, breaks up into drops and falls away behind the pan.
  function blade(t){
    if(t<-.18||t>.32)return;
    // The lower edge of a 35 degree slash, not a vertical playhead.
    // Run the ends well into the wings so neither cap crosses the page.
    const slope=Math.tan(35*PI/180),span=w+200;
    const y=cut-34*Math.hypot(1,slope)+6800*t+6200*t*t;
    line(stem-span,y-span*slope,stem+span,y+span*slope,68,RED);
    if(t<0)return;
    for(let i=1;i<=42;i++)layer(()=>{
      const vx=(rnd(3*i)-.54)*3940,vy=rnd(3*i+1)*1160+180;
      const r=(4+15*rnd(3*i+2))*(1-smooth((t-.125)/.195));
      c.translate(stem+vx*(t+.025),cut+vy*t+2120*t*t);
      c.rotate(Math.atan2(vy+4240*t,vx));
      c.beginPath();c.ellipse(0,0,r*(1+2*(1-smooth(t/.17))),r*.63,0,0,2*PI);
      c.fillStyle=i%3?'#9f2035':RED;c.fill();
    });
  }
  function scaffold(){
    const elapsed=time-march[24],f=time*60-dropStart;
    if(f>=150-1e-6){
      c.drawImage(logo,-107,-329,214,214);
      text('BloodScore',62,274,WARM,'Display',w*.84);
      text('bloodscore.org',260,62,WARM,'Mono',w*.88);
      return;
    }
    if(f>=contact-1e-6)return pool(Math.floor(f+1e-6));
    const t=max(0,elapsed),flight=grid.impact-march[24],waiting=elapsed<0;
    const plunge=clip((time-march[27])/(grid.impact-march[27]));
    // Camera moves only right and down. The note crosses all five lines
    // before it leaves the last ruling and meets the pool.
    const run=.42*w*t,pan=run-w*drift*(1-(1-clip(t/1.85))**2);
    const down=s=>190*s,track=down(t)+390*plunge**2;
    if(waiting)fill('#f8f8f8');
    c.translate(-pan,-track);
    // Light ink against black, kept below the flash threshold on the pan.
    const ink=waiting?BLACK:'#888378';
    for(let i=-2;i<=2;i++)line(-half,i*space,half+pan,i*space,9,ink);
    line(.56*w,-2*space,.56*w,2*space,11,ink);
    if(waiting)line(stem,hang+16,stem,cut+tail,19,BLACK);
    else if(t<1)severed(t);
    blade(elapsed);
    // Rebound in the shape and the roll, never in the centre of the note.
    let y=hang,last=hang,squash=0;
    for(let i=25;i<=27;i++){
      const u=clip((time-march[i-1])/(march[i]-march[i-1]));
      const landing=[-1,1,2][i-25]*space-down(march[i]-march[24]);
      y+=(landing-last)*u*u;last=landing;
      squash+=exp(-(((time-march[i])/.055)**2));
    }
    y+=(115+follow-last)*plunge**2;
    c.translate(run,y+track);
    c.scale(1+.17*squash,1-.19*squash+.2*plunge**6);
    c.rotate(4*PI*t/flight);head(0,0,mix(size,headSize,plunge**3),waiting?BLACK:RED);
  }
  function end(){
    const color=dir===2?BLACK:PAPER;fill(dir===2?WARM:BLACK);
    if(dir===0)light(0,-70,680,'#8b041638');
    const settle=.965+.035*smooth(p);c.scale(settle,settle);
    const r=204*(1+.06*sin(p*5)+.04*amp);
    c.globalAlpha=ease(age/.42);c.drawImage(logo,-r/2,-341-r/2,r,r);
    text('BloodScore',-70,266,color,'Display',w*.82);
    text('Wake the dead.',84,86,RED,'Edwin');
    text('bloodscore.org',204,52,color,'Mono',w*.88);
    c.globalAlpha=.86*smooth(age-.5);
    text('Verdi, Messa da Requiem: Dies irae.',324,40,color,'Edwin');
    text('Piano arrangement by Steven Wan (public domain).',380,40,color,'Edwin',w*.88);
    text('Played by BloodScore.',436,40,color,'Edwin');
  }
  function draw(canvas,index,frame){
    const cut=cuts[index];
    // Keep the frame clock through the envelope and grain lookups. Going
    // through seconds and back can repeat a frame just before a shutter sample.
    frame=min(total*60-1,max(0,frame));
    dir=index;time=frame/60;
    shot=cut.shots.findLastIndex(([start])=>time>=start);
    const [start,kind,words,name,cam]=cut.shots[shot];
    dur=(cut.shots[shot+1]?.[0]??total)-start;age=time-start;p=age/dur;
    const fi=Math.floor(frame);amp=(levels[fi]+(levels[fi-1]||0)+(levels[fi-2]||0))/765;
    beat=beatAt(time);
    c=canvas.getContext('2d',{alpha:false});scale=canvas.height/1080;w=canvas.width/scale;half=w/2;
    c.setTransform(scale,0,0,scale,canvas.width/2,canvas.height/2);
    c.imageSmoothingQuality='high';fill(BLACK);
    layer(()=>{
      if(window.sequence)return launchShots[kind](words,fi);
      switch(kind){
        case 'lens':lens();break;
        case 'title':case 'type':title(words);break;
        case 'glass':windows(name,cam);if(words){fill(BLACK,-half,289,w,251);text(words,401,118,PAPER)}break;
        case 'press':stamp(words);break;
        case 'poster':case 'formats':poster(words,kind==='formats');break;
        case 'rack':rack(words,name);break;
        case 'threads':threads(words);break;
        case 'folio':folio(words,name,cam);break;
        case 'solo':solo(words);break;
        case 'end':end();break;
      }
    });
    layer(()=>{
      // Overlay alone has almost no effect in deep shadow. Add an independent, much
      // finer exposure floor in the optical cut so the red vignette survives 8-bit output.
      c.fillStyle=c.createPattern(grain,'repeat');
      if(dir===0){
        c.globalAlpha=.36;c.translate(17,0);c.fillRect(-half-17,-540,w,1080);c.translate(-17,0);c.globalAlpha=1;
      }
      c.globalCompositeOperation='overlay';
      const delta=(fi*13)%256;c.translate(delta,0);c.fillRect(-half-delta,-540,w,1080);
    });
    if(time>71.35)fill(`rgba(10,10,10,${smooth((time-71.35)/.65)})`);
    return shot;
  }
  return {ready,draw,tracking,contact};
})();
