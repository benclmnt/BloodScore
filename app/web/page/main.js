// SPDX-License-Identifier: MIT
// The page the studio runs in: it is the window, the fonts, the GPU and the files that macOS is on the desktop.
// The wasm is `app/web`; what it asks of the page are the `extern` services of `ui`, `studio` and `web`.
import { makeInk } from './ink.js'
import { makePainter } from './paint.js'
import { makeMenus, ask } from './menus.js'
import { makeSound, pieceName } from './sound.js'

const $ = id => document.getElementById(id)
const encode = text => new TextEncoder().encode(text)
const utf8 = new TextDecoder()
const isMac = /Mac|iPhone|iPad/.test(navigator.platform)
const nanos = () => BigInt(Math.round(performance.now() * 1e6))
const NEVER = 0xffffffffffffffffn

// What the first page needs; other files are fetched when they are read.
const FIRST = ['Edwin-Roman.otf', 'Edwin-Bold.otf', 'Edwin-Italic.otf', 'Edwin-BdIta.otf', 'Leland.otf', 'LelandText.otf', 'Bravura.otf']
  .map(f => `fonts/${f}`).concat('assets/MusescoreIcon.ttf')
const SETTINGS = 'bloodscore.settings', OPENED = '/opened/', SAVED = '/saved/', BANK = '/app/sound/MS Basic.sf3'
const EV = { resize: 2, move: 3, down: 4, up: 5, scroll: 6, key: 7, text: 8, blur: 12, focus: 13, mods: 14, keyUp: 18 }
const MSG = { action: 1, save: 3, alert: 4, zoom: 5, open: 6, pick: 7, mods: 10, chosen: 12, drop: 13, night: 14 }
const KEYS = {
  Tab: 9, Enter: 13, Escape: 27, ' ': 32, Backspace: 127, ArrowUp: 63232, ArrowDown: 63233, ArrowLeft: 63234, ArrowRight: 63235,
  Insert: 63271, Delete: 63272, Home: 63273, End: 63275, PageUp: 63276, PageDown: 63277,
}
for (let n = 1; n <= 12; n++) KEYS[`F${n}`] = 63235 + n
const REPEATED = 16, PRECISE = 0x400000

let wasm, files, inkFonts, page = 0n
const memory = () => wasm.memory
const bytesAt = (p, n) => new Uint8Array(wasm.memory.buffer, p >>> 0, n >>> 0)
const textAt = (p, n) => utf8.decode(bytesAt(p, n))
// Lends bytes to a call, as the pointer and length it takes them by.
function lend(all, call) {
  const kept = all.map(b => [wasm.blood_alloc(Math.max(1, b.length), 16) >>> 0, b])
  for (const [p, b] of kept) bytesAt(p, b.length).set(b)
  try { return call(...kept.flatMap(([p, b]) => [p, b.length])) } finally { for (const [p, b] of kept) wasm.blood_free(p, Math.max(1, b.length)) }
}
const answer = (text, p, n) => {
  const b = encode(text)
  if (b.length <= n) bytesAt(p, b.length).set(b)
  return BigInt(b.length)
}

// ---- files ----

const put = (path, bytes) => lend([encode(path), bytes], (p, n, q, m) => wasm.web_file(files, p, n, q, m))
const load = async name => new Uint8Array(await (await fetched(name)).arrayBuffer())
async function fetched(name) {
  const r = await fetch(name)
  if (!r.ok) throw new Error(`${name}: ${r.status}`)
  return r
}
function read(path) {
  const name = encode(path), n = Number(lend([name], (p, k) => wasm.web_read(files, p, k, 0, 0)))
  const at = wasm.blood_alloc(Math.max(1, n), 16) >>> 0
  lend([name], (p, k) => wasm.web_read(files, p, k, at, n))
  const bytes = bytesAt(at, n).slice()
  wasm.blood_free(at, Math.max(1, n))
  return bytes
}
// The app reads files while it runs, so this can't wait for `fetch`.
function getNow(name) {
  const ask = new XMLHttpRequest()
  ask.open('GET', name, false)
  ask.overrideMimeType('text/plain; charset=x-user-defined')
  try { ask.send() } catch { return }
  return ask.status === 200 ? Uint8Array.from(ask.responseText, c => c.charCodeAt(0) & 255) : undefined
}
function fetchNow(path) {
  if (path !== BANK) {
    const bytes = getNow(path.replace('/app/', ''))
    return bytes && put(path, bytes)
  }
  // All of the sound bank, which only exporting sound needs.
  const all = new Uint8Array(sound.size)
  for (let at = 0, i = 0; at < all.length; i++) {
    const bytes = getNow(pieceName(i))
    if (!bytes) return
    all.set(bytes, at)
    at += bytes.length
  }
  put(path, all)
}
// What the app writes where the visitor's files are is downloaded; its own copies for an accident stay here.
const isTheirs = path => (path.startsWith(OPENED) || path.startsWith(SAVED)) && !path.slice(path.lastIndexOf('/')).startsWith('/.') && !path.includes('autosave')
function wrote(path) {
  if (path.endsWith('/studio.json')) {
    try { localStorage.setItem(SETTINGS, utf8.decode(read(path))) } catch {}
  }
  if (!isTheirs(path)) return
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([read(path)]))
  link.download = path.slice(path.lastIndexOf('/') + 1)
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 60000)
}
async function take(list, kind, head = []) {
  for (const f of list) {
    put(OPENED + f.name, new Uint8Array(await f.arrayBuffer()))
    post(kind, [...head, ...encode(OPENED + f.name)])
  }
}

