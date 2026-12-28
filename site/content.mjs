// SPDX-License-Identifier: MIT
// Site copy and excerpts. Fail the build when an upstream example disappears.
import { readFileSync } from 'node:fs';

export const repo = 'https://github.com/benclmnt/BloodScore';
export const download = repo + '/releases/latest';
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
function inline(s) {
  return escape(s.replace(/\n */g, ' ')).replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\[([^\]]+)\]\((https:\/\/[^)]+)\)/g, '<a href="$2">$1</a>');
}
const install = pick(readme, /\n(BloodScore [\d.]+ requires .*?to Applications\.)/s)
  .replace(/\[Releases\]\([^)]+\)/, 'GitHub Releases').replaceAll('\n', ' ').replaceAll('`', '');
const release = pick(install, /^(.*?)\. Download/);
export const version = pick(release, /BloodScore ([\d.]+)/);
if (version !== '0.1.0') throw Error('Review platform and source-only guidance for ' + version);
export const os = pick(release, /requires (.*)/);
const feature = name => inline(pick(readme, new RegExp('^- (\\*\\*' + name + '[^]*?)(?=\\n-|\\n\\n)', 'm'))).replace(name, name.toLowerCase());
const pdf = pick(readme, /  (bscore -o score\.pdf .*)/);
const cli = pick(readme, /ships inside the app at `([^`]+)`/);
const bench = pick(readme, /(\| Score \| Open .*?)\n\n/s).split('\n').map(line => line.split('|').slice(1,-1).map(v => v.trim()));
const row = (cells, tag) => '<tr>' + cells.map(c => '<' + tag + '>' + escape(c) + '</' + tag + '>').join('') + '</tr>';
const table = '<div class="scroll" tabindex="0" role="region" aria-label="Benchmark results"><table><thead>' +
  row(bench[0], 'th') + '</thead><tbody>' + bench.slice(2).map(c => row(c, 'td')).join('\n') + '</tbody></table></div>';
const method = inline(pick(readme, /(Measured on .*?)\n\n/s));
const parity = inline(pick(readme, /(MuseScore 4\.7\.8 is the reference\..*?metadata\))/s)) + '.';
const docs = 'docs/numbered-notation.md';
const transcribe = 'skills/bloodscore-transcribe/angka.md';
const checkEdit = pick(agents, /## Check a correction\n\n(.*?)\n\n/s).replace(/^    /gm, '');
const slideCommands = pick(numbers, /## Printing and projecting.*?```sh\n(.*?)\n```/s);
const hymn = layout => pick(slideCommands, new RegExp('^(bscore --hymn ' + layout + ' .*)$', 'm'));
const proof = pick(skill, /## Render and compare\n\n```sh\n(.*?)\n```/s);
const staff = pick(numbers, /```xml\n(.*?)\n```/s);
const exercise = read('../pkg/angka/tests/senja.angka');
const sample = pick(exercise, /^(do = g\n3\/4\nJudul Senja\n\n.*\nw1: .*\nw2: .*)/);
const styleRows = numbers.split('\n').filter(line => line.startsWith('| **') && line.includes(' | !['));
const conventions = ['angka','jianpu','cheve'].map((name, i) => {
  if (!styleRows[i]?.includes('/' + name + '.svg')) throw Error('Missing style ' + name);
  return inline(styleRows[i].slice(2).split(' See [')[0].split(', as in')[0].split(' The French heading')[0].replace(/\.$/, '') + '.');
});
const setup = pick(agents, /Run (sh skills\/install\.sh) from/);
export const build = pick(numbers, /```sh\n(blood build .*)/).replace('blood build ', 'blood build --frozen ') +
  '\nexport PATH="$PWD/app/bscore:$PATH"';
const mac = ['Which Macs can run the download?', release + '.'];
const backup = ['Should I overwrite my original?', 'Keep a backup. Save under a new name, reopen the copy and check the parts and page breaks before using it for rehearsal.'];
const cost = ['Is BloodScore free?', 'Yes. The app is free and the source is on GitHub. BloodScore is an independent port of MuseScore Studio.'];
const edit = ['Can I edit the score?', 'Yes. You can enter notes, work with parts and play the score back.'];
const sourceOnly = ['Does the Mac download include these commands?', 'These examples use the current source build. The 0.1.0 download predates them.'];

