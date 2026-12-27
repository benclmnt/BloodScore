// SPDX-License-Identifier: MIT
// Master pulse: 160 quarters/minute either side of the clarinet.
const march=grid.scaffold;
// Bloodshot's first contact is frame 48. Round only at the picture clock.
const dropStart=Math.round(grid.impact*60)-48;
window.sequence={title:'Poster',hero:1.55,
  pitch:'Verdi’s Dies irae, Saint-Saëns’s Danse macabre and Berlioz’s March to the Scaffold. Every part played by BloodScore.',
  shots:[
    [0,'heartbeat','Opening','Wake the dead. A grey heart beats four times, filling with blood and becoming a notehead.'],
    [3,'live','Overture','The whole score opens on the run. The cursor is already moving.'],
    [6,'live','Winds','Follow the tremolos and the melody on adjacent staves.'],
    [9,'live','Brass','Hear any part. Spotlight the brass for two bars without losing the room.'],
    [12,'live','Strings','Reads your files. Twelve different formats pass through the tear sheet, from Band-in-a-Box to TablEdit.'],
    [15,'live','Drums','Exports to anything. The reel opens on PDF, PNG and SVG.'],
    [16.5,'live','Orchestra','WAV, MIDI, MusicXML and MEI accelerate into a blur. Cut to the harp.'],
    [18,'live','Midnight','Four harp strokes over a held D. The low strings start the waltz.'],
    [22.5,'live','Violin','Edit as it plays. Step down from F to E-flat in the third bar before the cursor gets there.'],
    [27,'live','Scordatura','Stay with the violin. Hear the altered string against the open A as the low brass joins in.'],
    [march[0],'live','Full score','Return to the full score on the downbeat.'],
    [march[6],'live','Clarinet','The idée fixe. Stay with the clarinet, not the conductor.'],
    [march[15],'suspension','The suspended note','A lone black G waits just above the top line of the staff.'],
    [march[24],'blade','The blade','A diagonal red blade drops through the stem. The page cuts to black in a spray of red ink.'],
    [march[25],'pizz','Pizzicato','Follow the notehead to the right and down across all five lines, one bounce per pluck.'],
    [march[28],'fall','Downbeat','The notehead falls clear of the staff and hits the pool. BloodScore and bloodscore.org.']
  ]
};