// ---- messages to the app ----

const waiting = []
function post(kind, bytes) {
  waiting.push(Uint8Array.of(kind, ...bytes))
  if (page) guard(() => wasm.web_wake(files, page))
  soon()
}
const reals = (...xs) => new Uint8Array(Float32Array.from(xs).buffer)
const pair = n => [n & 255, n >> 8]

// ---- frames ----

let due = 0, frame = 0, dead = false
function guard(run) {
  if (dead) return
  try { return run() } catch (e) {
    dead = true
    const p = wasm?.__blood_last_trap_ptr?.() >>> 0
    let n = 0
    if (p) while (n < 400 && bytesAt(p + n, 1)[0]) n++
    console.error(e, p ? textAt(p, n) : '')
    $('fault').textContent = `BloodScore stopped: ${p ? textAt(p, n) : e.message}`
    $('fault').hidden = false
  }
}
function soon() {
  clearTimeout(due)
  if (!frame) frame = requestAnimationFrame(turn)
}
function turn() {
  frame = 0
  const next = guard(() => wasm.web_frame(files, page, nanos()))
  sound?.pump()
  if (next === undefined) return
  const at = BigInt.asUintN(64, next)
  if (at === 0n) soon()
  else if (at !== NEVER) due = setTimeout(soon, Math.max(0, Number(at) / 1e6 - performance.now()))
}
function send(kind, mods = 0, a = 0, b = 0) {
  if (page) guard(() => wasm.web_event(files, page, kind, mods, a, b, nanos()))
  soon()
}

// ---- the window ----

const canvas = $('window'), typing = $('typing')
let painter, ink, menus, sound, clipboard = '', inField = false
const FAMILIES = new Map()   // the faces that are loaded, by the path of their file

async function face(name, bytes) {
  const family = `own-${name.replace(/\W/g, '-')}`
  await new FontFace(family, bytes).load().then(f => document.fonts.add(f))
  FAMILIES.set(`/app/${name}`, family)
}
const copy = text => { clipboard = text; navigator.clipboard?.writeText(text).catch(() => {}) }

