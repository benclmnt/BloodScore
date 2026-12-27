// SPDX-License-Identifier: MIT
// [seconds, treatment, on-screen words, image, optional framing]. Cut points are musical beats.
// The piano counts quarters at 120. From 34–46 s the vocal reduction counts quarters at 160.
const cuts = window.sequence ? [window.sequence] : [
  {title:'First light',pitch:'A single note catches the light. Pull back through the piano, the orchestra and the whole score.',hero:3.35,shots:[
    [0,'lens',''],[6,'title','BloodScore'],[9,'glass','', 'piano','in'],[14,'type','Open the Ninth.'],
    [16,'glass','', 'ninth','out'],[20,'glass','', 'bach','pan'],[24,'type','Straight to the music.'],
    [27,'glass','', 'input','keys'],[31,'type','Find your voice.'],[34,'solo','Soprano'],[37,'solo','Alto'],[40,'solo','Tenor'],[43,'solo','Bass'],
    [46,'glass','', 'mix','pan'],[50,'type','Play it together.'],[53,'glass','', 'choir','in'],
    [57,'type','Every note you hear'],[60,'glass','played by BloodScore','piano','out'],[65,'end','BloodScore']
  ]},
  {title:'Poster',pitch:'A concert poster hits the press. A different word lands with every chord, and real pages become the printing blocks.',hero:3.3,shots:[
    [0,'press','p'],[2,'press','ff'],[4,'poster','Wake the|dead.'],[7,'rack','BloodScore','piano'],[11,'poster','Write|music.'],
    [14,'rack','Note by note.','input'],[18,'poster','Bach.'],[19,'rack','119 pages','bach'],[22,'poster','Beethoven.'],[24,'rack','The Ninth','ninth'],
    [28,'press','fff'],[30,'poster','Now,|one at a time.'],[34,'solo','Soprano'],[37,'solo','Alto'],[40,'solo','Tenor'],[43,'solo','Bass'],
    [46,'poster','Tutti.'],[48,'rack','All together','mix'],[52,'poster','Your scores.'],[54,'formats','MuseScore|MusicXML|Guitar Pro|MIDI'],
    [58,'rack','Your sound.','piano'],[62,'poster','Played by|BloodScore.'],[65,'end','BloodScore']
  ]},
  {title:'Separate parts',pitch:'A singer follows one red line through a paper score. Four threads separate for rehearsal, then weave back together.',hero:4.5,shots:[
    [0,'threads',''],[3,'threads','Four voices.'],[7,'folio','One score.','choir','scan'],[12,'threads','Where do I come in?'],
    [16,'folio','Follow the line.','choir','in'],[21,'folio','Open the mixer.','mix'],[26,'threads','Listen.'],[29,'folio','One part at a time.','mix','keys'],
    [34,'solo','Soprano'],[37,'solo','Alto'],[40,'solo','Tenor'],[43,'solo','Bass'],[46,'threads','Together.'],
    [50,'folio','From rehearsal','piano'],[55,'folio','to the concert hall.','ninth'],[60,'threads','Played by BloodScore.'],[65,'end','BloodScore']
  ]}
];
// Keep the original shot and board numbers for the screening room and site embeds.
const launchCut=cuts.findIndex(cut=>cut.title==='Poster');
const total=window.sequence?grid.total:72;
function beatAt(t){
  if(t>=grid.silence)return (t-grid.silence)/grid.regions[0].quarter;
  const beats=grid.scaffold;
  if(beats&&t>=beats[0]){
    const i=beats.findLastIndex(at=>at<=t);
    return i+(t-beats[i])/((beats[i+1]??beats[i]+25/60)-beats[i]);
  }
  if(grid.regions){
    const {start,quarter}=grid.regions.findLast(region=>region.start<=t);
    const b=(t-start)/quarter;
    return Math.abs(b-Math.round(b))<1e-9?Math.round(b):b;
  }
  return t<grid.join?t/grid.piano:t<grid.resume?(t-grid.join)/grid.voice:(t-grid.resume)/grid.piano;
}
// Both the printed boards and the screening room label the music at the cut.
// The reversed first bar precedes bar 1. The four solos interrupt the piano
// clock for twelve seconds, so the downbeat on the return is bar 17.
function cueFor([t,kind,words,image]){
  const picture=words.replaceAll('|',' ')||({
    lens:'A single note',threads:'Four threads',piano:'Piano score',ninth:'Beethoven’s Ninth',
    bach:'Goldberg Variations',input:'Entering notes',mix:'The mixer',choir:'Choir score'
  })[image||kind];
  if(grid.regions){
    if(t>=grid.scaffold[0]){
      const beat=beatAt(t);
      return {picture,music:kind==='fall'?'Room and drop':`Berlioz, bar ${Math.floor(beat/4)+1}, beat ${beat%4+1}`};
    }
    const {project,bar,meter}=grid.regions.findLast(region=>region.start<=t),beat=beatAt(t);
    const music=`${project==='verdi'?'Verdi':project==='bridge'?'Midnight bridge':'Saint-Saëns'}, bar ${bar+Math.floor(beat/meter)}, beat ${beat%meter+1}`;
    return {picture,music};
  }
  if(t<4*grid.piano)return {picture,music:'Reverse piano swell'};
  if(t>=grid.join&&t<grid.resume)return {picture,music:`${words} section, bars 5–6`};
  const beat=beatAt(t)+(t>=grid.resume?grid.join/grid.piano:0);
  return {picture,music:`Piano, bar ${Math.floor(beat/4)}, beat ${beat%4+1}`};
}
// Chrome accepts truncated PNGs and WebP at full dimensions. All plates,
// even unused cells in a playhead atlas, are opaque to the last pixel.
// Check that pixel when either byte count is unavailable.
function completePlate(image,expected){
  if(new URL(image.src).protocol==='file:')return true;
  const bytes=performance.getEntriesByName(image.src,'resource').at(-1)?.decodedBodySize;
  if(bytes&&expected)return bytes===expected;
  const probe=document.createElement('canvas');probe.width=probe.height=1;
  const pixel=probe.getContext('2d',{willReadFrequently:true});
  pixel.drawImage(image,image.naturalWidth-1,image.naturalHeight-1,1,1,0,0,1,1);
  return pixel.getImageData(0,0,1,1).data[3]===255;
}
function checkCuts(launchShots={}){
  if(Boolean(grid.regions)!==Boolean(window.sequence))throw Error('Mismatched cue sheet and soundtrack');
  for(const cut of cuts)cut.shots.forEach(([t,kind],i)=>{
    // The site packager checks the clock without a browser. At playback,
    // reject a cached renderer that would leave a new shot entirely black.
    if(window.sequence&&typeof document!=='undefined'&&!Object.hasOwn(launchShots,kind))throw Error('Unsupported shot: '+kind);
    // A cached mix and its own beat grid can agree but still play the drum
    // roll where the picture calls for hall air after the three plucks.
    if(kind==='fall'&&t!==grid.silence)throw Error('Mismatched film ending');
    const beat=beatAt(t);
    if(!Number.isInteger(beat)||i&&cut.shots[i-1][0]>=t)throw Error('Off grid: '+t);
  });
}
