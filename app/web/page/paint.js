// SPDX-License-Identifier: MIT
// Paints a frame of `ui` (`WindowHost.present_frame`) on a 2D canvas, and measures its text. The records are those of
// `ui.engine`'s QuadInst, StrokeInst, ImageInst, IconRun, TextRun and ClipRect; triangles the studio has none of.

const QUAD = 80, STROKE = 64, IMAGE = 64, ICON = 48, RUN = 64, CLIP = 32
const NO_CLIP = 0xffffffff, EXTERNAL = 0x80000000
const OVERLAY = 4, CLIP_INDEX = 32            // flags of quads and images; the band is in bits 8 to 15
const TRIM = 4, BANDED = 8, RUN_CLIP_INDEX = 64, RUN_OVERLAY = 128
const ROUND = 1, DASHED = 16
const GLOW = 4, GRADIENT = 5, VIBRANCY = 1

// The system's symbols that `ui`'s own controls show, as lines through points of a box from -1 to 1.
const SYMBOLS = {
  checkmark: [[-0.8, 0.05, -0.25, 0.7, 0.8, -0.75]],
  plus: [[-0.8, 0, 0.8, 0], [0, -0.8, 0, 0.8]],
  xmark: [[-0.7, -0.7, 0.7, 0.7], [-0.7, 0.7, 0.7, -0.7]],
  'chevron.down': [[-0.8, -0.4, 0, 0.4, 0.8, -0.4]],
  'chevron.up': [[-0.8, 0.4, 0, -0.4, 0.8, 0.4]],
  'chevron.right': [[-0.4, -0.8, 0.4, 0, -0.4, 0.8]],
  'arrow.up': [[0, 0.8, 0, -0.8], [-0.6, -0.2, 0, -0.8, 0.6, -0.2]],
}

const SYSTEM = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
const MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'
const FACES = [[400, SYSTEM], [500, SYSTEM], [600, SYSTEM], [700, SYSTEM], [400, MONO], [300, SYSTEM], [400, MONO]]

function half(w) {
  const e = w >> 10 & 31, f = w & 1023, s = w & 0x8000 ? -1 : 1
  return e === 31 ? (f ? NaN : s * Infinity) : e ? s * (1024 + f) * 2 ** (e - 25) : s * f * 2 ** -24
}

const encoded = c => c <= 0 ? 0 : c >= 1 ? 255 : Math.round(255 * (c < 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055))