const imports = () => ({
  ...ink.imports,
  studio_ink_fonts: () => 1n,
  studio_ink_font: (p, n, bold, italic) => wasm.web_ink_font(inkFonts, p, n, Number(bold), Number(italic)),
  studio_ink_shape: (f, p, n, out, most) => wasm.web_ink_shape(inkFonts, f, p, n, out, most),
  studio_ink_outline: (f, glyph, out, most) => wasm.web_ink_outline(files, inkFonts, f, glyph, out, most),

  page_fetch: (p, n) => fetchNow(textAt(p, n)),
  page_wrote: (p, n) => wrote(textAt(p, n)),
  __wasi_clock_time_get(id, _precision, out) {
    new DataView(wasm.memory.buffer).setBigUint64(out >>> 0, id === 0 ? BigInt(Date.now()) * 1000000n : nanos(), true)
    return 0
  },
  localtime_r: () => 0n,
  getentropy: (p, n) => { crypto.getRandomValues(bytesAt(p, n)); return 0 },

  blood_ui_capabilities: () => 32n,   // external textures: the score's sheets
  blood_ui_open: () => 1n,
  blood_ui_present_frame: (_host, ...planes) => { painter.present(...planes); shown(); return 1n },
  blood_ui_gpu_fence: () => 0n,
  blood_ui_measure_text: (_host, p, n, size, face) => painter.measure(textAt(p, n), size, Number(face)),
  blood_ui_font_metrics(_host, size, face, out, n) {
    if (n < 4) return 0n
    new Float32Array(wasm.memory.buffer, out >>> 0, 4).set(painter.metrics(size, Number(face)))
    return 4n
  },
  blood_ui_font(_host, face, p, n) {
    const family = FAMILIES.get(textAt(p, n))
    if (!family) return 0n
    painter.name(Number(face), family)
    return 1n
  },
  blood_ui_image: (_host, id, p, _n, w, h) => { painter.image(Number(id), p, Number(w), Number(h)); return id },
  blood_ui_image_release: (_host, id) => { painter.dropImage(Number(id)); return 1n },
  blood_mac_set_external_texture: () => 1n,
  blood_ui_clear_external_texture: () => 1n,
  blood_ui_set_title: (_host, p, n) => { document.title = textAt(p, n) || 'BloodScore'; return 1n },
  blood_ui_clipboard_read: (_host, p, n) => answer(clipboard, p, n),
  blood_ui_clipboard_write: (_host, p, n) => { copy(textAt(p, n)); return 1n },
  blood_ui_set_ime_cursor(_host, p) {
    const at = new DataView(wasm.memory.buffer, p >>> 0, 32)
    inField = at.getUint32(24, true) !== 0
    typing.style.left = `${at.getFloat32(0, true)}px`
    typing.style.top = `${at.getFloat32(4, true)}px`
    return 1n
  },
  blood_ui_toggle_fullscreen: () => { fullScreen(); return 1n },
  blood_ui_ime_preedit: () => 0n,
  blood_ui_ime_commit: () => 0n,
  blood_ui_a11y_update: () => 1n,
  blood_ui_set_overlay_hits: () => 1n,
  blood_ui_set_min_size: () => 1n,
  blood_ui_set_visible: () => 1n,

  studio_host_start: () => 1,
  studio_host_next(p, n) {
    const m = waiting.shift()
    if (!m || m.length > n) return 0n
    bytesAt(p, m.length).set(m)
    return BigInt(m.length)
  },
  studio_resources: (p, n) => answer('/app', p, n),
  studio_menu_build: (p, n) => menus.bar(textAt(p, n)),
  studio_menu_recent: () => {},
  studio_menu_pop(p, n, x, y) {
    const rows = textAt(p, n), box = canvas.getBoundingClientRect()
    setTimeout(() => menus.pop(rows, box.left + x, box.top + y))
  },
  studio_open_panel(p, n) {
    const pick = $('pick')
    pick.accept = textAt(p, n).split(' ').map(x => `.${x}`).join()
    pick.value = ''
    pick.click()
  },
  studio_folder_panel: () => {},
  studio_save_panel(p, n, q, m, tag) {
    // Browsers ask where downloads go, or have one place for them.
    const name = textAt(p, n).split('/').pop() || 'Untitled', types = textAt(q, m).split(' ')
    const path = SAVED + (types.some(t => name.endsWith(`.${t}`)) ? name : `${name}.${types[0]}`)
    setTimeout(() => post(MSG.save, [Number(tag), ...encode(path)]))
  },
  studio_print: () => 0n,
  studio_alert(p, n, q, m, r, k, tag) {
    ask(textAt(p, n), textAt(q, m), textAt(r, k).split('\n')).then(i => post(MSG.alert, [Number(tag), i]))
  },
  studio_open_url: (p, n) => { window.open(textAt(p, n), '_blank', 'noopener') },
  studio_opens_elsewhere: () => 0n,
  studio_open_here: () => {},
  studio_reveal: () => {},
  studio_copy_text: (p, n) => copy(textAt(p, n)),
  studio_paste_text: (p, n) => answer(clipboard, p, n),
  studio_copy_music: () => {},
  studio_paste_music: () => 0n,
  studio_take_drops: () => {},
  studio_title_bar: () => {},
  studio_title_file: () => {},
  studio_full_screen: () => fullScreen(),
  studio_host_waiting: () => 0n,
  studio_reduce_motion: () => matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : 0,
  studio_midi: () => {},
  studio_midi_out: () => {},
  studio_sound_cut: (turn, on) => sound.imports.studio_sound_cut(turn, on),
  studio_sound_write: (p, n) => sound.imports.studio_sound_write(p, n),
  studio_sound_tell: () => 1,   // no MIDI
  studio_sound_played: turn => sound?.imports.studio_sound_played(turn) ?? 0n,
})
const fullScreen = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.()

