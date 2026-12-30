// SPDX-License-Identifier: MIT
// Site copy and excerpts. Fail the build when an upstream example disappears.
import { readFileSync } from 'node:fs';

export const repo = 'https://github.com/benclmnt/BloodScore';
// Pin every download to the release these instructions describe, not the latest tag.
export const version = '0.1.2';
export const release = `${repo}/releases/tag/v${version}`;
export const lineage = 'Based on MuseScore Studio (GPL-3.0). Not affiliated with MuseScore.';
const skillsZip = `${repo}/archive/refs/tags/v${version}.zip`;
export const source = path => repo + '/blob/main/' + path;
export const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
export const escape = s => s.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
export const code = s => '<pre><code>' + escape(s.trim()) + '</code></pre>';
const readme = read('../README.md');
const numbers = read('../docs/numbered-notation.md');
const agents = read('../docs/agents.md');
const skill = read('../skills/bloodscore-transcribe/angka.md');
function pick(text, pattern) {
  const value = text.match(pattern)?.[1];
  if (!value) throw Error('Missing documentation excerpt ' + pattern);
  return value.trim();
}
// Only the inline syntax used by the selected paragraphs.
export function inline(s) {
  return escape(s.replace(/\n */g, ' ')).replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\[([^\]]+)\]\((https:\/\/[^)]+)\)/g, '<a href="$2">$1</a>');
}
const macBin = '/Applications/BloodScore.app/Contents/MacOS';
const archive = arch => `BloodScore-studio-${version}-${arch}-linux-gnu.tar.gz`;
export const platforms = [
  {
    name: 'macOS', files: [['macOS', 'BloodScore.dmg']],
    requirements: 'macOS 15+, Apple silicon.',
    install: 'Open the DMG and drag BloodScore to Applications. On first launch, macOS blocks the unsigned app: click Done, then open System Settings → Privacy & Security and click Open Anyway.',
    shell: 'In Terminal, with BloodScore in Applications:',
    command: `export PATH="${macBin}:$PATH"`
  },
  {
    name: 'Windows', preview: true, files: [['Windows', 'BloodScore-windows-x64.zip']],
    requirements: 'Windows 10/11, x64.',
    install: 'Extract the ZIP and open studio.exe. If SmartScreen warns that the app is unsigned, click More info → Run anyway.',
    shell: 'Open PowerShell in the folder that contains bscore.exe:',
    command: '$env:Path = "$PWD;$env:Path"'
  },
  {
    name: 'Linux', preview: true, files: [['Linux x86-64', archive('x86_64')]],
    requirements: 'Wayland or X11, Vulkan, wgpu-native 29.',
    install: 'Extract the archive and run bin/bloodscore (keep bin and Resources together).',
    shell: 'Open a terminal in the extracted folder that contains bin and Resources:',
    command: 'export PATH="$PWD/bin:$PATH"'
  }
];
const cliSetup = platforms.map(p => `<h3>${p.name}</h3><p>${p.shell}</p>${code(p.command)}`).join('\n');
const feature = name => inline(pick(readme, new RegExp('^- (\\*\\*' + name + '[^]*?)(?=\\n-|\\n\\n)', 'm'))).replace(name, name.toLowerCase());
const pdf = pick(readme, /  (bscore -o score\.pdf .*)/);
export const bench = pick(readme, /(\| Score \| Open .*?)\n\n/s).split('\n').map(line => line.split('|').slice(1,-1).map(v => v.trim()));
const row = (cells, tag) => '<tr>' + cells.map(c => '<' + tag + '>' + escape(c) + '</' + tag + '>').join('') + '</tr>';
const table = '<div class="scroll" tabindex="0" role="region" aria-label="Benchmark results"><table><thead>' +
  row(bench[0], 'th') + '</thead><tbody>' + bench.slice(2).map(c => row(c, 'td')).join('\n') + '</tbody></table></div>';
