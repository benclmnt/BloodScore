// SPDX-License-Identifier: MIT
// Plays through Web Audio. The wasm mixes (`web_sound`) whenever little is queued; the sound bank comes in pieces, as
// what is played needs them. `call` runs a function of the wasm and wakes the app after it.

const RATE = 48000, QUEUE = 6144

export const pieceName = i => `sound/p${String(i).padStart(3, '0')}`

export function makeSound({ wasm, files, page, lend, guard, awake, tell }) {
  let context = null, node = null, playing = false, turn = 0, written = 0, read = 0, size = 0

  // Browsers only let a page be heard once the visitor did something.
  const open = () => {
    if (context) return context.state === 'suspended' && context.resume()
    context = new AudioContext({ sampleRate: RATE, latencyHint: 'interactive' })
    context.audioWorklet.addModule('sound-worklet.js').then(() => {
      node = new AudioWorkletNode(context, 'frames', { numberOfInputs: 0, outputChannelCount: [2] })
      node.connect(context.destination)
      node.port.onmessage = ({ data }) => {
        if (data.turn !== turn) return
        read = data.read
        fill()
      }
      pump()
    }, e => console.error('no sound:', e))
  }
  const fill = () => {
    const short = QUEUE - (written - read)
    if (node && playing && short > 0) guard(() => wasm.web_sound(files, page(), BigInt(short), BigInt(QUEUE)))
  }

  const need = () => {
    const at = wasm.blood_alloc(4096, 16) >>> 0
    const n = Math.min(1024, Number(guard(() => wasm.web_sound_wants(page(), at, 1024)) ?? 0))
    const all = new Uint32Array(wasm.memory.buffer, at, n).slice()
    wasm.blood_free(at, 4096)
    return all
  }
  let fetching = false
  const bring = async list => {
    fetching = true
    try {
      const next = [...list], one = async () => {
        while (next.length) {
          const i = next.shift(), name = pieceName(i)
          const r = await fetch(name)
          if (!r.ok) throw new Error(`${name}: ${r.status}`)
          const bytes = new Uint8Array(await r.arrayBuffer())
          guard(() => lend([bytes], (p, n) => wasm.web_sound_piece(page(), i, p, n)))
          tell(1 - next.length / list.length)
        }
      }
      await Promise.all(Array.from({ length: 6 }, one))
      fetching = false
      tell(1)
      pump()
    } catch (e) {
      // Without them it stays silent; what is played next asks again.
      console.error('no sound:', e)
      tell(1)
      setTimeout(() => { fetching = false }, 5000)
    }
  }
  // After each turn of the app: hands it what it needs to play, and has it play.
  const pump = () => {
    if (!size || !node || fetching) return
    const list = need()
    if (list.length) return void bring(list)
    guard(() => wasm.web_sound(files, page(), BigInt(playing ? Math.max(0, QUEUE - (written - read)) : 0), BigInt(QUEUE)))
    fill()
  }

  return {
    get size() { return size },
    open,
    pump,
    bank(bytes) {
      size = bytes
      wasm.web_sound_bank(page(), BigInt(size))
    },
    imports: {
      studio_sound_cut(t, on) {
        turn = Number(t)
        playing = on !== 0n
        written = read = 0
        node?.port.postMessage({ cut: turn })
        awake()
        return 0
      },
      studio_sound_write(p, n) {
        const chunk = new Float32Array(wasm.memory.buffer, p >>> 0, n).slice()
        node?.port.postMessage(chunk, [chunk.buffer])
        written += n / 2
        return 1
      },
      studio_sound_played: t => BigInt(Number(t) === turn ? read : 0),
    },
  }
}
