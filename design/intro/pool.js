// SPDX-License-Identifier: MIT
// Downbeat, in points on a 1440 × 900 stage. One clock for the web, the
// native compositor and the film. No images, fonts or external dependencies.
// DownbeatPool.paint(plate) draws the reusable parts; pose(seconds) returns
// [name, centreX, centreY, width, height, opacity], relative to stage centre.
globalThis.DownbeatPool=(()=>{
  const impact=.9,clamp=x=>Math.max(0,Math.min(1,x));
  const ease=x=>1-(1-clamp(x))**3;
  const smooth=x=>{x=clamp(x);return x*x*(3-2*x)};
  const color=(g,stops)=>{for(const [t,c] of stops)g.addColorStop(t,c);return g};
  const gloss=[[0,'#ffc698'],[.036,'#ff644b'],[.15,'#f12630'],[.31,'#9c0018'],[.6,'#39000c'],[.79,'#780013'],[.94,'#e90d30'],[1,'#ff967c']];
  function bead(p,x,y,r,long=1){
    p.save();p.translate(x,y);p.scale(r,r*long);
    p.beginPath();p.arc(0,0,1,0,Math.PI*2);
    p.fillStyle=color(p.createRadialGradient(-.32,-.4,0,0,0,1),gloss);p.fill();
    p.beginPath();p.ellipse(-.42,-.51,.35,.085,-.73,0,Math.PI*2);p.fillStyle='#ffdbc8';p.fill();p.restore();
  }
  // A thin sheet ejects from each side of the crater. Each raised finger
  // pinches behind a heavy bead. Trace the far and near lips separately.
  function crown(p,near){
    const tips=near?[[ -266,153,5],[-193,182,8],[-115,96,4],[-29,121,5],[63,82,3],[151,141,6],[245,178,9]]:
      [[-273,194,7],[-219,236,5],[-145,195,8],[-78,218,4],[9,171,6],[85,225,6],[166,182,4],[205,211,7],[273,152,4]];
    p.translate(0,116);
    const rim=new Path2D();rim.moveTo(-208,4);
    for(let i=0;i<tips.length;i++){
      const [x,h,r]=tips[i],f=x*.21;
      rim.bezierCurveTo(x-f,-h*.33,x-f*.68,-h*.74,x,-h);
      if(i===tips.length-1)break;
      const next=tips[i+1][0],mid=(x+next)*.4;
      const belly=near?18-42*(mid/240)**2:-48+32*(mid/240)**2;
      rim.bezierCurveTo(x-f*.63+4,-h*.75,x-f+4,belly-69,mid,belly-66);
    }
    rim.bezierCurveTo(222,-95,218,-26,202,2);
    const skin=new Path2D(rim);skin.bezierCurveTo(137,near?56:15,-135,near?56:12,-208,4);
    p.fillStyle=color(p.createLinearGradient(0,-240,0,42),near?[[0,'#ff4d38'],[.35,'#e91b31'],[.72,'#3c0012'],[.94,'#b00924'],[1,'#fa372e']]:[[0,'#f85244'],[.23,'#dc0a29'],[.67,'#720015'],[.93,'#fc2743'],[1,'#460011']]);p.fill(skin);
    p.save();p.clip(skin);
    for(const [x,h,r] of tips){
      for(const side of [-1,1]){
        p.beginPath();p.moveTo(x,-h);p.bezierCurveTo(x*.8,-h*.62,x*.88+side*10,-56,x*.63+side*28,41);
        p.bezierCurveTo(x*.81+side*6,0,x*.77,-h*.62,x,-h);
        p.fillStyle=color(p.createLinearGradient(x,-h,x,38),[[0,'#ffccb4'],[.35,'#ff4b3db8'],[.7,side<0?'#ed0029ad':'#2c000a66'],[1,'#64001400']]);p.fill();
      }
    }
    p.restore();
    for(const [w,c] of [[9,'#ff263844'],[4,'#ff443a'],[1.4,'#ffcfb7']]){p.strokeStyle=c;p.lineWidth=w;p.stroke(rim)}
    for(const [x,h,r] of tips)bead(p,x,-h,r,1.22);
  }
  function paint(plate){
    plate('heat',640,400,1,p=>{
      p.scale(1,.625);p.fillStyle=color(p.createRadialGradient(0,0,0,0,0,320),[[0,'#ff2739'],[.18,'#e30a22a8'],[.5,'#c600282a'],[1,'#c20a2100']]);p.fillRect(-320,-320,640,640);
    });
    // Unlike the backlight this reflection sits on the water, not black.
    plate('glint',256,128,1,p=>{
      p.scale(1,.5);p.fillStyle=color(p.createRadialGradient(0,0,0,0,0,128),[[0,'#ff634a'],[.22,'#ff033d99'],[1,'#d6001b00']]);p.fillRect(-128,-128,256,256);
    });
    plate('pool',1024,320,1.5,p=>{
      // Flat water, with a reflected strip light feathered at the horizon.
      p.scale(1,.28);p.fillStyle=color(p.createRadialGradient(0,0,0,0,0,510),[[0,'#db1233'],[.36,'#740215'],[.73,'#4a00176e'],[1,'#31001000']]);p.fillRect(-512,-512,1024,1024);
      for(const [y,w,h,a] of [[-42,500,9,.25],[-31,505,1,.6],[-24,304,2,.7],[-6,430,10,.35],[7,360,2,.48],[55,215,6,.5],[84,188,2,.55]]){
        p.globalAlpha=a;p.fillStyle=color(p.createLinearGradient(-w,0,w,0),[[0,'#ff294500'],[.45,'#ff522e'],[.57,'#ff9784'],[1,'#db0b2b00']]);p.fillRect(-w,y,2*w,h);
      }
    });
    plate('drop',144,202,2,p=>{
      const d=new Path2D('M0 -94C-4 -50 -53 -16 -53 30C-53 101 53 101 53 30C53 -16 4 -52 0 -94Z');
      p.shadowColor='#e1003180';p.shadowBlur=24;p.fillStyle=color(p.createRadialGradient(-23,-7,1,2,7,79),gloss);p.fill(d);p.shadowBlur=0;
      p.lineWidth=1.7;p.strokeStyle=color(p.createLinearGradient(0,-90,0,84),[[0,'#ff4156'],[.43,'#ff9872'],[.67,'#ce0821'],[1,'#ff6554']]);p.stroke(d);
      p.fillStyle='#ffd4c2';p.fill(new Path2D('M-41 18Q-40 -6 -12 -39Q-32 -6 -34 14Q-38 29 -41 18Z'));
      p.fillStyle='#ff625d';p.fill(new Path2D('M44 8Q60 48 18 69Q47 49 44 8Z'));
    });
    plate('wave',1000,260,2,p=>{
      // Refraction changes sign on the two sides of a crest. Break the
      // brightest arc into glints instead of scaling a stroked ellipse.
      p.scale(1,.26);
      const g=p.createRadialGradient(0,0,352,0,0,500);
      p.fillStyle=color(g,[[0,'#41001400'],[.3,'#45001470'],[.51,'#1c000bf0'],[.64,'#990016'],[.7,'#fd3343'],[.72,'#ff9474'],[.77,'#d90826'],[.84,'#460008a0'],[1,'#39001900']]);p.fillRect(-500,-500,1000,1000);
      for(const [x,a] of [[.55,.32],[1.67,.52],[3.41,.26],[4.45,.72],[5.32,.21]]){
        p.beginPath();p.arc(0,0,459,x,x+a);p.lineWidth=3;p.strokeStyle='#ffe9bfbe';p.stroke();
      }
    });
    for(const near of [false,true])plate(near?'lip':'crown',600,330,2,p=>crown(p,near));
    plate('spray',850,440,2,p=>{
      for(let i=0;i<43;i++){
        const side=i%2?1:-1,dist=(i*31%43)/43;
        const x=side*(42+365*dist),y=188-158-238*(1-dist*.58)*(.56+.44*Math.sin(8.32*i));
        bead(p,x,y,1.1+5.6*((i*11%43)/43)**3,1.32);
      }
    });
    plate('jet',260,260,2,p=>{
      const jet=new Path2D('M-124 108C-22 86 -40 30 -13 -38Q-5 -66 -14 -83C-35 -126 33 -129 14 -83Q6 -63 18 -20C41 53 4 70 124 108Q0 128 -124 108Z');
      p.fillStyle=color(p.createLinearGradient(-46,0,46,0),[[0,'#850018'],[.32,'#ff4738'],[.46,'#9a0319'],[.65,'#520010'],[1,'#eb152a']]);p.fill(jet);
      p.save();p.clip(jet);
      p.fillStyle=color(p.createLinearGradient(0,63,0,123),[[0,'#52000700'],[.75,'#59000e'],[.9,'#fb2842'],[1,'#700012']]);p.fillRect(-130,63,260,68);
      p.fillStyle='#ffa17c';p.fill(new Path2D('M-12 -39 Q-37 71 -48 63 Q-29 67 -12 -39Z'));p.restore();
      p.strokeStyle='#ff6260';p.lineWidth=1.4;p.stroke(jet);bead(p,0,-97,18,1.23);
    });
  }
  function pose(t){
    const rows=[],at=(id,x,y,w,h,a)=>{if(w>.5&&h>.5&&a>.002)rows.push([id,x,y,w,h,clamp(a)])};
    const s=t-impact,y=78,fall=clamp(t/impact),breath=smooth(t/.38),after=smooth((s-1.15)/1.6);
    const glow=.34*breath+.55*ease((s+.1)/.3)-.69*smooth((s-.23)/1.35);
    at('heat',0,y,1020+800*after,520+380*after,glow);
    at('pool',0,y,1600,350,breath*(1-after));
    const d=47+386*(1-fall**2),stretch=1+.24*fall**3;
    at('glint',0,y+d*.29,212-78*fall,48+95*fall,.68*fall*(1-smooth(s/.12)));
    const fallOff=smooth(t/.21)*(1-smooth(s/.08));
    at('drop',0,y-d-12*fall,84,119*stretch,fallOff*.18*fall**3);
    at('drop',0,y-d+59*ease(s/.1),85,119*stretch,fallOff);
    if(s<=0)return rows;
    // The outgoing wave, a returning wave and the capillary rings behind it.
    for(const [delay,reach,life,amp] of [[0,2160,2.78,.93],[.18,1740,2.55,.8],[.5,1320,2.18,.82],[.86,1070,1.91,.85]]){
      const k=(s-delay)/life;if(k<=0||k>=1)continue;
      const w=72+reach*(1-(1-k)**1.72);
      at('wave',0,y,w,w*.185,amp*ease(k*21)*(1-smooth((k-.43)/.57)));
    }
    const lift=(k,rise,land)=>ease(k/rise)*(1-smooth((k-rise)/(land-rise)));
    for(const [name,start,peak,end] of [['crown',0,.32,1.04],['jet',.49,.52,1.02],['lip',.01,.26,.92],['spray',.06,.57,1.27]]){
      const k=s-start,v=lift(k,peak,end);if(v<=0)continue;
      const jet=name==='jet',mist=name==='spray',w=jet?215:mist?825:614;
      const h=(jet?207:mist?394:270)*v;
      at(name,0,y+(name==='lip'?10:0)-h*(jet?.41:mist?.42:.345),w*(.18+.98*ease(k/(end*1.18))),h,smooth(k/.05)*(1-smooth((k-end+.25)/.25)));
    }
    const crest=lift(s-1.18,.2,.87);
    at('wave',0,y,770-635*ease((s-1.18)/.87),87*crest,.78*crest);
    return rows;
  }
  return {impact,paint,pose};
})();