const method = inline(pick(readme, /(Measured on .*?)\n\n/s));
const parity = inline(pick(readme, /(MuseScore 4\.7\.8 is the reference\..*?metadata\))/s)) + '.';
const docs = 'docs/numbered-notation.md';
const transcribe = 'skills/bloodscore-transcribe/angka.md';
const checkEdit = pick(agents, /## Check a correction\n\n(.*?)\n\n/s).replace(/^    /gm, '');
const slideCommands = pick(numbers, /## Printing and projecting.*?```sh\n(.*?)\n```/s);
const hymn = layout => pick(slideCommands, new RegExp('^(bscore --hymn ' + layout + ' .*)$', 'm')).replace('pkg/angka/tests/', '');
const proof = pick(skill, /## Render and compare\n\n```sh\n(.*?)\n```/s).replace(/\ndiff -u .*$/, '');
const staff = pick(numbers, /```xml\n(.*?)\n```/s);
export const examples = {};
function exerciseLink(name) {
  const path = `examples/${name}.angka`;
  examples[path] = read(`../pkg/angka/tests/${name}.angka`);
  return `<a href="/${path}" download>${name}.angka</a>`;
}
const samples = [exerciseLink('senja'), exerciseLink('pagi')].join(' · ');
const exercise = examples['examples/senja.angka'];
const sample = pick(exercise, /^(do = g\n3\/4\nJudul Senja\n\n.*\nw1: .*\nw2: .*)/);
const styleRows = numbers.split('\n').filter(line => line.startsWith('| **') && line.includes(' | !['));
const setup = pick(agents, /Run (sh skills\/install\.sh) from/);
const linkSkills = ['Install the skills', 'Download and unzip the BloodScore source files. In the folder that contains `skills`, run the command below to link the skills to Claude Code and Codex. Keep that folder in place.',
  `<p><a href="${skillsZip}">Download the source ZIP</a></p>` + code(setup) +
  '<p>Without <code>sh</code>, copy the two folders inside <code>skills</code> to <code>.claude/skills</code> (Claude Code) or <code>.agents/skills</code> (Codex) in your home folder. Don’t replace existing files.</p>'];
const backup = ['Should I overwrite my original?', 'No. Save a copy under a new name. Reopen it and check the parts and page breaks before rehearsal.'];
const cost = ['Is BloodScore free?', 'Yes. The app is free and the source code is on GitHub.'];
const edit = ['Can I edit the score?', 'Yes. You can enter notes, edit parts and play the score back.'];
const system = ['Where does BloodScore run?', 'On macOS, Windows and Linux. See Download for system requirements.'];
const origin = ['How is BloodScore related to MuseScore?', lineage];

export const pages = [
  {
    path: '/guides/', title: 'What is BloodScore?',
    answer: 'BloodScore is a free, open-source MuseScore alternative for macOS, Windows and Linux. Open a MuseScore file, edit the parts, play the score and export a PDF or audio file. You can also write numbered notation and make worship slides.',
    body: `<h2>Start with a score</h2>
<p><a href="/#download">Download BloodScore</a>, then <a href="/open-musescore-files/">open a copy of your score</a>. Use the mixer to listen to one part at a time.</p>
<p>For choir music, compare <a href="/numbered-notation/">notasi angka, jianpu and Chevé</a>. Prefer Indonesian? <a href="/id/notasi-angka/" lang="id">Baca panduan not angka</a>.</p>`,
    toc: true, doc: 'README.md', faq: [cost, origin]
  },
  {
    path: '/bloodscore-vs-musescore/', title: 'BloodScore vs MuseScore',
    answer: 'BloodScore opens MSCZ and MSCX files directly and aims to match the printed pages of MuseScore Studio 4.7.8. In a command-line test on macOS, BloodScore loaded four large scores faster. Keep MuseScore if you rely on its plug-ins or online publishing.',
    body: `<h2>What carries over?</h2>
<p>BloodScore reads and writes MusicXML, MIDI and MEI for use with other editors. See the <a href="/file-formats/">format list</a>.</p>
<p>${parity} These tests cover a fixed set of scores. Check your own layout before printing.</p>
<h2>How long does loading take?</h2>${table}
<p>${method}</p><p>The <a href="${source('tools/bench.sh')}">test</a> runs <code>--score-meta</code> in both programs. It measures how long each takes to load the score, lay it out and write its metadata. It excludes editor startup and drawing the first window.</p>
<h2>Before switching</h2>
<p>Keep your original MuseScore file and check a copy in both apps. BloodScore refuses to save if it can’t verify the result.</p>`,
    doc: 'README.md', faq: [origin, ['Will I see the same speedup?', 'Not necessarily. For each score, the table shows each program’s fastest run with matching metadata. The score and your computer both matter.']]
  },
  {
    path: '/open-musescore-files/', title: 'Open MuseScore files',
    answer: 'In BloodScore, choose File → Open and select your .mscz or .mscx file. You don’t need to convert it to MusicXML first.',
    steps: [
      ['Install BloodScore', 'Choose the version for your computer.', '<p><a href="/#download">Downloads and system requirements</a></p>'],
      ['Open a copy', 'Make a copy of your score. For an uncompressed `.mscx` file, copy the whole folder so the images and parts stay together. Open the copy in BloodScore.'],
      ['Check the result', 'Compare the first and last pages, line breaks and individual parts with the original. Play through a repeat. After editing, choose Save As and reopen the new file before sharing it.']
    ],
    body: '<h2>Export a PDF from the command line</h2><p><a href="/cli/">Set up bscore</a>, then run this in the folder that contains <code>score.mscz</code>. Choose a new name if <code>score.pdf</code> already exists.</p>' + code(pdf),
    doc: 'README.md', faq: [edit, ['Can I open a PDF this way?', 'No. Ask for the MSCZ or MusicXML file if you want to edit the notes.']]
  },
  {
    path: '/file-formats/', title: 'BloodScore file formats',
    answer: 'Use MSCZ while you edit and MusicXML (.musicxml or .mxl) to share scores with other notation programs. BloodScore also imports Guitar Pro and MIDI files and exports PDF sheet music and MP3 audio.',
    body: `<h2>What can I open?</h2><p>BloodScore ${feature('Opens')}</p>
<h2>What can I save or export?</h2><p>Save MuseScore files as compressed MSCZ or uncompressed MSCX. Keep the images and parts in the same folder as the MSCX file.</p>
<p>BloodScore ${feature('Exports')}</p><p>Send the choir a PDF to print and an MP3 to rehearse with. Send the conductor the MSCZ file to edit.</p>
<h2>What about numbered notation?</h2><p>BloodScore reads and writes <a href="/write-notasi-angka/">.angka files</a> for a single melody. Use MSCZ for music with several parts.</p>`,
    doc: 'README.md', faq: [['Can I export Guitar Pro?', 'No. You can import a Guitar Pro file, then save it as MSCZ or export MusicXML.'], ['Will MIDI keep the printed page?', 'No. MIDI stores notes and timing, not page layout. Send a PDF too if the printed page matters.']]
  },
  {
    path: '/cli/', title: 'Convert scores with bscore',
    answer: 'Use bscore to convert MuseScore files to PDF, audio and other formats from the command line. BloodScore includes bscore on macOS, Windows and Linux.',
    steps: [
      ['Set up bscore', 'After installing BloodScore, run the command for your system. It lets you use `bscore` from any folder in this terminal session.', cliSetup],
      ['Export a PDF', 'Put a copy named `score.mscz` in a new folder. Use `cd` to switch to that folder in the same terminal. The output filename tells bscore which format to use.', code(pdf)],
      ['Check the PDF', 'If the command finished without errors, open `score.pdf`. Compare the page count and last bar with the original before sharing it.']
    ],
    body: `<h2>Other commands</h2><p>Use MuseScore’s <code>mscore</code> options, such as <code>-o</code> for an export or <code>--score-meta</code> to read details about a score:</p>${code('bscore --score-meta score.mscz')}
<p>For edits by bar and beat, see <a href="/agents/">working with an AI agent</a>.</p>`,
    doc: 'README.md', faq: [['Do I need an AI agent?', 'No. Run bscore directly in your terminal.'], ['What if the terminal can’t find bscore?', 'Check where you installed BloodScore. Repeat the first step each time you open a new terminal.']]
  },
  {
    path: '/agents/', title: 'Edit a score with Claude Code or Codex', cli: true,
    answer: 'Claude Code or Codex can use bscore to find a note by bar, beat, part and voice. Ask the agent to preview the change, save a separate copy and compare it with the original.',
    steps: [
      linkSkills,
      ['Try a correction', 'Use the sample score Nyanyian pagi in the same folder. Change the quarter note in part 1, voice 1 at bar 3, beat 2 to E4. Run one line at a time and check the preview before saving.', code('bscore -o song.mscz pkg/angka/tests/melisma.angka\n' + checkEdit)],
      ['Check the result', 'Only one voice should change. A status of 1 from `--diff` means it found a difference. Compare `proof.png` with the original bars.']
    ],
    body: `<h2>What if the check fails?</h2><p>Read the message from <code>bscore check</code>. For a text draft, look at the line and column. For an imported score, look up the part, bar and beat.</p>
<p>For a photo of a numbered hymn, use the <a href="/transcribe-hymn/">transcription skill</a>.</p>`,
    doc: 'docs/agents.md', faq: [['Do I need to compile BloodScore?', 'No. The download includes bscore. The source ZIP contains the skills and sample scores.'], ['Does an empty comparison mean the files are identical?', 'No. The text comparison can miss changes in layout, credits, playback and instrument settings. Check the printed music too.']]
  },
  {
    path: '/faq/', title: 'BloodScore FAQ',
    answer: 'BloodScore is a free, open-source music notation editor for macOS, Windows and Linux. It opens and saves MuseScore files, imports Guitar Pro and supports numbered notation and worship slides.',
    body: '<h2>Where do I start?</h2><p><a href="/open-musescore-files/">Open a MuseScore file</a>, <a href="/write-notasi-angka/">write a melody in notasi angka</a> or <a href="/worship-slides/">make slides for a service</a>.</p>',
    faq: [cost, system, origin, edit, backup, ['Can BloodScore read a hymn photo?', 'An AI agent with the BloodScore transcription skill can draft a score from a photo. The app has no photo import button. Check every bar against the page.']]
  }
];

// Each pair shares the same examples, canonical paths and source links.
const write = 'bscore --lyrics-check latihan.angka\nbscore -o latihan.pdf latihan.angka';
const convert = 'bscore -o senja.mscx senja.angka';
const compare = 'bscore --diff senja.mscx staff.mscx\nbscore -o staff.pdf staff.mscx\nbscore -o angka.pdf senja.mscx';
const add = 'bloodscoreNumbered="angka"';
const prompt = 'Use bloodscore-transcribe to read this page twice. Write hymn.angka, mark uncertain beats with ? and list the bars I need to check. Stop before export.';
const promptID = 'Pakai bloodscore-transcribe untuk membaca halaman ini dua kali. Tulis hasilnya di hymn.angka. Tandai ketukan yang meragukan dengan ? dan sebutkan birama mana yang perlu saya periksa. Tunggu sebelum mengekspor.';
function score(name, alt) {
  const path = name === 'melisma' ? 'angka/tests' : 'layout/tests/numbered';
  const svg = read('../pkg/' + path + '/' + name + '.svg');
  examples['examples/' + name + '.svg'] = svg;
  const [, width, height] = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/);
  return `<figure><a href="/examples/${name}.svg"><img src="/examples/${name}.svg" width="${Math.round(width)}" height="${Math.round(height)}" alt="${escape(alt)}"></a></figure>`;
}
function styles(rows) {
  return ['angka', 'jianpu', 'cheve'].map((name, i) => {
    if (!styleRows[i]?.includes('/' + name + '.svg')) throw Error('Missing style ' + name);
    return '<p>' + rows[i] + '</p>' + score(name, ['Notasi angka', 'Jianpu', 'Chevé'][i]);
  }).join('\n');
}
const lesson = pick(numbers, /### One syllable on several notes.*?```text\n(.*?)\n```/s);
function pair(en, id, doc = docs) {
  const paths = { en: '/' + en.slug + '/', id: '/id/' + id.slug + '/' };
  for (const [lang, page] of Object.entries({en, id})) {
    pages.push({doc, paths, lang, path: paths[lang], cli: !!page.steps, ...page});
  }
}
pair({
  slug: 'numbered-notation', title: 'What is notasi angka?',
  answer: 'Notasi angka is an Indonesian form of numbered music notation used by church choirs. Like jianpu and Chevé, it uses 1 to 7 for do through si and 0 for a rest. The heading gives the key and the number of beats per bar.',
  body: `<h2>How do I read the dots?</h2>
<p>If the heading says <code>do = g</code>, sing G for 1. A dot above a number raises the note an octave. A dot below lowers it an octave. A dot to the right means to hold the note.</p>
<h2>Notasi angka, jianpu and Chevé</h2>
<p>BloodScore prints the same two bars in three styles of numeric notation. Notice how each one shows a four-beat hold on the last note.</p>
${styles([
  '<strong>Notasi angka</strong> divides a beat with lines above the numbers. A high octave dot sits between the number and the line. A diagonal stroke raises or lowers a note.',
  '<strong>Chinese jianpu (简谱)</strong> puts the lines below the numbers. A dash adds a beat. Sharps and flats come before the number.',
  '<strong>French Galin–Paris–Chevé</strong> also uses lines above the numbers. BloodScore puts high octave dots above those lines. Heavy dots extend a note.'
])}
<p><a href="/write-notasi-angka/">Write a verse</a> or <a href="/angka-to-staff/">switch the same part to staff notation</a>.</p>`,
  faq: [['Does 1 always mean C?', 'No. Check the key at the start of the song and again at each key change.'], ['Can a choir use numbered notation?', 'Yes. In BloodScore, soprano, alto, tenor and bass can each have their own line and notation style. A plain `.angka` file holds one melody.']]
}, {
  slug: 'notasi-angka', title: 'Apa itu notasi angka?',
  answer: 'Notasi angka, atau not angka, memakai angka 1 sampai 7 untuk nada do sampai si. Angka 0 adalah tanda diam. Sebelum paduan suara mulai bernyanyi, perhatikan nada dasar dan tanda birama di awal lagu.',
  body: `<h2>Di mana letak titiknya?</h2>
<p>Jika tertulis <code>do = g</code>, nyanyikan nada G untuk angka 1. Titik di atas angka menaikkan nada satu oktaf, sedangkan titik di bawah menurunkannya satu oktaf. Titik di sebelah kanan berarti nada ditahan.</p>
<h2>Bedanya dengan jianpu dan Chevé</h2>
<p>Berikut dua birama yang sama dalam tiga gaya penulisan di BloodScore. Perhatikan nada terakhir yang ditahan empat ketuk.</p>
${styles([
  '<strong>Notasi angka</strong> memakai garis di atas angka untuk membagi ketukan. Titik untuk oktaf atas berada di antara angka dan garis. Coretan miring menaikkan atau menurunkan nada.',
  '<strong>Jianpu</strong> memakai garis di bawah angka. Garis mendatar di samping angka memperpanjang nada satu ketuk. Tanda kres atau mol mendahului angka.',
  '<strong>Galin–Paris–Chevé</strong> juga memakai garis pembagi di atas angka. Di BloodScore, titik untuk oktaf atas berada di atas garis itu. Titik tebal memperpanjang nada.'
])}
<p>Mulai dengan <a href="/id/menulis-not-angka/">menulis satu bait</a> atau <a href="/id/not-angka-ke-not-balok/">ubah tampilan ke not balok</a> untuk pengiring.</p>`,
  faq: [['Apakah do selalu C?', 'Tidak. Ikuti nada dasar di awal lagu dan perhatikan jika nada dasar berubah di tengah lagu.'], ['Bisa untuk paduan suara SATB?', 'Bisa. Di BloodScore, sopran, alto, tenor, dan bas bisa ditulis di baris terpisah. Satu berkas teks `.angka` hanya memuat satu melodi.']]
});

pair({
  slug: 'write-notasi-angka', title: 'How to write notasi angka',
  answer: 'To write notasi angka for BloodScore, start a plain text .angka file with the key and time signature. Give each bar its own line and put the lyrics for each verse directly below it.',
  steps: [
    ['Start with one bar', 'Save this bar from the sample melody Senja as `latihan.angka` in plain text (UTF-8). The notes in brackets share beat two. Each verse has four syllables in this bar.', code(sample)],
    ['Count the beats', 'Here 3/4 means three quarter-note beats per full bar. Leave spaces between beats. Use `0` for a rest. After a number, write `^` to go up an octave or `_` to go down one.'],
    ['Check the words and print', 'Run the first command and check which note each syllable falls on. Run the second to make a PDF. Open `latihan.pdf` and sing both verses.', code(write)]
  ],
  body: `<h2>One syllable on two notes</h2><p>In the first verse of Nyanyian pagi, sing “Se” over the first two notes. In the second verse, sing “Pa” and “gi” on those same notes.</p>${code(lesson)}${score('melisma','Two verses with different syllable counts under the same notes')}
<p><a href="${source('pkg/angka/tests/senja.angka')}">Read all four bars of Senja</a>.</p>`,
  faq: [['What do `w1:` and `w2:` mean?', 'They mark the lyrics for verses one and two. Use hyphens to split a word into syllables.'], ['Can the song change key?', 'Each `.angka` file uses one key and one time signature with a quarter-note beat, such as 2/4, 3/4 or 4/4. Use MSCZ for a song that changes key.']]
}, {
  slug: 'menulis-not-angka', title: 'Cara menulis not angka',
  answer: 'Untuk menulis not angka di BloodScore, awali berkas teks .angka dengan nada dasar dan tanda birama. Ketik satu birama per baris. Letakkan syair tiap bait tepat di bawah baris nadanya supaya mudah diperiksa saat latihan.',
  steps: [
    ['Coba satu birama', 'Salin penggalan lagu Senja ini ke berkas teks `latihan.angka` (UTF-8). Nyanyikan angka 2 dan 3 dalam satu ketuk, yaitu ketukan kedua. Dalam birama ini, tiap bait punya empat suku kata.', code(sample)],
    ['Ketuk sambil menyanyi', 'Hitung tiga ketuk per birama. Pisahkan ketukan dengan spasi. Tulis `0` untuk tanda diam. Setelah angka, tulis `^` untuk naik satu oktaf atau `_` untuk turun satu oktaf.'],
    ['Periksa lalu cetak', 'Jalankan perintah pertama dan cocokkan setiap suku kata dengan nadanya. Setelah pas, jalankan perintah kedua. Buka latihan.pdf dan nyanyikan kedua bait.', code(write)]
  ],
  body: `<h2>Satu suku kata, dua nada</h2><p>Di awal latihan Nyanyian pagi, nyanyikan “Se” pada dua nada pertama. Pada bait kedua, nyanyikan “Pa” dan “gi” pada dua nada yang sama.</p>${code(lesson)}${score('melisma','Dua bait dengan pembagian suku kata yang berbeda')}
<p><a href="${source('pkg/angka/tests/senja.angka')}">Lihat keempat birama Senja</a>.</p>`,
  faq: [['Apa arti `w1:` dan `w2:`?', 'Keduanya menandai syair bait pertama dan kedua. Pisahkan suku kata dengan tanda hubung.'], ['Bisa pindah nada dasar?', 'Satu berkas `.angka` hanya memakai satu nada dasar dan satu tanda birama dengan satuan ketuk seperempat, misalnya 2/4, 3/4, atau 4/4. Jika nada dasar berubah di tengah lagu, gunakan MSCZ.']]
});

pair({
  slug: 'angka-to-staff', title: 'Convert notasi angka to staff notation and back',
  answer: 'BloodScore can show the same melody in staff notation or numbered notation (notasi angka). Change one setting in a copy of the MSCX file to switch between them without typing the notes again.',
  steps: [
    ['Make a numbered score', 'Download the sample melody and run the command below. Copy `senja.mscx` to `staff.mscx` and open the copy in a plain text editor.', exerciseLink('senja') + code(convert)],
    ['Show the staff', 'In `staff.mscx`, find `StaffType` inside `Part`. Remove only `' + add + '` from the first line shown below. Save the file.', code(staff)],
    ['Compare the two versions', 'Compare the notes, then make both PDFs. Check the octaves, lyrics and key in each copy.', code(compare)],
    ['Switch back to numbers', 'In a fresh copy, put `' + add + '` back on the `StaffType` line for the melody. Make another PDF. For choir music, repeat this for each part that needs numbers.']
  ],
  body: '<h2>Sharing with MuseScore</h2><p>MuseScore Studio 4.7.8 shows staff notation. ' + inline(pick(numbers, /(\*\*Saving again in MuseScore.*?\*\*)/)) + ' Keep the BloodScore file and send singers a PDF.</p>',
  faq: [['Does this transpose the music?', 'No. It changes how the same notes appear on the page.'], ['Does this work for drums or guitar tabs?', 'No. Use it for voices or instruments that play a melody.']]
}, {
  slug: 'not-angka-ke-not-balok', title: 'Mengubah not angka ke not balok dan sebaliknya',
  answer: 'Pengiring bisa membaca not balok sementara paduan suara memakai not angka untuk lagu yang sama. Di BloodScore, cukup ubah tampilan notasi pada salinan berkas MSCX tanpa mengetik ulang nadanya.',
  steps: [
    ['Siapkan dua salinan', 'Unduh contoh lagu Senja, lalu jalankan perintah berikut. Salin `senja.mscx` dengan nama `staff.mscx`. Buka salinannya di editor teks seperti Notepad atau TextEdit.', exerciseLink('senja') + code(convert)],
    ['Tampilkan not balok', 'Di bagian `Part` dalam `staff.mscx`, cari `StaffType` seperti contoh ini. Hapus `' + add + '` saja dari baris pertama, lalu simpan.', code(staff)],
    ['Cocokkan hasilnya', 'Bandingkan isi kedua berkas, lalu buat PDF masing-masing. Periksa nada dasar, tinggi rendahnya nada, dan letak suku kata sebelum membagikan partitur.', code(compare)],
    ['Kembali ke not angka', 'Pada salinan baru, tambahkan kembali `' + add + '` pada baris `StaffType` untuk melodi. Buat PDF lagi. Ulangi untuk tiap kelompok suara yang memerlukan not angka.']
  ],
  body: '<h2>Berbagi partitur dengan pengiring</h2><p>MuseScore Studio 4.7.8 menampilkan not balok. Jika disimpan lagi di MuseScore, pengaturan not angka akan hilang. Simpan berkas asli BloodScore dan bagikan PDF kepada penyanyi.</p>',
  faq: [['Apakah nada dasarnya ikut berubah?', 'Tidak. Yang berubah hanya tampilan notasinya.'], ['Bisa untuk drum atau tab gitar?', 'Tidak. Fitur ini hanya untuk vokal atau alat musik bernada.']]
});

pair({
  slug: 'worship-slides', title: 'Make worship slides from a hymn',
  answer: 'BloodScore turns a hymn in .angka format into 16:9 worship slides with numbered notation and lyrics, or lyrics alone. Export one PDF for the service or one PNG image per slide.',
  steps: [
    ['Choose the verses', 'Download both songs. In Senja, the `w1:` and `w2:` lines place each syllable under its note. This command shows both verses with up to two lines of music per slide.', samples + code(hymn('slides'))],
    ['Plan the refrain', 'Use `words` for lyrics alone. In Cahaya Pagi, `1 R 2 R` puts the refrain after each verse. Verse two can stay as plain text on `V` lines.', code(hymn('words'))],
    ['Rehearse the transitions', 'Open `senja.pdf` or show the images in order, starting with `pagi-1.png`. Check the last word of each verse, the first word of the refrain and the view from the back row.']
  ],
  body: `<h2>Copies for the choir</h2><p>Use <code>sheet</code> for A4 lyric sheets or <code>aligned</code> to print all the verses under the notes.</p>${code([hymn('sheet'), hymn('aligned')].join('\n'))}`,
  faq: [['How do I show verse two with the notes?', 'Split the words on the `V` lines into syllables. Replace those lines with a `w2:` line under each bar.'], ['Why won’t a verse export?', 'Check whether a word or held syllable crosses into the refrain. BloodScore won’t split it between slides.']]
}, {
  slug: 'slide-ibadah', title: 'Membuat slide ibadah dari not angka',
  answer: 'Dengan BloodScore, tim multimedia bisa membuat slide ibadah 16:9 dari satu berkas .angka. Tampilkan not angka dan syair, atau syair saja. Pilih PDF untuk menayangkan satu lagu utuh atau PNG untuk menyisipkan tiap slide ke dalam tata ibadah.',
  steps: [
    ['Pilih bait yang dinyanyikan', 'Unduh kedua contoh lagu. Dalam lagu Senja, baris `w1:` dan `w2:` menempatkan tiap suku kata di bawah nadanya. Perintah ini menampilkan paling banyak dua baris not per slide.', samples + code(hymn('slides'))],
    ['Atur kapan jemaat menyanyikan refrein', 'Untuk syair saja, gunakan `words`. Dalam lagu Cahaya Pagi, urutan `1 R 2 R` berarti bait pertama, refrein, bait kedua, lalu refrein lagi.', code(hymn('words'))],
    ['Coba sebelum ibadah', 'Buka `senja.pdf` atau tayangkan gambar sesuai urutan nomor, mulai dari `pagi-1.png`. Bersama pemimpin pujian, periksa perpindahan dari bait ke refrein. Coba baca syair dari bangku paling belakang.']
  ],
  body: `<h2>Bahan latihan paduan suara</h2><p>Pilih <code>sheet</code> untuk mencetak syair di kertas A4. Pilih <code>aligned</code> untuk mencetak semua bait di bawah not sesuai letak suku katanya.</p>${code([hymn('sheet'), hymn('aligned')].join('\n'))}`,
  faq: [['Bagaimana cara menampilkan bait kedua dengan not?', 'Jika syairnya masih berupa paragraf `V`, pisahkan menjadi suku kata. Ganti paragraf itu dengan baris `w2:` di bawah tiap birama.'], ['Mengapa ekspor gagal?', 'Periksa apakah ada kata yang terpotong atau suku kata yang masih ditahan saat masuk refrein.']]
});

pair({
  slug: 'transcribe-hymn', title: 'Transcribe a hymn photo with an AI agent',
  answer: 'An AI agent that reads images can use the BloodScore transcription skill to draft a .angka file from a photo of a hymn in numbered notation. BloodScore has no photo import button. Check every bar against the page before sharing.',
  steps: [
    linkSkills,
    ['Ask for two readings', 'In a new folder, give Claude Code or Codex a photo you have permission to share. Include the full page with the key, time signature and all verses. Try this request:', code(prompt)],
    ['Resolve uncertain marks', 'Run the first command even on an incomplete draft. Compare each beat, octave dot, tie and syllable against the photo. If a mark is unclear, ask for a closer image. A question mark on a beat blocks export.', code(proof.split('\n')[0])],
    ['Proofread the result', 'After checking every uncertain beat, run the check again and export. Compare the PDF with the page bar by bar. Compare `hymn.angka` with `check.angka` for changed beats or missing words.', code(proof)]
  ],
  body: '<h2>Try a practice page</h2><p>Try both verses of Nyanyian pagi before looking at the <a href="' + source('pkg/angka/tests/melisma.angka') + '">answer key</a>.</p>' + score('melisma','Nyanyian pagi, two-verse transcription exercise'),
  faq: [['Which skill reads the photo?', 'Use `bloodscore-transcribe` with Claude Code or Codex. The agent reads the image, not bscore.'], ['Can the check catch a wrong pitch?', 'Not always. A wrong digit can still fit the rhythm and lyric count. Sing the line and compare it with the original.']]
}, {
  slug: 'salin-foto-lagu', title: 'Menyalin not angka dari foto buku nyanyian',
  answer: 'Agen AI yang bisa membaca gambar dapat membantu menyalin not angka dari foto buku nyanyian dengan panduan bloodscore-transcribe. Aplikasi BloodScore belum punya tombol impor foto. Mintalah dirigen atau pelatih paduan suara memeriksa hasilnya sebelum latihan.',
  steps: [
    ['Siapkan Codex atau Claude Code', 'Ekstrak ZIP kode sumber BloodScore. Di folder yang berisi `skills`, jalankan perintah ini untuk menghubungkan panduan BloodScore ke Codex dan Claude Code. Jangan pindahkan folder itu setelahnya.', `<p><a href="${skillsZip}">Unduh kode sumber (ZIP)</a></p>` + code(setup) + '<p>Jika tidak ada <code>sh</code>, salin kedua folder di dalam <code>skills</code> ke <code>.claude/skills</code> (Claude Code) atau <code>.agents/skills</code> (Codex) di folder pengguna. Jangan timpa berkas yang sudah ada.</p>'],
    ['Minta agen membaca dua kali', 'Gunakan lagu sendiri atau halaman yang boleh dibagikan. Buka folder baru dan sertakan foto satu halaman penuh. Pastikan nada dasar, tanda birama, dan semua bait terlihat jelas. Contoh permintaan:', code(promptID)],
    ['Periksa bagian yang meragukan', 'Jalankan pemeriksaan ini meski salinan belum lengkap. Cocokkan ketukan, titik oktaf, garis lengkung, dan suku kata dengan foto. Minta foto jarak dekat bila perlu. Tanda tanya pada ketukan akan menghentikan ekspor.', code(proof.split('\n')[0])],
    ['Koreksi sebelum dibagikan', 'Setelah semua ketukan jelas, periksa lagi dan ekspor. Bandingkan PDF dengan buku, birama demi birama. Cocokkan `hymn.angka` dengan `check.angka` untuk menemukan ketukan yang berubah atau kata yang terlewat.', code(proof)]
  ],
  body: '<h2>Coba dengan lagu latihan</h2><p>Salin kedua bait Nyanyian pagi ini, lalu buka <a href="' + source('pkg/angka/tests/melisma.angka') + '">contoh berkas yang benar</a> untuk membandingkan hasilnya.</p>' + score('melisma','Nyanyian pagi, latihan menyalin dua bait'),
  faq: [['Bisakah bscore membaca foto sendiri?', 'Tidak. Agen AI membaca fotonya. Gunakan `bscore` untuk memeriksa dan mencetak hasil salinan.'], ['Kalau jumlah suku katanya pas, apakah nadanya pasti benar?', 'Belum tentu. Angka atau titik oktaf masih bisa salah. Nyanyikan tiap baris sambil mencocokkannya dengan buku.']]
}, transcribe);