export const pages = [
  {
    path: '/guides/', title: 'What is BloodScore?',
    answer: 'BloodScore is a free, open-source MuseScore alternative for writing music on Mac. You can open a MuseScore project, edit the parts, listen to the score and print a PDF.',
    body: `<h2>Start with a score</h2>
<p>BloodScore ${feature('Edits')}</p><p>${release}. <a href="${download}">Download BloodScore.dmg</a>.</p>`,
    toc: true, doc: 'README.md', faq: [cost, backup]
  },
  {
    path: '/bloodscore-vs-musescore/', title: 'BloodScore vs MuseScore',
    answer: 'BloodScore opens MuseScore projects directly and targets the engraving of MuseScore Studio 4.7.8. In a Mac benchmark it loaded four large scores faster than MuseScore. Keep MuseScore for plug-ins and online publishing.',
    body: `<h2>What carries over?</h2>
<p>Both use MSCZ and MSCX projects. For exchange with other editors, BloodScore reads and writes MusicXML, MIDI and MEI. See the <a href="/file-formats/">format list</a>.</p>
<p>${parity} These tests cover a fixed set of scores. Check your own layout before printing.</p>
<h2>How fast does a score open?</h2>${table}
<p>${method} The <a href="${source('tools/bench.sh')}">benchmark script</a> runs each command with <code>--score-meta</code>. It measures loading and layout through metadata output. Editor startup and drawing the first window are outside this measurement.</p>
<h2>When to keep MuseScore</h2>
<p>Keep MuseScore for workflows that depend on its plug-ins or online publishing. ${release}. BloodScore can refuse a save if it cannot verify the result. Keep the native project and check a separate copy in both apps.</p>`,
    doc: 'README.md', faq: [cost, ['Is the speedup the same on every score?', 'No. The table reports the best verified time for each application on each score. File size, layout and hardware all matter.']]
  },
  {
    path: '/open-musescore-files-mac/', title: 'Open MuseScore files on Mac',
    answer: 'Open an .mscz or .mscx file directly in BloodScore on Mac. There is no MusicXML conversion step, so you can start with a copy of the original project.',
    steps: [
      ['Install BloodScore', install, `<p><a href="${download}">Mac download and release notes</a> · <a href="${source('README.md')}#download">First launch instructions for the ad-hoc signed build</a></p>`],
      ['Open the copy', 'In BloodScore choose File → Open and select your copy. For an unpacked score, copy the entire project folder so that its images and parts stay with it.'],
      ['Check the result', 'Compare the first and last systems and any separate parts. Play a repeat and use Save As to give the edited project a new name. Reopen it before sharing.']
    ],
    body: '<h2>Need a printout?</h2><p>With the app in Applications, run this in Terminal from a folder containing score.mscz. Choose an unused output name.</p>' + code(pdf.replace(/^bscore/, cli)),
    doc: 'README.md', faq: [edit, ['Can I open a PDF this way?', 'PDF is a print output. For editable notes, ask for the MSCZ or MusicXML file.']]
  },
  {
    path: '/file-formats/', title: 'BloodScore file formats',
    answer: 'Use MSCZ for a working score and MusicXML for exchange with other notation software. BloodScore also imports Guitar Pro and MIDI files and exports sheet music and audio.',
    body: `<h2>What can I open?</h2><p>BloodScore ${feature('Opens')}</p>
<h2>What can I save or export?</h2><p>Save editable MuseScore projects as compressed MSCZ or uncompressed MSCX. Keep any companion files with the MSCX.</p>
<p>BloodScore ${feature('Exports')}</p><p>For a choir, send PDF for printing and MP3 for listening. Send the MSCZ separately if the conductor needs to change a note.</p>
<h2>What about numbered notation?</h2><p>The <a href="/write-notasi-angka/">source build</a> also reads and writes .angka for a single melody. Keep a native project for richer scores.</p>`,
    doc: 'README.md', faq: [['Can I export Guitar Pro?', 'Guitar Pro is an input format. Save the imported music as MSCZ or export MusicXML.'], ['Will MIDI keep the printed page?', 'MIDI carries performance events. Send a PDF as well if the layout matters.']]
  },
  {
    path: '/cli/', title: 'Convert scores with bscore',
    answer: 'Use bscore in Terminal to convert a MuseScore file to PDF or another supported output. The Mac app includes the command-line tool and accepts familiar mscore flags.',
    steps: [
      ['Find the executable', 'With BloodScore in Applications, add its MacOS directory to PATH for this Terminal session.', code('export PATH="' + cli.replace(/\/bscore$/, '') + ':$PATH"')],
      ['Export a PDF', 'In a fresh folder with a copy named score.mscz, run the command below. The extension selects the output format.', code(pdf)],
      ['Inspect the output', 'Check the command succeeded and open score.pdf. Compare the page count and final bar with the project before distributing it.']
    ],
    body: `<h2>Other commands</h2><p>BloodScore ${feature('Converts').replace(/:$/, '.')}</p><p>Read score metadata without requesting a PDF.</p>${code('bscore --score-meta score.mscz')}
<p>For edits by bar and beat, see <a href="/agents/">working with an AI agent</a>.</p>`,
    doc: 'README.md', faq: [['Does this need an AI agent?', 'No. You can run bscore yourself in Terminal.'], mac]
  },
  {
    path: '/agents/', title: 'Edit a score with Claude Code or Codex', dev: true,
    answer: 'An AI agent can use a source build of bscore to inspect a passage and propose a correction by bar, beat, part and voice. Preview the change, save a separate copy and compare it with the original.',
    steps: [
      ['Link the skills', 'From the checkout, link the BloodScore editing and transcription skills for both clients.', code(setup)],
      ['Check a correction', 'Try the original exercise Nyanyian pagi. It has a quarter note in part 1, voice 1 at bar 3, beat 2. Run one line at a time and check the dry run before writing.', code('bscore -o song.mscz pkg/angka/tests/melisma.angka\n' + checkEdit)],
      ['Read the proof', pick(agents, /\n(Expect just one changed voice\..*?reporting success\.)/)]
    ],
    body: `<h2>Reading diagnostics</h2><p>${inline(pick(agents, /## Interpret check results\n\n(.*)/))}</p>
<p>For a photo of a numbered hymn, use the <a href="/transcribe-hymn/">transcription skill</a>.</p>`,
    doc: 'docs/agents.md', faq: [sourceOnly, ['Does an empty diff prove the files are identical?', 'No. The text view can miss differences in layout, credits, playback and instrument settings. Compare a rendering too.']]
  },
  {
    path: '/faq/', title: 'BloodScore FAQ',
    answer: 'BloodScore is a free Mac editor for MuseScore files. The downloadable app and the latest source build have different features.',
    body: '<h2>Which version should I use?</h2><p>For staff notation start with the <a href="/open-musescore-files-mac/">Mac download</a>. For <a href="/numbered-notation/">numbered notation</a> or <a href="/agents/">agent editing</a>, follow the source build instructions in those guides.</p>',
    faq: [cost, mac, edit, backup, ['Can BloodScore read a hymn photo?', 'An AI agent with the BloodScore transcription skill can draft a score from a supplied photo. The app has no photo import button. Check every bar against the page.']]
  }
];