// `memory()` is the wasm memory; `images` has the canvases of `ui`'s images; `sheetOf` gives those of external slots.
export function makePainter(canvas, memory, sheetOf) {
  const ctx = canvas.getContext('2d', { alpha: false })
  const probe = document.createElement('canvas').getContext('2d')
  const utf8 = new TextDecoder(), images = new Map(), families = new Map()
  let view = null, clips = 0, clipCount = 0, scale = 1

  // ---- text ----

  const fontOf = (size, face) => {
    const own = families.get(face)
    const [weight, family] = own ? [400, `"${own}"`] : FACES[face] ?? FACES[0]
    return `${weight} ${size}px ${family}`
  }
  const fonts = new Map()
  // The font and the metrics of a face at a size.
  const font = (size, face) => {
    const key = face * 4096 + Math.round(size * 16)
    let f = fonts.get(key)
    if (!f) {
      const css = fontOf(size, face)
      probe.font = css
      const m = probe.measureText('H')
      fonts.set(key, f = { css, up: m.fontBoundingBoxAscent, down: m.fontBoundingBoxDescent, cap: m.actualBoundingBoxAscent, widths: new Map() })
    }
    return f
  }
  const width = (f, text) => {
    let w = f.widths.get(text)
    if (w === undefined) {
      probe.font = f.css
      if (f.widths.size > 4000) f.widths.clear()
      f.widths.set(text, w = probe.measureText(text).width)
    }
    return w
  }
  const lines = (f, text, most) => {
    const out = []
    for (const part of text.split('\n')) {
      let line = ''
      for (const word of part.match(/\s*\S+|\s+$/g) ?? ['']) {
        if (line && width(f, line + word) > most) {
          out.push(line)
          line = word.trimStart()
        } else line += word
      }
      out.push(line)
    }
    return out
  }
  const cut = (f, text, most) => {
    let lo = 0, hi = text.length
    while (lo < hi) {
      const mid = lo + hi + 1 >> 1
      if (width(f, text.slice(0, mid) + '…') <= most) lo = mid
      else hi = mid - 1
    }
    return text.slice(0, lo) + '…'
  }

  // ---- one record after another ----

  const real = p => view.getFloat32(p, true)
  const word = p => view.getUint32(p, true)
  const small = p => half(view.getUint16(p, true))
  const colors = new Map()
  const color = p => {
    const key = view.getBigUint64(p, true)
    let c = colors.get(key)
    if (c === undefined) {
      const a = Math.min(1, small(p + 6))
      c = a > 0 ? `rgba(${[0, 2, 4].map(i => encoded(small(p + i) / a))},${a})` : ''
      if (colors.size > 4000) colors.clear()
      colors.set(key, c)
    }
    return c
  }
  // Narrows what is drawn to a rectangle; false if nothing is left. All zeros is no clip.
  const within = (p, radii) => {
    const [x, y, w, h] = [real(p), real(p + 4), real(p + 8), real(p + 12)]
    if (!x && !y && !w && !h) return true
    if (!(w > 0 && h > 0)) return false
    ctx.beginPath()
    const r = radii ? [real(p + 16), real(p + 20), real(p + 24), real(p + 28)] : null
    if (r?.some(v => v > 0)) ctx.roundRect(x, y, w, h, r)
    else ctx.rect(x, y, w, h)
    ctx.clip()
    return true
  }
  const clipped = (p, flags) => {
    if (!(flags & CLIP_INDEX)) return within(p + 16, false)
    return flags >>> 16 < clipCount && within(clips + (flags >>> 16) * CLIP, true)
  }

  const quad = p => {
    const [x, y, w, h] = [real(p), real(p + 4), real(p + 8), real(p + 12)]
    if (!(w > 0 && h > 0)) return
    const kind = word(p + 32), border = small(p + 48), radii = [40, 42, 44, 46].map(i => Math.max(0, small(p + i)))
    const fill = color(p + 56)
    let edge = '', blur = 0, cast = 0
    if (kind === GRADIENT) {
      const g = small(p + 72) > 0.5 ? ctx.createLinearGradient(x, y, x, y + h) : ctx.createLinearGradient(x, y, x + w, y)
      g.addColorStop(0, fill || 'transparent')
      g.addColorStop(1, color(p + 64) || 'transparent')
      ctx.fillStyle = g
      if (border > 0 && small(p + 74) > 0.001) edge = `rgba(255,255,255,${Math.min(1, small(p + 74))})`
    } else {
      ctx.fillStyle = fill || 'transparent'
      if (kind === 0) [blur, cast] = [small(p + 72), Math.min(1, small(p + 78))]
      if (border > 0 && kind !== GLOW && kind !== VIBRANCY) edge = color(p + 64)
    }
    ctx.beginPath()
    if (radii.some(r => r > 0)) ctx.roundRect(x, y, w, h, radii)
    else ctx.rect(x, y, w, h)
    if (blur > 0.01 && cast > 0.001) {
      ctx.save()
      ctx.shadowColor = `rgba(0,0,0,${cast})`
      ctx.shadowBlur = blur * scale
      ctx.shadowOffsetY = small(p + 74) * scale
      if (!fill) {
        // Only what falls outside shows, cast by a shape far off to the left.
        const off = (canvas.width / scale + w) * 2
        ctx.shadowOffsetX = off * scale
        ctx.fillStyle = '#000'
        ctx.beginPath()
        ctx.roundRect(x - off, y, w, h, radii)
      }
      ctx.fill()
      ctx.restore()
      if (!fill) {
        ctx.beginPath()
        ctx.roundRect(x, y, w, h, radii)
      }
    } else if (fill || kind === GRADIENT) ctx.fill()
    if (edge) {
      ctx.clip()
      ctx.lineWidth = 2 * border
      ctx.strokeStyle = edge
      ctx.stroke()
    }
  }

  const stroke = p => {
    const ink = color(p + 40), hw = real(p + 24), lo = Math.max(0, small(p + 32)), hi = Math.min(1, small(p + 34))
    if (!ink || !(hw > 0 && hi > lo)) return
    const [x0, y0, cx, cy, x1, y1, length] = [0, 4, 8, 12, 16, 20, 28].map(i => real(p + i))
    const kind = word(p + 60), caps = word(p + 56), period = small(p + 38), duty = Math.min(255, word(p + 52)) / 255
    ctx.strokeStyle = ink
    ctx.lineWidth = hw * 2
    ctx.lineCap = caps & ROUND ? 'round' : 'butt'
    ctx.lineJoin = 'round'
    ctx.beginPath()
    if (kind === 2) ctx.arc(x0, y0, x1, cx + (cy - cx) * lo, cx + (cy - cx) * hi, cy < cx)
    else if (kind === 0) {
      ctx.moveTo(x0 + (x1 - x0) * lo, y0 + (y1 - y0) * lo)
      ctx.lineTo(x0 + (x1 - x0) * hi, y0 + (y1 - y0) * hi)
    } else {
      // The part from `lo` to `hi`, by the blossom of the curve.
      const b = (a, c, e, s, t) => a * (1 - s) * (1 - t) + c * (s + t - 2 * s * t) + e * s * t
      ctx.moveTo(b(x0, cx, x1, lo, lo), b(y0, cy, y1, lo, lo))
      ctx.quadraticCurveTo(b(x0, cx, x1, lo, hi), b(y0, cy, y1, lo, hi), b(x0, cx, x1, hi, hi), b(y0, cy, y1, hi, hi))
    }
    const dashed = caps & DASHED && period > 0.01 && duty < 1 && length
    if (dashed) {
      ctx.lineCap = 'butt'
      ctx.setLineDash([period * duty, period * (1 - duty)])
      ctx.lineDashOffset = lo * length % period
    }
    ctx.stroke()
    if (dashed) ctx.setLineDash([])
  }

  const image = p => {
    const id = word(p + 56), from = id >= EXTERNAL ? sheetOf(id - EXTERNAL) : images.get(id)
    if (!from?.width) return
    const [x, y, w, h, u0, v0, u1, v1] = [0, 4, 8, 12, 32, 36, 40, 44].map(i => real(p + i))
    ctx.globalAlpha = Math.min(1, small(p + 54))
    ctx.drawImage(from, u0 * from.width, v0 * from.height, (u1 - u0) * from.width, (v1 - v0) * from.height, x, y, w, h)
    ctx.globalAlpha = 1
  }

  const icon = (p, texts) => {
    const lines = SYMBOLS[utf8.decode(new Uint8Array(view.buffer, texts + word(p + 32), word(p + 36)))]
    const [x, y, w, h] = [real(p), real(p + 4), real(p + 8), real(p + 12)], size = (view.getUint16(p + 40, true) / 16 || Math.min(w, h)) / 2
    if (!lines || view.getUint8(p + 42) & 3) return
    ctx.translate(x + w / 2, y + h / 2)
    ctx.strokeStyle = `rgba(${view.getUint8(p + 44)},${view.getUint8(p + 45)},${view.getUint8(p + 46)},${view.getUint8(p + 47) / 255})`
    ctx.lineWidth = size * 2 * (0.1 + 0.02 * (view.getUint8(p + 43) & 7))
    ctx.lineCap = ctx.lineJoin = 'round'
    ctx.beginPath()
    for (const l of lines) for (let i = 0; i < l.length; i += 2) ctx[i ? 'lineTo' : 'moveTo'](l[i] * size, l[i + 1] * size)
    ctx.stroke()
  }

  const run = (p, texts) => {
    const n = word(p + 36), flags = view.getUint8(p + 43), size = view.getUint16(p + 40, true) / 16
    const alpha = view.getUint8(p + 47)
    if (!n || !alpha) return
    let [x, y, w, h] = [real(p), real(p + 4), real(p + 8), real(p + 12)]
    const text = utf8.decode(new Uint8Array(view.buffer, texts + word(p + 32), n)), f = font(size, view.getUint8(p + 42))
    const [zoom, zoomY] = flags & BANDED && flags & RUN_CLIP_INDEX ? [real(p + 24) || 1, real(p + 28) || real(p + 24) || 1] : [1, 1]
    ctx.font = f.css
    ctx.fillStyle = `rgba(${view.getUint8(p + 44)},${view.getUint8(p + 45)},${view.getUint8(p + 46)},${alpha / 255})`
    if (zoom !== 1 || zoomY !== 1) {
      ctx.translate(x, y)
      ctx.scale(zoom, zoomY)
      ;[x, y, w, h] = [0, 0, w / zoom, h / zoomY]
    }
    x += real(p + 48)
    y += real(p + 52)
    const align = flags & 3
    const put = (line, base) => {
      const spare = align ? Math.max(0, w - width(f, line)) : 0
      ctx.fillText(line, x + (align === 1 ? spare / 2 : align === 2 ? spare : 0), Math.round(base * scale) / scale)
    }
    if (!(flags & TRIM) && h > size * 2.2) {
      const high = f.up + f.down
      lines(f, text, w + 0.5).forEach((line, i) => { if ((i + 1) * high <= h + 1) put(line, y + i * high + f.up) })
    } else {
      put(w > 20 && width(f, text) > w + 1 ? cut(f, text, w) : text, flags & TRIM ? y + (h + f.cap) / 2 : y + (h + f.up - f.down) / 2)
    }
  }
  const runClipped = (p, flags) => {
    if (!(flags & RUN_CLIP_INDEX)) return within(p + 16, false)
    const slot = word(p + 16)
    return flags & BANDED && slot === NO_CLIP || slot < clipCount && within(clips + slot * CLIP, true)
  }

  // ---- a frame ----

  // Records by the order they are painted in: what lies over the window last, bands upwards, and in each by kind.
  const order = []
  const file = (over, band, kind, paint, clip, p) => {
    const at = (over ? 256 : 0) + band
    ;((order[at] ??= [])[kind] ??= []).push([paint, clip, p])
  }

  return {
    present(quads, nq, _tris, _nt, icons, ni, runs, nr, texts, _nb, strokes, ns, pics, np, clipAt, nc) {
      view = new DataView(memory().buffer)
      const [q0, r0, t0, s0, i0, y0] = [quads, runs, texts, strokes, pics, icons].map(p => p >>> 0)
      clips = clipAt >>> 0
      clipCount = nc
      order.length = 0
      for (let i = 0; i < nq; i++) {
        const p = q0 + i * QUAD, f = word(p + 36)
        file(f & OVERLAY, f >> 8 & 255, 0, quad, () => clipped(p, f), p)
      }
      for (let i = 0; i < np; i++) {
        const p = i0 + i * IMAGE, f = word(p + 60)
        file(f & OVERLAY, f >> 8 & 255, 1, image, () => clipped(p, f), p)
      }
      for (let i = 0; i < ns; i++) {
        const p = s0 + i * STROKE, slot = word(p + 48), f = word(p + 56)
        file(f & OVERLAY, f >> 8 & 255, 2, stroke, () => slot === NO_CLIP || slot < clipCount && within(clips + slot * CLIP, true), p)
      }
      for (let i = 0; i < ni; i++) {
        const p = y0 + i * ICON, f = view.getUint8(p + 42), slot = word(p + 16)
        const clip = () => f & 64 ? slot === NO_CLIP || slot < clipCount && within(clips + slot * CLIP, true) : within(p + 16, false)
        file(f & 128, f >> 2 & 15 | view.getUint8(p + 43) & 240, 3, p => icon(p, t0), clip, p)
      }
      for (let i = 0; i < nr; i++) {
        const p = r0 + i * RUN, f = view.getUint8(p + 43)
        file(f & RUN_OVERLAY, f & BANDED ? word(p + 20) & 255 : 0, 4, p => run(p, t0), () => runClipped(p, f), p)
      }
      ctx.setTransform(scale, 0, 0, scale, 0, 0)
      ctx.textBaseline = 'alphabetic'
      for (const band of order) for (const kind of band ?? []) for (const [paint, clip, p] of kind ?? []) {
        ctx.save()
        if (clip()) paint(p)
        ctx.restore()
      }
    },
    resize(w, h, by) {
      scale = by
      canvas.width = Math.round(w * by)
      canvas.height = Math.round(h * by)
    },
    name(face, family) {
      families.set(face, family)
      fonts.clear()
    },
    image(id, p, w, h) {
      if (!(w > 0 && h > 0)) return
      const c = document.createElement('canvas')
      ;[c.width, c.height] = [w, h]
      c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(memory().buffer, p >>> 0, w * h * 4).slice(), w, h), 0, 0)
      images.set(id, c)
    },
    dropImage: id => images.delete(id),
    measure: (text, size, face) => width(font(size, face), text),
    metrics: (size, face) => { const f = font(size, face); return [f.up, f.down, 0, f.cap] },
  }
}