let first = true
function shown() {
  if (!first || !ink.shown()) return
  first = false
  performance.mark('first-page')
  document.body.classList.add('ready')
  document.documentElement.dataset.firstPage = performance.now().toFixed(0)
}

// ---- what the visitor does ----

const modsOf = e => (e.metaKey ? (isMac ? 1 : 8) : 0) | (e.shiftKey ? 2 : 0) | (e.altKey ? 4 : 0) | (e.ctrlKey ? (isMac ? 8 : 1) : 0)
const at = e => { const r = canvas.getBoundingClientRect(); return [Math.round((e.clientX - r.left) * 16), Math.round((e.clientY - r.top) * 16)] }
const BUTTONS = [0, 2, 1]

function listen() {
  const fit = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight, scale = window.devicePixelRatio || 1
    painter.resize(w, h, scale)
    send(EV.resize, Math.round(scale * 16), Math.round(w * 16), Math.round(h * 16))
  }
  new ResizeObserver(fit).observe(canvas)
  window.addEventListener('resize', fit)
  canvas.addEventListener('pointerdown', e => {
    menus.close()
    typing.focus({ preventScroll: true })
    canvas.setPointerCapture(e.pointerId)
    send(EV.down, modsOf(e) | (BUTTONS[e.button] ?? 0) << 16, ...at(e))
    e.preventDefault()
  })
  let pointer = ''
  const moved = e => { pointer = at(e).join(); send(EV.move, modsOf(e), ...at(e)) }
  canvas.addEventListener('pointermove', moved)
  canvas.addEventListener('pointerup', e => send(EV.up, modsOf(e) | (BUTTONS[e.button] ?? 0) << 16, ...at(e)))
  canvas.addEventListener('contextmenu', e => e.preventDefault())
  canvas.addEventListener('wheel', e => {
    e.preventDefault()
    const box = canvas.getBoundingClientRect()
    // Browsers tell of a pinch as of a wheel with Ctrl.
    if (e.ctrlKey && !keysDown.has('Control')) return post(MSG.zoom, reals(-e.deltaY / 100, e.clientX - box.left, e.clientY - box.top))
    const unit = 16 * [1, 16, canvas.clientHeight][e.deltaMode]
    // It goes to what the pointer was last over.
    if (at(e).join() !== pointer) moved(e)
    send(EV.scroll, modsOf(e) | (e.deltaMode ? 0 : PRECISE), Math.round(-e.deltaX * unit), Math.round(-e.deltaY * unit))
  }, { passive: false })
  let pinch = 1
  window.addEventListener('gesturestart', e => { e.preventDefault(); pinch = 1 })
  window.addEventListener('gesturechange', e => {
    e.preventDefault()
    const box = canvas.getBoundingClientRect()
    post(MSG.zoom, reals(e.scale / pinch - 1, e.clientX - box.left, e.clientY - box.top))
    pinch = e.scale
  })

  const keysDown = new Set(), changed = e => { post(MSG.mods, [modsOf(e)]); send(EV.mods, modsOf(e)) }
  const isMod = e => ['Meta', 'Shift', 'Alt', 'Control'].includes(e.key)
  // With a modifier a key goes by what it says without one.
  const plain = e => /^Key[A-Z]$/.test(e.code) && e.key.length === 1 && e.key.charCodeAt(0) < 128 ? e.key.toLowerCase() : UNSHIFTED[e.code] ?? e.key.toLowerCase()
  const press = e => {
    const mods = modsOf(e), again = e.repeat ? REPEATED : 0
    const named = KEYS[e.key]
    if (e.key === ' ' && inField && !(mods & 13)) return false
    if (named) send(EV.key, mods | again, named)
    else if (e.key.length > 2 || e.key === 'Dead' && !(mods & 13)) return false
    else if (mods & 13) send(EV.key, mods | again, plain(e).codePointAt(0))
    else if (inField) return false   // `typing` tells what comes of it
    else send(EV.text, mods | again, 0, e.key.codePointAt(0))
    return true
  }
  let pasting = null
  window.addEventListener('keydown', e => {
    if ($('ask').open) return
    if (isMod(e)) { keysDown.add(e.key); return changed(e) }
    if (e.isComposing || e.keyCode === 229) return
    menus.close()
    // The clipboard can only be read by the event that follows.
    if (modsOf(e) === 1 && plain(e) === 'v') { pasting = { key: 'v', code: 'KeyV', metaKey: e.metaKey, ctrlKey: e.ctrlKey }; return }
    if (press(e)) e.preventDefault()
  })
  window.addEventListener('paste', e => {
    if (!pasting) return
    clipboard = e.clipboardData.getData('text/plain')
    press(pasting)
    pasting = null
    e.preventDefault()
  })
  window.addEventListener('keyup', e => {
    if (isMod(e)) { keysDown.delete(e.key); return changed(e) }
    if ($('ask').open) return
    send(EV.keyUp, modsOf(e), KEYS[e.key] ?? plain(e).codePointAt(0))
  })
  const typed = () => {
    for (const c of typing.value) send(EV.text, 0, 0, c.codePointAt(0))
    typing.value = ''
  }
  typing.addEventListener('input', e => { if (!e.isComposing) typed() })
  typing.addEventListener('compositionend', () => setTimeout(typed))
  window.addEventListener('blur', () => { keysDown.clear(); post(MSG.mods, [0]); send(EV.blur) })
  window.addEventListener('focus', () => send(EV.focus))

  $('pick').addEventListener('change', e => take(e.target.files, MSG.chosen))
  window.addEventListener('dragover', e => e.preventDefault())
  window.addEventListener('drop', e => {
    e.preventDefault()
    const box = canvas.getBoundingClientRect()
    take(e.dataTransfer.files, MSG.drop, reals(e.clientX - box.left, e.clientY - box.top))
  })
  const night = matchMedia('(prefers-color-scheme: dark)')
  night.addEventListener('change', () => post(MSG.night, [night.matches ? 1 : 0]))
  post(MSG.night, [night.matches ? 1 : 0])
  typing.focus({ preventScroll: true })
}
const UNSHIFTED = {
  Minus: '-', Equal: '=', BracketLeft: '[', BracketRight: ']', Semicolon: ';', Quote: "'", Comma: ',', Period: '.', Slash: '/',
  Backquote: '`', Backslash: '\\', ...Object.fromEntries([...'0123456789'].map(d => [`Digit${d}`, d])),
}