// Each pair shares the same examples, canonical paths and source links.
const sourceID = ['Apakah bisa memakai aplikasi Mac versi 0.1.0?', 'Untuk panduan ini, gunakan bscore yang dibuat dari kode sumber terbaru. Fitur ini belum ada di versi 0.1.0.'];
const write = 'bscore --lyrics-check latihan.angka\nbscore -o latihan.pdf latihan.angka';
const convert = 'bscore -o senja.mscx pkg/angka/tests/senja.angka';
const compare = 'bscore --diff senja.mscx staff.mscx\nbscore -o staff.pdf staff.mscx\nbscore -o angka.pdf senja.mscx';
const add = 'bloodscoreNumbered="angka"';
const prompt = 'Use bloodscore-transcribe to read this page twice. Write hymn.angka, mark uncertain beats with ? and list the bars I need to check. Stop before export.';
const promptID = 'Pakai bloodscore-transcribe untuk membaca halaman ini dua kali. Tulis hasilnya di hymn.angka. Tandai ketukan yang meragukan dengan ? dan sebutkan birama mana yang perlu saya periksa. Tunggu sebelum mengekspor.';
export const examples = {};
function score(name, alt) {
  const path = name === 'melisma' ? 'angka/tests' : 'layout/tests/numbered';
  const svg = read('../pkg/' + path + '/' + name + '.svg');
  examples['examples/' + name + '.svg'] = svg;
  const [, width, height] = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/);
  return `<figure><a href="/examples/${name}.svg"><img src="/examples/${name}.svg" width="${Math.round(width)}" height="${Math.round(height)}" alt="${escape(alt)}"></a></figure>`;
}
function styles(rows) {
  return ['angka', 'jianpu', 'cheve'].map((name, i) =>
    '<p>' + rows[i] + '</p>' + score(name, ['Notasi angka', 'Jianpu', 'Chevé'][i])).join('\n');
}
const lesson = pick(numbers, /### One syllable on several notes.*?```text\n(.*?)\n```/s);
function pair(en, id, doc = docs) {
  const paths = { en: '/' + en.slug + '/', id: '/id/' + id.slug + '/' };
  for (const [lang, page] of Object.entries({en, id})) {
    pages.push({doc, paths, lang, path: paths[lang], dev: !!page.steps, ...page});
  }
}
pair({
  slug: 'numbered-notation', title: 'What is notasi angka?',
  answer: 'Notasi angka is an Indonesian system of numbered music notation, also called numeric notation. The digits 1 to 7 stand for do through si, and 0 means a rest. The heading tells a singer which pitch to sing for do and how many beats to count.',
  body: `<h2>How do I read the dots?</h2>
<p>In <code>do = g</code>, 1 is G. A dot above a digit takes it up an octave. A dot below takes it down an octave. A dot to the right keeps the sound going.</p>
<h2>Notasi angka, jianpu and Chevé</h2>
<p>BloodScore’s source build prints these two bars in Indonesian notasi angka, Chinese jianpu (简谱) and French Chevé. Watch how the last note lasts four beats.</p>
${styles(conventions)}
<p>Try <a href="/write-notasi-angka/">writing a verse</a> or <a href="/angka-to-staff/">switch the same part to staff notation</a>.</p>`,
  faq: [['Does 1 always mean C?', 'No. Check the key at the start of the song and again at each key change.'], ['Can a choir use numbered notation?', 'Yes. Each pitched staff can have its own display style in a BloodScore project. A plain .angka file carries one melody.']]
}, {
  slug: 'notasi-angka', title: 'Apa itu notasi angka?',
  answer: 'Notasi angka adalah cara menulis melodi dengan angka 1 sampai 7 untuk do sampai si. Angka 0 berarti istirahat. Sebelum paduan suara mulai bernyanyi, lihat nada dasar dan jumlah ketukan di awal lagu.',
  body: `<h2>Di mana letak titiknya?</h2>
<p>Kalau tertulis <code>do = g</code>, bunyikan G untuk angka 1. Titik di atas angka menaikkan nada satu oktaf. Titik di bawah menurunkannya satu oktaf. Kalau titiknya di sebelah kanan, tahan nada tadi.</p>
<h2>Bedanya dengan jianpu dan Chevé</h2>
<p>Berikut dua birama yang sama dalam tiga gaya penulisan di BloodScore versi pengembangan. Perhatikan nada terakhir yang ditahan empat ketuk.</p>
${styles([
  '<strong>Notasi angka</strong> memakai garis di atas angka untuk membagi ketukan, titik untuk memperpanjang nada, dan coretan miring untuk menaikkan atau menurunkan nada.',
  '<strong>Jianpu</strong> memakai garis di bawah angka. Garis mendatar di samping angka memperpanjang nada satu ketuk. Tanda kres atau mol mendahului angka.',
  '<strong>Galin–Paris–Chevé</strong> memakai garis pembagi di atas angka dan titik tebal untuk memperpanjang nada. BloodScore menempatkan garis lengkung di atas angka.'
])}
<p>Mulai dengan <a href="/id/menulis-not-angka/">menulis satu bait</a> atau <a href="/id/not-angka-ke-not-balok/">ubah tampilan ke not balok</a> untuk pengiring.</p>`,
  faq: [['Apakah do selalu C?', 'Tidak. Ikuti nada dasar di awal lagu dan perhatikan kalau ada perpindahan nada dasar di tengah lagu.'], ['Bisa untuk paduan suara empat suara?', 'Dalam proyek BloodScore, sopran, alto, tenor, dan bas bisa memakai paranada tersendiri. Satu berkas teks .angka hanya memuat satu melodi.']]
});

pair({
  slug: 'write-notasi-angka', title: 'How to write notasi angka',
  answer: 'Write a melody in a UTF-8 .angka file with the key and meter at the top. Give each bar its own line and put the words for each verse immediately below it.',
  steps: [
    ['Start with one bar', 'Save this excerpt from the original exercise Senja as latihan.angka. The two notes in brackets share beat two. Each verse has four syllables.', code(sample)],
    ['Count the beats', 'Here 3/4 means three quarter-note beats per full bar. Leave spaces between beats. Use 0 for a rest, ^ after a digit for the upper octave and _ for the lower octave.'],
    ['Check the words and print', 'Check each syllable against the note chart before running the second command. Open latihan.pdf and sing both verses.', code(write)]
  ],
  body: `<h2>One syllable, two notes</h2><p>Compare this bar from Nyanyian pagi with the print below. In verse one, sing “Se” over the first pair of notes. Verse two gives each note its own syllable.</p>${code(lesson)}${score('melisma','Two verses with different syllable counts under the same notes')}
<p><a href="${source('pkg/angka/tests/senja.angka')}">Read all four bars of Senja</a>.</p>`,
  faq: [sourceOnly, ['Can the file change key?', 'Use one key and one quarter-note meter per .angka file. Keep changes of key in the native score.']]
}, {
  slug: 'menulis-not-angka', title: 'Cara menulis not angka',
  answer: 'Tulis nada dasar dan birama di awal berkas .angka, lalu ketik satu birama per baris. Letakkan syair tiap bait tepat di bawah baris nadanya supaya mudah diperiksa saat latihan.',
  steps: [
    ['Coba satu birama', 'Salin penggalan latihan Senja ini ke berkas teks UTF-8 bernama latihan.angka. Angka 2 dan 3 berbagi ketukan kedua. Setiap bait punya empat suku kata.', code(sample)],
    ['Ketuk sambil menyanyi', 'Hitung tiga ketuk per birama. Pisahkan ketukan dengan spasi. Tulis 0 untuk istirahat, ^ sesudah angka untuk oktaf atas, dan _ untuk oktaf bawah.'],
    ['Periksa lalu cetak', 'Jalankan perintah pertama dan cocokkan setiap suku kata dengan nadanya. Setelah pas, jalankan perintah kedua. Buka latihan.pdf dan nyanyikan kedua bait.', code(write)]
  ],
  body: `<h2>Satu suku kata, dua nada</h2><p>Di awal latihan Nyanyian pagi, nyanyikan “Se” pada dua nada pertama. Pada bait kedua, nyanyikan “Pa” dan “gi” pada dua nada yang sama.</p>${code(lesson)}${score('melisma','Dua bait dengan pembagian suku kata yang berbeda')}
<p><a href="${source('pkg/angka/tests/senja.angka')}">Lihat keempat birama Senja</a>.</p>`,
  faq: [sourceID, ['Bisa pindah nada dasar?', 'Satu berkas .angka memakai satu nada dasar dan satu birama dengan satuan ketuk seperempat. Untuk lagu yang berganti nada dasar, gunakan proyek MSCZ.']]
});

pair({
  slug: 'angka-to-staff', title: 'Convert notasi angka to staff notation and back',
  answer: 'The BloodScore source build can show the same pitched part in staff notation or numbered notation. Change the display setting on a copy of the MSCX file to switch between the two without entering the notes again.',
  steps: [
    ['Make a numbered score', 'Convert the Senja exercise and copy senja.mscx to staff.mscx. Use a plain text editor for the next step.', code(convert)],
    ['Show the staff', 'In staff.mscx find StaffType inside the part. Remove only ' + add + ' from its opening tag. Keep the name and other properties. The original looks like this.', code(staff)],
    ['Compare the two parts', 'Run the text comparison, then make both PDFs. Check octaves, words and the opening key in each print.', code(compare)],
    ['Go from staff to numbers', 'To reverse the change, add the attribute back to that pitched StaffType in a fresh copy. Render the copy to PDF. Use one setting per staff for a choir.']
  ],
  body: '<h2>Sharing with MuseScore</h2><p>' + inline(pick(numbers, /(MuseScore Studio 4\.7\.8 reads the group.*?own native saves\.)/)) + ' Send a PDF to preserve the printed digits.</p>',
  faq: [sourceOnly, ['Does this work on drum or tab staves?', 'No. Use a pitched staff. Keep the full project for chords or multiple voices.']]
}, {
  slug: 'not-angka-ke-not-balok', title: 'Mengubah not angka ke not balok dan sebaliknya',
  answer: 'Pengiring bisa membaca not balok sementara paduan suara memakai not angka dari melodi yang sama. Di BloodScore, ubah tampilan paranada pada salinan berkas MSCX tanpa mengetik ulang lagunya.',
  steps: [
    ['Siapkan dua salinan', 'Buat senja.mscx dari latihan Senja. Salin berkas itu dengan nama staff.mscx, lalu buka salinannya di penyunting teks biasa.', code(convert)],
    ['Tampilkan not balok', 'Di dalam Part, cari StaffType seperti contoh ini. Hapus hanya ' + add + ' pada tag pembuka di staff.mscx. Biarkan nama dan pengaturan lainnya tetap sama.', code(staff)],
    ['Cocokkan hasilnya', 'Bandingkan isi kedua berkas, lalu cetak masing-masing ke PDF. Periksa nada dasar, tinggi rendah nada dan letak suku kata sebelum dibagikan.', code(compare)],
    ['Kembali ke not angka', 'Pada salinan baru, pasang kembali atribut tadi pada StaffType untuk paranada melodi. Buat PDF lagi. Ulangi untuk tiap kelompok suara yang memerlukan not angka.']
  ],
  body: '<h2>Berbagi partitur dengan pengiring</h2><p>MuseScore Studio 4.7.8 menampilkan not balok. Jika disimpan lagi di MuseScore, pengaturan not angka akan hilang. Simpan berkas asli BloodScore dan bagikan PDF kepada penyanyi.</p>',
  faq: [sourceID, ['Bisa untuk drum atau tab gitar?', 'Tidak. Pilih paranada bernada. Untuk aransemen beberapa suara, simpan proyek lengkapnya.']]
});

pair({
  slug: 'worship-slides', title: 'Make worship slides from a hymn',
  answer: 'Use a source build of bscore to turn a .angka hymn into 16∶9 worship slides with numbers and lyrics or words alone. Export a single PDF for the service or one PNG per slide.',
  steps: [
    ['Choose the verses', 'For numbered slides, align the words to the notes in a w row for each verse. Start with Senja, an original exercise with two aligned verses.', code(hymn('slides'))],
    ['Plan the refrain', 'For lyrics only, use words. In Cahaya Pagi, R repeats the shared refrain after each verse. The second verse can stay as a plain stanza.', code(hymn('words'))],
    ['Rehearse the transitions', 'Open senja.pdf or step through pagi-1.png and the following images in numerical order. Check the last word of each verse, the first word of the refrain and the view from the back row.']
  ],
  body: `<h2>Copies for the choir</h2><p>Use sheet for A4 lyrics or aligned to put all aligned verses below the music.</p>${code([hymn('sheet'), hymn('aligned')].join('\n'))}`,
  faq: [sourceOnly, ['Why did a verse fail to export?', 'Check for a word or held syllable split at the refrain. A plain V stanza also needs syllable alignment before you can show it with the notes.']]
}, {
  slug: 'slide-ibadah', title: 'Membuat slide ibadah dari not angka',
  answer: 'Dari satu berkas .angka, tim multimedia bisa membuat slide ibadah 16∶9 berisi not angka dan syair atau syair saja. Pilih PDF untuk menayangkan seluruh lagu atau PNG jika ingin menyisipkan tiap slide ke dalam tata ibadah.',
  steps: [
    ['Pilih bait yang dinyanyikan', 'Coba latihan Senja dengan dua bait. Baris w1 dan w2 menempatkan tiap suku kata di bawah nadanya. Perintah ini menampilkan paling banyak dua baris not per slide.', code(hymn('slides'))],
    ['Atur kapan jemaat menyanyikan refrein', 'Untuk syair saja, gunakan words. Dalam contoh Cahaya Pagi, urutannya bait pertama, refrein, bait kedua, lalu refrein lagi. Huruf R berarti refrein.', code(hymn('words'))],
    ['Coba sebelum ibadah', 'Buka senja.pdf atau tayangkan mulai dari pagi-1.png sesuai urutan nomor. Bersama pemimpin pujian, periksa perpindahan dari bait ke refrein. Coba baca syair dari bangku paling belakang.']
  ],
  body: `<h2>Bahan latihan paduan suara</h2><p>Pilih sheet untuk mencetak syair di kertas A4. Pilih aligned jika semua bait yang sudah dipasangkan dengan nada perlu tercetak di bawah melodi.</p>${code([hymn('sheet'), hymn('aligned')].join('\n'))}`,
  faq: [sourceID, ['Mengapa bait kedua tidak bisa tampil dengan not?', 'Kalau syairnya masih berupa paragraf V, pecah menjadi suku kata dan tulis pada baris w2 di tiap birama. Periksa juga apakah ada kata yang terpotong saat masuk refrein.']]
});

pair({
  slug: 'transcribe-hymn', title: 'Transcribe a hymn photo with an AI agent',
  answer: 'An AI agent that can read images can draft a .angka melody from a numbered hymn page using the BloodScore transcription skill. The Mac app has no photo import button. Check every bar against the page before sharing the result.',
  steps: [
    ['Link the skills', 'From the checkout, link the skills for Codex and Claude Code. Use an original or permitted page and keep the original image separate from the draft.', code(setup)],
    ['Ask for two readings', 'In a fresh directory give the agent the full page, including its key and meter. Try this request.', code(prompt)],
    ['Resolve uncertain marks', 'Run the first command even on an incomplete draft. Compare each beat, octave dot, tie and syllable against the photo. If a mark is unclear, ask for a closer image. A question mark on a beat blocks export.', code(proof.split('\n')[0])],
    ['Proofread the result', 'After resolving every flag, check again and export. Compare the PDF with the page bar by bar. Review the text differences for changed beats or missing words.', code(proof)]
  ],
  body: '<h2>Try a practice page</h2><p>Use this original exercise. Cover the <a href="' + source('pkg/angka/tests/melisma.angka') + '">answer key</a> until you have checked both verses.</p>' + score('melisma','Nyanyian pagi, original two-verse transcription exercise'),
  faq: [sourceOnly, ['Can the check catch a wrong pitch?', 'A wrong digit can still fit the rhythm and lyric count. Sing the line and compare it with the original.']]
}, {
  slug: 'salin-foto-lagu', title: 'Menyalin not angka dari foto buku nyanyian',
  answer: 'Agen AI yang bisa membaca gambar dapat membantu mengetik not angka dari foto dengan skill bloodscore-transcribe. Aplikasi Mac belum punya tombol impor foto. Mintalah pemimpin paduan suara memeriksa hasilnya sebelum latihan.',
  steps: [
    ['Siapkan bahan', 'Jalankan perintah ini di folder kode sumber untuk memasang tautan skill bagi Codex dan Claude Code. Gunakan lagu sendiri atau halaman yang boleh dibagikan. Simpan foto asli secara terpisah.', code(setup)],
    ['Minta dua kali pembacaan', 'Buka folder kerja baru dan sertakan foto satu halaman penuh. Pastikan nada dasar, jumlah ketukan dan semua bait terlihat. Coba minta seperti ini.', code(promptID)],
    ['Periksa bagian yang meragukan', 'Jalankan pemeriksaan ini meski salinan belum lengkap. Cocokkan ketukan, titik oktaf, garis lengkung dan suku kata dengan foto. Minta foto jarak dekat bila perlu. Tanda tanya pada ketukan akan menghentikan ekspor.', code(proof.split('\n')[0])],
    ['Koreksi sebelum dibagikan', 'Setelah semua keraguan terjawab, periksa lagi dan ekspor. Sandingkan PDF dengan buku, birama demi birama. Telusuri perbedaan teks untuk mencari ketukan yang berubah atau kata yang terlewat.', code(proof)]
  ],
  body: '<h2>Coba dengan lagu latihan</h2><p>Salin kedua bait Nyanyian pagi ini, lalu buka <a href="' + source('pkg/angka/tests/melisma.angka') + '">contoh berkas yang benar</a> untuk membandingkan hasilnya.</p>' + score('melisma','Nyanyian pagi, latihan menyalin dua bait'),
  faq: [sourceID, ['Kalau jumlah suku katanya pas, apakah nadanya pasti benar?', 'Belum tentu. Salah satu titik oktaf bisa terlewat meski jumlah suku katanya pas. Nyanyikan tiap baris sambil mengikuti buku.']]
}, transcribe);