// ---- the start ----

async function start() {
  const score = new URLSearchParams(location.search).get('score') ?? 'scores/goldberg.mscz'
  const [module, list, bytes, ...near] = await Promise.all([
    WebAssembly.compileStreaming(fetched('studio.wasm')), fetched('files.txt').then(r => r.text()), load(score),
    ...FIRST.map(load),
  ])
  await Promise.all(FIRST.map((name, i) => face(name, near[i])))
  ink = makeInk(memory)
  if (!ink) throw new Error('this browser has no WebGL 2')
  painter = makePainter(canvas, memory, ink.sheetOf)
  menus = makeMenus($('menu'), (action, fromBar) => post(fromBar ? MSG.action : MSG.pick, pair(action)))
  wasm = (await WebAssembly.instantiate(module, { env: imports() })).exports
  wasm.__wasm_call_ctors?.()
  files = wasm.web_files()
  inkFonts = wasm.web_ink_fonts()
  FIRST.forEach((name, i) => put(`/app/${name}`, near[i]))
  const later = list.split('\n').filter(n => n && !FIRST.includes(n))
  for (const name of later) lend([encode(`/app/${name}`)], (p, n) => wasm.web_name(files, p, n))
  const settings = localStorage.getItem(SETTINGS)
  if (settings) put('./Library/Application Support/BloodScore/studio.json', encode(settings))
  const path = OPENED + score.split('/').pop()
  put(path, bytes)
  const scale = window.devicePixelRatio || 1
  painter.resize(canvas.clientWidth, canvas.clientHeight, scale)
  page = guard(() => lend([encode(path)], (p, n) => wasm.web_open(files, canvas.clientWidth, canvas.clientHeight, scale, p, n)))
  if (!page) return
  sound = makeSound({ wasm, files, page: () => page, lend, guard, awake: soon, tell: done => {
    $('loading').hidden = done >= 1
    $('loading').textContent = `Loading the instruments… ${Math.round(done * 100)}%`
  } })
  fetched('sound/size').then(r => r.text()).then(n => { sound.bank(Number(n)); lend([encode(BANK)], (p, n) => wasm.web_name(files, p, n)) }, () => console.info('no sound bank'))
  for (const kind of ['pointerdown', 'keydown']) window.addEventListener(kind, sound.open, { capture: true })
  listen()
  soon()
  // What the dialogs show, while there is time.
  for (const name of later.filter(n => n.startsWith('assets/'))) await load(name).then(b => put(`/app/${name}`, b), () => {})
}
start().catch(e => {
  console.error(e)
  $('fault').textContent = `BloodScore could not start: ${e.message}`
  $('fault').hidden = false
})
